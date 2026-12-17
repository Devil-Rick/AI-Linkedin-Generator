"""Regression cases for evidence meaning and safe generation boundaries."""
import json
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend.main import app
from backend.schemas.post_request import PostRequest
from backend.schemas.writing_intelligence import EvidenceIntegrityError, WritingIntelligenceProfile
import asyncio
from backend.workflows.generation.graph import run_generation
from backend.services.nlp_service import analyze_text
from backend.services.prompt_service import PromptService


def outcomes(source):
    return [s for s in analyze_text(source).experiences if s.label == "outcome"]


class Day05EvidenceTests(unittest.TestCase):
    def test_fragments_retain_effort_and_discovery_without_success(self):
        source = "Spent three hours debugging FastAPI and Redis. Turns out localhost was the problem."
        p = analyze_text(source)
        self.assertEqual([s.label for s in p.experiences], ["effort", "discovery"])
        self.assertIsNone(p.experiences[0].actor)
        self.assertIn("localhost", p.experiences[1].evidence.text)
        self.assertEqual(p.narrative_plan.primary.strategy, "technical_insight")
        self.assertNotEqual(p.narrative_plan.primary.ending, "stated_outcome")

    def test_negative_outcomes_protect_the_narrative(self):
        cases = ["It never connected.", "The connection still fails.",
                 "I couldn't resolve the issue.", "I haven't figured it out yet.",
                 "The approach didn't work.", "The problem remains unresolved.",
                 "I can't resolve the issue."]
        for source in cases:
            with self.subTest(source=source):
                p = analyze_text(source)
                result = [s for s in p.experiences if s.label == "outcome"]
                self.assertTrue(result)
                self.assertIn(result[-1].outcome_state, {"failed", "unresolved"})
                self.assertEqual(p.narrative_plan.primary.strategy, "unresolved_problem")
                self.assertIsNone(p.narrative_plan.alternative)
                self.assertIn("resolution", p.narrative_plan.missing_context)

    def test_attempt_and_negative_result(self):
        p = analyze_text("I tried connecting Redis to FastAPI, but it never connected.")
        self.assertEqual([s.label for s in p.experiences], ["action", "outcome"])
        self.assertEqual(p.experiences[0].actor.text, "I")
        self.assertIn("Redis", p.experiences[0].target.text)
        self.assertEqual(p.experiences[1].outcome_state, "unresolved")
        self.assertEqual(p.experiences[1].related_event, 0)
        self.assertEqual(p.experiences[1].connector.text, "but")

    def test_failure_then_success_and_reverse_mention_order(self):
        for source in ["The connection failed twice before it finally worked.",
                       "It failed initially, but eventually worked.",
                       "It worked after it failed.",
                       "It kept failing, but it finally worked.",
                       "It works now. It failed yesterday."]:
            with self.subTest(source=source):
                p = analyze_text(source)
                self.assertEqual(len([s for s in p.experiences if s.label == "outcome"]), 2)
                self.assertNotEqual(p.narrative_plan.primary.strategy, "unresolved_problem")
                self.assertEqual(p.narrative_plan.primary.ending, "stated_outcome")

    def test_later_failure_is_not_overridden_by_historical_success(self):
        p = analyze_text("It worked yesterday, but the connection still fails.")
        self.assertEqual(p.narrative_plan.primary.strategy, "unresolved_problem")

    def test_uncertain_outcome_is_not_success(self):
        for source in ["It might work.", "I don't know whether it worked.",
                       "It never failed.", "I think Redis works.", "It will work tomorrow."]:
            with self.subTest(source=source):
                self.assertEqual(outcomes(source)[-1].outcome_state, "uncertain")
                self.assertNotEqual(analyze_text(source).narrative_plan.primary.ending, "stated_outcome")
                p = analyze_text(source)
                prompt = json.loads(PromptService.build_prompts(source, "Practical", "Engineers", p)[0].user)
                selected = [s for row in prompt["context"]["evidence"] for s in row["signals"]
                            if s["kind"] == "outcome"]
                self.assertTrue(selected)
                self.assertTrue(all(s["outcome"] == "uncertain" for s in selected))

    def test_emotion_target_is_not_an_achievement(self):
        p = analyze_text("I'm proud of my teammate for completing the project.")
        e = p.emotions[0]
        self.assertEqual(e.actor.text, "I")
        self.assertEqual(e.target.text, "of my teammate for completing the project.")
        self.assertEqual(e.basis, "explicit")
        self.assertNotEqual(p.narrative_plan.primary.strategy, "achievement")
        prompt = json.loads(PromptService.build_prompts(p.source, "Practical", "Engineers", p)[0].user)
        self.assertIn("my teammate", prompt["context"]["evidence"][0]["text"])

    def test_third_party_and_reported_emotions_are_not_author_hints(self):
        p = analyze_text("My colleague said she was excited, but I was worried.")
        self.assertEqual([e.label for e in p.emotions], ["excitement", "concern"])
        self.assertEqual(p.emotions[0].actor.text, "she")
        self.assertEqual(p.emotions[0].certainty, "reported")
        self.assertTrue(p.emotions[1].author_emotion())
        prompt = json.loads(PromptService.build_prompts(p.source, "Practical", "Engineers", p)[0].user)
        signals = [s for row in prompt["context"]["evidence"] for s in row["signals"]]
        self.assertEqual(signals[0]["actor"], "she")
        self.assertEqual(signals[0]["certainty"], "reported")
        self.assertEqual(signals[1]["actor"], "I")
        self.assertEqual(signals[1]["kind"], "concern")
        p = analyze_text("My teammate was excited, but I wasn't convinced.")
        self.assertFalse(any(e.author_emotion() for e in p.emotions))
        self.assertNotEqual(p.narrative_plan.primary.strategy, "experience")

    def test_temporal_emotional_contrast(self):
        p = analyze_text("I was frustrated yesterday, but today I'm optimistic.")
        self.assertEqual([e.label for e in p.emotions], ["frustration", "optimism"])
        self.assertEqual([e.temporal.text for e in p.emotions], ["yesterday", "today"])
        self.assertEqual([e.temporal_scope for e in p.emotions], ["past", "present"])

    def test_negation_quotes_and_hypothetical_context(self):
        for source in ["I was not excited.", "I wasn't excited.", "I never felt proud.",
                       "If I was excited, I would try Redis.", 'My colleague said "I was proud."']:
            with self.subTest(source=source):
                self.assertFalse(any(e.author_emotion() for e in analyze_text(source).emotions))
        p = analyze_text("I might try Redis next week.")
        self.assertEqual(p.experiences[-1].label, "future_intention")
        self.assertEqual(p.experiences[-1].certainty, "possible")
        self.assertEqual(p.experiences[-1].temporal_scope, "future")
        p = analyze_text("If I tried Redis, it worked.")
        self.assertTrue(all(e.certainty == "hypothetical" for e in p.experiences))
        self.assertNotEqual(p.narrative_plan.primary.ending, "stated_outcome")

    def test_quoted_object_does_not_erase_action(self):
        p = analyze_text('I tried the documented "service name", but the connection still fails.')
        self.assertEqual(p.experiences[0].certainty, "asserted")
        self.assertIn('"service name"', p.experiences[0].target.text)
        self.assertEqual(p.narrative_plan.primary.strategy, "unresolved_problem")
        p = analyze_text('I read "I built a calendar" yesterday.')
        self.assertFalse(p.intents)
        self.assertTrue(all(e.certainty == "reported" for e in p.experiences))

    def test_report_marker_after_fact_does_not_erase_fact(self):
        p = analyze_text("I tried Redis and said it never connected.")
        self.assertEqual(p.experiences[0].certainty, "asserted")
        self.assertEqual(p.experiences[-1].certainty, "reported")

    def test_reaction_is_evidence_not_a_forced_emotion(self):
        p = analyze_text("I spent hours debugging. When it finally worked, I just sat there smiling.")
        self.assertEqual([e.label for e in p.experiences], ["effort", "outcome", "reaction"])
        self.assertEqual(p.experiences[1].outcome_state, "successful")
        self.assertFalse(p.emotions)

    def test_neutral_and_sparse_sources(self):
        p = analyze_text("FastAPI supports asynchronous endpoints.")
        self.assertFalse(p.experiences)
        self.assertFalse(p.emotions)
        self.assertEqual(p.narrative_plan.primary.strategy, "educational_explanation")
        self.assertEqual(analyze_text("Docker.").status, "insufficient_context")
        for source in ["I work with FastAPI.", "I worked at a library.", "It works by caching values."]:
            with self.subTest(source=source):
                self.assertFalse(outcomes(source))

    def test_unicode_and_every_nested_evidence_span(self):
        source = "🚀 I’m proud of my teammate today. It failed initially, but it finally worked."
        p = analyze_text(source)
        self.assertEqual(p.source, source)
        p.check_evidence()
        raw = p.model_dump()
        raw["emotions"][0]["target"]["text"] = "invented"
        with self.assertRaises(EvidenceIntegrityError):
            WritingIntelligenceProfile.model_validate(raw)
        raw = p.model_dump()
        raw["experiences"][-1]["related_event"] = 999
        with self.assertRaises(EvidenceIntegrityError):
            WritingIntelligenceProfile.model_validate(raw)

    def test_evidence_defect_falls_back_without_logging_source(self):
        source = PostRequest(learning_text="Private source contains Redis.", audience="Engineers")
        with patch("backend.services.comparison_service.analyze_text", side_effect=EvidenceIntegrityError(source.learning_text)), \
             patch("backend.services.comparison_service.LLMService.generate_gemini", return_value="First draft.") as writer, \
             patch("backend.services.comparison_service.LLMService.generate_groq", return_value="Second draft."), \
             patch("backend.services.comparison_service.review_candidates"), \
             patch("backend.services.comparison_service.event") as events:
            asyncio.run(run_generation(source))
        prompt = writer.call_args.args[0]
        self.assertEqual(json.loads(prompt.user)["source"], source.learning_text)
        self.assertNotIn("context", json.loads(prompt.user))
        self.assertIn("nlp_evidence_defect", [c.args[0] for c in events.call_args_list])
        self.assertNotIn(source.learning_text, str(events.call_args_list))

    def test_programming_errors_propagate_and_are_sanitized(self):
        for error in (ValueError("private payload"), RuntimeError("private payload")):
            with self.subTest(error=type(error).__name__), \
                 patch("backend.services.comparison_service.analyze_text", side_effect=error), \
                 patch("backend.services.comparison_service.event") as events, \
                 patch("backend.services.comparison_service.LLMService.generate_gemini") as writer:
                with self.assertRaises(type(error)):
                    asyncio.run(run_generation(PostRequest(learning_text="I tried Redis.", audience="Engineers")))
                writer.assert_not_called()
                self.assertIn("nlp_programming_defect", [c.args[0] for c in events.call_args_list])
                self.assertNotIn("private payload", str(events.call_args_list))
        with patch("backend.services.comparison_service.analyze_text", side_effect=ValueError("private payload")):
            response = TestClient(app).post("/generate-post", json={"learning_text": "I tried Redis.", "audience": "Engineers"})
        self.assertEqual(response.status_code, 500)
        self.assertTrue(response.headers.get("x-request-id"))
        self.assertNotIn("private payload", response.text)
