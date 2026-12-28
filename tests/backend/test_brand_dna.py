import unittest

from pydantic import ValidationError

from backend.examples.day10_style import STORIES, GROUPS
from backend.schemas.brand_dna import (
    AppliedStyle, BrandProfile, Grounding, Onboarding, Preferences, RequestChoices, Suggestion,
)
from backend.services.brand_dna import accept, modify, reject, remove_approval, resolve, review_analysis
from backend.services.writing_style import analyze_samples


class BrandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = BrandProfile(name="Notes", enabled=True)
        cls.review = review_analysis(cls.profile, analyze_samples(STORIES))

    def test_cold_start_pending_and_mixed(self):
        defaults = Preferences(tone="formal")
        for profile in (None, self.profile, self.review.profile):
            result = resolve(profile, defaults=defaults)
            self.assertEqual(result.effective, defaults)
            self.assertIsNone(result.snapshot)
        self.assertEqual(len(self.review.pending), 2)
        self.assertFalse(review_analysis(self.profile, analyze_samples(GROUPS["C"])).pending)

    def test_accept_one_remove_reject(self):
        review = accept(self.review, "ending")
        self.assertEqual([s.field for s in review.pending], ["first_person"])
        self.assertEqual(review.profile.approved[0].evidence.samples, (1, 2))
        self.assertEqual(resolve(review.profile).effective, Preferences(ending="question"))
        rejected = reject(review, "first_person")
        self.assertEqual(rejected.profile, review.profile)
        self.assertFalse(rejected.pending)
        self.assertEqual(remove_approval(rejected.profile, "ending"), self.profile)
        with self.assertRaises(ValueError):
            accept(rejected, "first_person")

    def test_modify_is_explicit(self):
        review = modify(self.review, "ending", "reflective")
        self.assertEqual(review.profile.explicit.ending, "reflective")
        self.assertEqual(review.profile.edited_evidence[0].support, 2)
        self.assertFalse(review.profile.approved)
        self.assertEqual(resolve(review.profile).effective.ending, "reflective")
        with self.assertRaises(ValidationError):
            modify(self.review, "ending", "frequent")

    def test_manual_default_and_override(self):
        profile = BrandProfile(name="Manual", enabled=True, explicit=Preferences(
            tone="direct", post_length="short", narrative="story", detail="overview"))
        defaults = Preferences(narrative="explanation", paragraph="varied")
        self.assertEqual(resolve(profile, defaults=defaults).effective.narrative, "story")
        request = RequestChoices(detailed_explanation=True, explicit=Preferences(tone="formal"))
        result = resolve(profile, request=request, defaults=defaults)
        self.assertEqual(result.effective, Preferences(tone="formal", narrative="explanation",
                                                       paragraph="varied"))
        self.assertIsNone(result.snapshot)

    def test_precedence_and_determinism(self):
        approved = accept(self.review, "ending").profile.approved
        profile = BrandProfile(name="Example", enabled=True, approved=approved,
                               explicit=Preferences(ending="reflective", tone="direct"))
        self.assertEqual(resolve(profile).effective.ending, "reflective")
        request = RequestChoices(explicit=Preferences(ending="statement"))
        result = resolve(profile, request=request)
        self.assertEqual(result, resolve(profile, request=request))
        self.assertEqual(result.effective.ending, "statement")
        self.assertEqual(result.snapshot.preferences, Preferences(tone="direct"))

    def test_grounding_wins(self):
        request = RequestChoices(explicit=Preferences(narrative="story", opening="anecdote",
                                                     first_person="frequent", tone="direct"))
        result = resolve(self.profile, request=request,
                         grounding=Grounding(allow_story=False, allow_first_person=False))
        self.assertEqual(result.effective, Preferences(tone="direct"))

    def test_expression_collision(self):
        with self.assertRaises(ValidationError):
            Preferences(preferred=["Next  step"], avoided=["NEXT step"])
        profile = BrandProfile(name="Example", enabled=True, explicit=Preferences(
            preferred=["Next step", "Example"], avoided=["Finally"]))
        request = RequestChoices(explicit=Preferences(avoided=["NEXT STEP"]))
        result = resolve(profile, request=request)
        self.assertEqual(result.snapshot.preferences.preferred, ("Example",))
        self.assertEqual(result.effective.avoided, ("NEXT STEP",))

    def test_disable_and_reset(self):
        profile = accept(self.review, "ending").profile
        disabled = BrandProfile(**{**profile.model_dump(), "enabled": False})
        self.assertEqual(disabled.approved, profile.approved)
        request = RequestChoices(explicit=Preferences(emoji="avoid"))
        self.assertEqual(resolve(disabled, request=request), resolve(None, request=request))
        self.assertEqual(resolve(disabled, request=request).effective.emoji, "avoid")
        self.assertIsNone(resolve(None).snapshot)

    def test_serialization(self):
        profile = BrandProfile(name="Private", enabled=True, version=7,
                               background=Onboarding(role="Engineer"),
                               approved=accept(self.review, "ending").profile.approved)
        raw = profile.model_dump_json(exclude_none=True)
        self.assertEqual(BrandProfile.model_validate_json(raw), profile)
        snapshot = resolve(profile).snapshot
        self.assertEqual((snapshot.profile_id, snapshot.version), (profile.id, 7))
        compact = snapshot.model_dump_json(exclude_none=True)
        self.assertEqual(AppliedStyle.model_validate_json(compact), snapshot)
        for key in ("Private", "Engineer", "evidence", "pending"):
            self.assertNotIn(key, compact)
        for key in ("demo", "feedback", "technical_terms", "pending", "text"):
            self.assertNotIn(key, raw)

    def test_limits(self):
        for args in ({"name": " "}, {"name": "x" * 81}, {"name": "a", "version": 0},
                     {"name": "a", "enabled": "true"}, {"name": "a", "instructions": "x"},
                     {"name": "a", "background": {"role": "a" * 121}},
                     {"name": "a", "background": {"goals": ["a"] * 6}},
                     {"name": "a", "background": {"goals": ["字" * 120] * 5,
                      "pillars": ["字" * 120] * 5, "role": "字" * 120, "industry": "字" * 120}},
                     {"name": "a", "explicit": {"preferred": ["x" * 41]}},
                     {"name": "a", "explicit": {"avoided": list("abcdef")}}):
            with self.assertRaises(ValidationError):
                BrandProfile(**args)
        with self.assertRaises(ValidationError):
            Suggestion(field="ending", value="question", evidence=self.review.pending[0].evidence)
