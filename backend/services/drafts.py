"""Transactions for local saved drafts. No provider dependencies."""
from contextlib import contextmanager
from hashlib import sha256
import json

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import DataError, IntegrityError, SQLAlchemyError

from backend.models.draft import DraftCandidate, DraftReview
from backend.schemas.knowledge import KnowledgeApplication
from backend.services.historical_knowledge import issue, stored
from backend.repositories import drafts as repo
from backend.schemas.draft import Detail, Page, Review, Revision, RevisionPage, Summary


@contextmanager
def transaction(session):
    try:
        with session.begin():
            yield
    except (DataError, IntegrityError):
        raise HTTPException(422, "Invalid draft data.") from None
    except SQLAlchemyError:
        raise HTTPException(503, "Draft storage is unavailable.") from None


def require(draft):
    if draft is None:
        raise HTTPException(404, "Draft not found.")
    return draft


def conflict(draft):
    raise HTTPException(409, {"message": "Draft version changed.", "current_version": draft.version})


def form_values(form):
    return dict(current_source=form.learning_text, audience=form.audience, style=form.style)


def saved_form(draft):
    return dict(learning_text=draft.current_source, audience=draft.audience, style=draft.style)


def read_review(row):
    return Review(reviewed_text=row.reviewed_text, reviewed_brief=row.reviewed_brief,
                  judge_model=row.judge_model, status=row.status, feedback=row.feedback)


def add_review(session, draft_id, review, *, slot=None, revision=None):
    session.add(DraftReview(draft_id=draft_id, candidate_slot=slot, revision_number=revision,
                            overall_score=review.feedback.scores.overall() if review.feedback else None,
                            **review.model_dump()))


def detail(session, draft):
    comparison = None
    if draft.comparison_meta is not None:
        scores = {r.candidate_slot: r for r in repo.original_reviews(session, draft.id)}
        candidates = [dict(id=c.slot, provider=c.provider, model=c.model, post=c.original_text,
                           review=scores[c.slot].feedback, overall_score=scores[c.slot].overall_score)
                      for c in repo.candidates(session, draft.id)]
        comparison = dict(**draft.comparison_meta, candidates=candidates,
                          post=next(c["post"] for c in candidates
                                    if c["id"] == draft.comparison_meta["selected_candidate_id"]))
        if comparison.get("knowledge"):
            comparison["knowledge"] = issue(KnowledgeApplication.model_validate(comparison["knowledge"]))
    current = repo.current_review(session, draft.id)
    state = current.status if current else "unreviewed"
    if not current and session.scalar(select(repo.has_reviews(draft.id))):
        state = "stale"
    revision = repo.latest_revision(session, draft.id)
    manual = repo.latest_manual_review(session, draft.id)
    return Detail(id=draft.id, title=draft.title, editor_text=draft.editor_text, form=saved_form(draft),
                  version=draft.version, generation_brief=draft.generation_brief, comparison=comparison,
                  selected_slot=draft.selected_slot, created_at=draft.created_at, updated_at=draft.updated_at,
                  review_state=state, current_review=read_review(current) if current else None,
                  latest_manual_review=read_review(manual) if manual else None,
                  latest_revision=Revision(number=revision.number, origin=revision.origin,
                                           editor_text=revision.editor_text, form=revision.form_snapshot,
                                           selected_slot=revision.selected_slot, created_at=revision.created_at))


