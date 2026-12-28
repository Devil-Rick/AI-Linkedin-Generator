"""Draft queries. Callers own the transaction."""
from sqlalchemy import delete, exists, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert

from backend.models.draft import Draft, DraftCandidate, DraftReview, DraftRevision


def insert_once(session, values):
    statement = insert(Draft).values(**values).on_conflict_do_nothing(index_elements=[Draft.create_key])
    return session.scalar(statement.returning(Draft.id))


def by_key(session, key):
    return session.scalar(select(Draft).where(Draft.create_key == key).with_for_update(read=True))


def get(session, draft_id, *, exclusive=False):
    query = select(Draft).where(Draft.id == draft_id).with_for_update(read=not exclusive)
    return session.scalar(query)


def candidates(session, draft_id):
    return session.scalars(select(DraftCandidate).where(DraftCandidate.draft_id == draft_id)
                           .order_by(DraftCandidate.ordinal)).all()


def latest_revision(session, draft_id):
    return session.scalar(select(DraftRevision).where(DraftRevision.draft_id == draft_id)
                          .order_by(DraftRevision.number.desc()).limit(1))


def add_revision(session, draft, form, number, origin):
    session.add(DraftRevision(draft_id=draft.id, number=number, origin=origin,
                              editor_text=draft.editor_text, selected_slot=draft.selected_slot,
                              form_snapshot=form))


def original_reviews(session, draft_id):
    return session.scalars(select(DraftReview).where(DraftReview.draft_id == draft_id,
                           DraftReview.candidate_slot.is_not(None))).all()


def matching_reviews():
    brief = func.jsonb_build_object("learning_text", Draft.current_source, "audience", Draft.audience,
                                    "style", Draft.style)
    return (select(DraftReview).where(DraftReview.draft_id == Draft.id,
                                      DraftReview.reviewed_text == Draft.editor_text,
                                      DraftReview.reviewed_brief == brief)
            .order_by(DraftReview.created_at.desc(), DraftReview.candidate_slot.is_(None).desc(),
                      (DraftReview.candidate_slot == Draft.selected_slot).desc().nulls_last(),
                      DraftReview.id.desc()).limit(1).correlate(Draft))


def current_review(session, draft_id):
    return session.scalar(matching_reviews().join(Draft, Draft.id == DraftReview.draft_id)
                          .where(Draft.id == draft_id))


def has_reviews(draft_id):
    return exists().where(DraftReview.draft_id == draft_id)


def list_page(session, q, offset, limit):
    current = matching_reviews().with_only_columns(DraftReview.status).scalar_subquery()
    query = select(Draft.id, Draft.title, Draft.updated_at, Draft.version,
                   func.left(Draft.editor_text, 160).label("preview"), current.label("status"),
                   has_reviews(Draft.id).label("has_reviews"))
    if q:
        query = query.where(or_(Draft.title.icontains(q, autoescape=True),
                                Draft.editor_text.icontains(q, autoescape=True)))
    return session.execute(query.order_by(Draft.updated_at.desc(), Draft.id.desc())
                           .offset(offset).limit(limit + 1)).mappings().all()


def conditional_update(session, draft_id, version, values):
    return session.scalar(update(Draft).where(Draft.id == draft_id, Draft.version == version)
                          .values(**values, version=Draft.version + 1).returning(Draft.id))


def conditional_delete(session, draft_id, version):
    return session.scalar(delete(Draft).where(Draft.id == draft_id, Draft.version == version)
                          .returning(Draft.id))


def latest_manual_review(session, draft_id):
    query = (select(DraftReview).where(DraftReview.draft_id == draft_id,
                                       DraftReview.candidate_slot.is_(None))
             .order_by(DraftReview.created_at.desc(), DraftReview.id.desc()).limit(1))
    return session.scalar(query)


def revision_page(session, draft_id, offset, limit):
    query = (select(DraftRevision.id, DraftRevision.number, DraftRevision.origin, DraftRevision.created_at)
             .where(DraftRevision.draft_id == draft_id)
             .order_by(DraftRevision.number.desc()).offset(offset).limit(limit + 1))
    return session.execute(query).mappings().all()


def revision_by_id(session, draft_id, revision_id):
    return session.scalar(select(DraftRevision).where(
        DraftRevision.draft_id == draft_id, DraftRevision.id == revision_id))
