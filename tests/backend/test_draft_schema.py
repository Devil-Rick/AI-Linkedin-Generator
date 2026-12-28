"""Run explicitly with a migrated disposable PostgreSQL database."""
import os
import unittest
from uuid import uuid4

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.core.database import make_engine
from backend.models.draft import Draft, DraftCandidate, DraftReview, DraftRevision


@unittest.skipUnless(os.getenv("POSTGRES_DB", "").startswith("postwave_b2_lab_"), "requires schema lab")
class DraftSchemaTest(unittest.TestCase):
    def test_constraints_and_round_trip(self):
        engine = make_engine()
        self.addCleanup(engine.dispose)
        with engine.connect() as connection:
            transaction = connection.begin()
            with Session(connection) as session:
                brief = dict(learning_text="Synthetic learning example", audience="Engineers", style="Practical")

                def draft():
                    return Draft(create_key=uuid4(), initial_payload_digest="a" * 64,
                                 title="Example", editor_text="Edited", current_source="",
                                 audience="", style="Practical")

                generated, manual = draft(), draft()
                generated.generation_brief = brief
                generated.selected_slot = "draft-a"
                candidate = DraftCandidate(slot="draft-a", ordinal=0, provider="synthetic",
                                           model="demo", original_text="Original")
                generated.candidates.append(candidate)
                session.add_all([generated, manual])
                session.flush()
                revision = DraftRevision(number=1, editor_text="Edited", form_snapshot=brief,
                                         selected_slot="draft-a", origin="initial")
                feedback = dict(candidate_id="draft-a", rationale="Synthetic example",
                                scores=dict(grounding=7, audience_fit=7, hook=7, readability=7, actionability=7),
                                improvements=["Add detail"], concerns=[])
                generated.revisions.append(revision)
                session.flush()
                review = DraftReview(revision_number=1, candidate_slot="draft-a", reviewed_text="Edited", reviewed_brief=brief,
                                     judge_model="demo", status="reviewed", overall_score=7, feedback=feedback)
                generated.reviews.append(review)
                session.flush()
                session.expire_all()
                self.assertEqual(generated.candidates[0].draft.id, generated.id)
                self.assertEqual(generated.reviews[0].feedback, feedback)
                self.assertEqual(generated.revisions[0].form_snapshot, brief)
                self.assertEqual(manual.candidates, [])
                for sql in (
                    "UPDATE drafts SET selected_slot='draft-a' WHERE id=:manual",
                    "UPDATE draft_reviews SET draft_id=:manual WHERE draft_id=:generated",
                    "INSERT INTO draft_candidates SELECT gen_random_uuid(),draft_id,slot,ordinal+1,provider,model,original_text FROM draft_candidates WHERE draft_id=:generated",
                    "INSERT INTO draft_candidates SELECT gen_random_uuid(),draft_id,'draft-b',ordinal,provider,model,original_text FROM draft_candidates WHERE draft_id=:generated",
                    "UPDATE draft_reviews SET revision_number=2 WHERE draft_id=:generated",
                    "UPDATE draft_revisions SET number=0 WHERE draft_id=:generated",
                ):
                    with self.subTest(sql=sql), self.assertRaises(IntegrityError), session.begin_nested():
                        session.execute(text(sql), {"manual": manual.id, "generated": generated.id})
                        session.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
                parent_id = generated.id
                session.delete(generated)
                session.flush()
                for child in (DraftCandidate, DraftReview, DraftRevision):
                    count = select(func.count()).select_from(child).where(child.draft_id == parent_id)
                    self.assertEqual(session.scalar(count), 0)
            if transaction.is_active:
                transaction.rollback()