def create(session, payload):
    canonical = json.dumps(payload.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    digest = sha256(canonical.encode()).hexdigest()
    comparison = payload.comparison
    metadata = comparison.model_dump(mode="json", exclude={"post", "candidates", "knowledge"}) if comparison else None
    if comparison and comparison.knowledge:
        metadata["knowledge"] = stored(comparison.knowledge, payload.generation_brief)
    with transaction(session):
        draft_id = repo.insert_once(session, dict(
            create_key=payload.create_key, initial_payload_digest=digest, title=payload.title,
            editor_text=payload.editor_text, **form_values(payload.form),
            selected_slot=payload.selected_slot or (comparison.selected_candidate_id if comparison else None),
            generation_brief=payload.generation_brief.model_dump() if comparison else None,
            comparison_meta=metadata,
        ))
        if draft_id is None:
            draft = repo.by_key(session, payload.create_key)
            if draft is None or draft.initial_payload_digest != digest:
                raise HTTPException(409, "Creation key conflict.")
            return detail(session, draft), False
        draft = require(repo.get(session, draft_id))
        if comparison:
            for ordinal, c in enumerate(comparison.candidates):
                session.add(DraftCandidate(draft_id=draft_id, ordinal=ordinal, slot=c.id, provider=c.provider,
                                           model=c.model, original_text=c.post))
            session.flush()
            for c in comparison.candidates:
                add_review(session, draft_id, Review(reviewed_text=c.post, reviewed_brief=payload.generation_brief,
                           judge_model=comparison.judge_model, status=comparison.judge_status, feedback=c.review),
                           slot=c.id)
        repo.add_revision(session, draft, saved_form(draft), 1, "initial")
        session.flush()
        if payload.review:
            save_snapshot(session, draft, payload.review, 1)
        return detail(session, draft), True


def save_snapshot(session, draft, review, number):
    matches = review.reviewed_text == draft.editor_text and review.reviewed_brief.model_dump() == saved_form(draft)
    add_review(session, draft.id, review, revision=number if matches else None)


def retrieve(session, draft_id):
    with transaction(session):
        return detail(session, require(repo.get(session, draft_id)))


def listing(session, q, offset, limit):
    with transaction(session):
        rows = repo.list_page(session, q, offset, limit)
        items = [Summary(id=r.id, title=r.title, preview=r.preview, version=r.version, updated_at=r.updated_at,
                         review_state=r.status or ("stale" if r.has_reviews else "unreviewed"))
                 for r in rows[:limit]]
        return Page(items=items, offset=offset, limit=limit, has_more=len(rows) > limit)


def change(session, draft_id, patch):
    with transaction(session):
        draft = require(repo.get(session, draft_id, exclusive=True))
        if draft.version != patch.expected_version:
            conflict(draft)
        fields = patch.model_dump(include={"title", "editor_text", "selected_slot"}, exclude_unset=True)
        if patch.form:
            fields.update(form_values(patch.form))
        changed = {key: value for key, value in fields.items() if getattr(draft, key) != value}
        if changed.get("selected_slot") and patch.selected_slot not in {c.slot for c in repo.candidates(session, draft_id)}:
            raise HTTPException(422, "Unknown selected candidate.")
        review = patch.review
        if review:
            last = session.scalar(select(DraftReview).where(DraftReview.draft_id == draft_id,
                                  DraftReview.candidate_slot.is_(None)).order_by(DraftReview.created_at.desc()).limit(1))
            if last and read_review(last) == review:
                review = None
        if changed or review:
            if repo.conditional_update(session, draft_id, patch.expected_version, changed) is None:
                conflict(draft)
            number = repo.latest_revision(session, draft_id).number
            if changed.keys() - {"title"}:
                number += 1
                repo.add_revision(session, draft, saved_form(draft), number, patch.origin)
                session.flush()
            if review:
                save_snapshot(session, draft, review, number)
        return detail(session, draft)


def remove(session, draft_id, version):
    with transaction(session):
        if repo.conditional_delete(session, draft_id, version) is None:
            conflict(require(repo.get(session, draft_id)))


def history(session, draft_id, offset, limit):
    with transaction(session):
        require(repo.get(session, draft_id))
        latest = repo.latest_revision(session, draft_id)
        rows = repo.revision_page(session, draft_id, offset, limit)
        return RevisionPage(items=rows[:limit], current_number=latest.number if latest else 0,
                            has_more=len(rows) > limit)


def snapshot(session, draft_id, revision_id):
    row = repo.revision_by_id(session, draft_id, revision_id)
    if row is None:
        raise HTTPException(404, "Revision not found.")
    return Revision(number=row.number, origin=row.origin, created_at=row.created_at,
                    editor_text=row.editor_text, form=row.form_snapshot, selected_slot=row.selected_slot)


def inspect_revision(session, draft_id, revision_id):
    with transaction(session):
        return snapshot(session, draft_id, revision_id)


def restore(session, draft_id, revision_id, version):
    with transaction(session):
        draft = require(repo.get(session, draft_id, exclusive=True))
        if draft.version != version:
            conflict(draft)
        old = snapshot(session, draft_id, revision_id)
        values = dict(editor_text=old.editor_text, selected_slot=old.selected_slot, **form_values(old.form))
        if any(getattr(draft, key) != value for key, value in values.items()):
            if repo.conditional_update(session, draft_id, version, values) is None:
                conflict(draft)
            number = repo.latest_revision(session, draft_id).number + 1
            repo.add_revision(session, draft, saved_form(draft), number, "restore")
            session.flush()
        return detail(session, draft)
