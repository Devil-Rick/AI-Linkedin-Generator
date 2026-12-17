import unittest
from unittest.mock import patch
from backend.services.writing_quality import analyze_candidates
import asyncio
from backend.workflows.generation.graph import run_generation
from backend.schemas.post_request import PostRequest

EXAMPLES = [
    "Excited to share my latest learning journey! Docker has been a game-changer. The biggest takeaway? Never stop learning.",
    "I spent two hours debugging the connection between React and FastAPI. Changing the host to the Docker Compose service name finally fixed it.",
    "Redis stores cached values. Redis expiration policies determine how long those values remain available.",
    "I learned about Docker. I learned about networking. I learned about containers.",
    "I configured FastAPI inside Docker and reduced deployment time by 80%.",
    "Finally understood Docker networking.",
]

class QualityTests(unittest.TestCase):
    def test_examples(self):
        for i,draft in enumerate(EXAMPLES):
            report = analyze_candidates("I configured FastAPI inside Docker." if i==4 else draft,[draft]).reports[0]
            kinds = [f.kind for f in report.findings]
            for f in report.findings:
                for s in f.draft_evidence:
                    self.assertEqual(draft[s.start:s.end],s.text)
            if i==0: self.assertEqual(kinds.count("possible_formula"),4)
            if i==2: self.assertEqual(kinds,[])
            if i==3: self.assertIn("opening",kinds)
            if i==4: self.assertEqual(report.findings[0].draft_evidence[0].text,"80%")
            if i==5: self.assertTrue(report.limited_sample)

    def test_similarity(self):
        pair=analyze_candidates("Redis",["Redis stores values.","Redis stores keys."])
        self.assertAlmostEqual(pair.bigram_jaccard,1/3)
        self.assertIsNone(analyze_candidates("Redis",["Redis"]).bigram_jaccard)

    def test_default_generation_skips_diagnostics_and_preserves_judge_input(self):
        with patch("backend.services.comparison_service.LLMService.generate_gemini",return_value="First draft."), \
             patch("backend.services.comparison_service.LLMService.generate_groq",return_value="Second draft."), \
             patch("backend.services.writing_quality.analyze_candidates",side_effect=AssertionError("automatic diagnostics")) as diagnostics, \
             patch("backend.services.comparison_service.event") as events, \
             patch("backend.services.comparison_service.review_candidates") as review:
            asyncio.run(run_generation(PostRequest(learning_text="I configured FastAPI.",audience="Engineers")))
            self.assertEqual([c.post for c in review.call_args.args[1]],["First draft.","Second draft."])
            diagnostics.assert_not_called()
            self.assertFalse(any(c.kwargs.get("operation") == "draft_analysis" for c in events.call_args_list))
