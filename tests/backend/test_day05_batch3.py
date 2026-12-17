"""Frozen output parity and production-path regressions for Batch 3."""
import hashlib
import importlib.util
import json
import random
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.schemas.post_request import PostRequest
from backend.schemas.score_response import CandidateReview, JudgeOutput, Scores
import asyncio
from backend.workflows.generation.graph import run_generation
from backend.services.nlp_service import _surface, analyze_text, surface
from backend.services.narrative_service import measure
from backend.services.prompt_service import PromptService
from backend.services.writing_quality import analyze_candidates

BENCH = Path(__file__).resolve().parents[1] / "benchmarks"
FROZEN = json.loads((BENCH / "frozen/day05_batch2_profiles.json").read_text(encoding="utf-8"))
CORPUS = json.loads((BENCH / "day05_batch3_corpus.json").read_text(encoding="utf-8"))


class Batch3ParityTests(unittest.TestCase):
    def test_complete_profile_parity(self):
        self.assertEqual(hashlib.sha256((BENCH / "day05_batch3_corpus.json").read_bytes()).hexdigest(), FROZEN["corpus_sha256"])
        for case in FROZEN["snapshots"]:
            with self.subTest(case=case["name"]):
                self.assertEqual(analyze_text(case["source"]).model_dump(), case["profile"])

    def test_complete_system_and_human_prompt_parity(self):
        for case in FROZEN["snapshots"]:
            with self.subTest(case=case["name"]):
                source = case["source"]
                pair = PromptService.build_prompts(source, "Practical", "Engineers", analyze_text(source))
                self.assertEqual([vars(p) for p in pair], case["prompts"])

    def test_keyword_ties_unicode_and_boundaries_against_frozen_algorithm(self):
        spec = importlib.util.spec_from_file_location("batch2_nlp", BENCH / "frozen/day05_batch2/nlp_service.py")
        baseline = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(baseline)
        rng = random.Random(503)
        vocabulary = ["Alpha", "alpha", "café", "café", "I’m", "didn’t", "Docker", "Compose", "C++", "C#",
                      "Node.js", "Python", "3.13", "the", "and", "tried", "beta", "gamma", "123", "🚀", ".", "!", "\n"]
        for _ in range(40):
            source = " ".join(rng.choice(vocabulary) for _ in range(rng.randint(5, 200)))
            with self.subTest(source=source):
                self.assertEqual(analyze_text(source).model_dump(), baseline.analyze_text(source).model_dump())

    def test_explicit_diagnostics_remain_identical(self):
        source = next(c["source"] for c in CORPUS["cases"] if c["name"] == "repeated5000")
        p = analyze_text(source)
        report = analyze_candidates(source, CORPUS["drafts"], source_entities=p.entities)
        self.assertEqual(report.model_dump(), FROZEN["diagnostic_snapshot"])

    def test_surface_and_measurement_contracts(self):
        for source in ["", "Docker Compose\nPython 3.13 Redis", "🚀 I’m proud of café café. You and they are here!"]:
            with self.subTest(source=source):
                tokens, sentences, entities, keys = _surface(source)
                self.assertEqual(surface(source), (tokens, sentences, entities))
                p = analyze_text(source)
                self.assertEqual(measure(p), measure(p, token_keys=keys))

    def test_normalization_is_once_per_source_token(self):
        from backend.services import nlp_service
        source = "Alpha beta gamma delta epsilon zeta eta theta."
        with patch.object(nlp_service, "key", wraps=nlp_service.key) as normalize:
            p = analyze_text(source)
        # No technology entities: each token is normalized once, including punctuation.
        self.assertEqual(normalize.call_count, len(p.tokens))

    def test_only_retained_keyword_models_are_constructed(self):
        from backend.services import nlp_service
        source = next(c["source"] for c in CORPUS["cases"] if c["name"] == "varied5000")
        with patch.object(nlp_service, "Keyword", wraps=nlp_service.Keyword) as keyword:
            p = analyze_text(source)
        self.assertEqual(keyword.call_count, len(p.keywords))
        self.assertEqual(len(p.keywords), 12)

    def test_full_comparison_response_and_judge_inputs_match_baseline(self):
        spec = importlib.util.spec_from_file_location("batch2_comparison", BENCH / "frozen/day05_batch2/comparison_service.py")
        baseline = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(baseline)
        request = PostRequest(learning_text="I configured FastAPI with Redis, but it never connected.", audience="Engineers")
        for partial, judge_failure in [(False, False), (True, False), (False, True)]:
            results, judge_inputs, writer_prompts = [], [], []
            for generate in (baseline.ComparisonService.generate, lambda data: asyncio.run(run_generation(data))):
                def judge(source, candidates, **kwargs):
                    judge_inputs.append((source.model_dump(), [c.model_dump() for c in candidates], kwargs))
                    if judge_failure:
                        raise ValueError("offline judge unavailable")
                    return JudgeOutput(reviews=[CandidateReview(candidate_id=c.id,
                        scores=Scores(grounding=8 if c.id == "draft-a" else 9,
                                      audience_fit=7, hook=6, readability=8, actionability=7),
                        rationale="Synthetic review.", improvements=["Keep exact details."], concerns=[])
                        for c in candidates])
                with patch("backend.services.llm_service.LLMService.generate_gemini", return_value="First synthetic draft.") as a, \
                     patch("backend.services.llm_service.LLMService.generate_groq", side_effect=TimeoutError("offline failure") if partial else None,
                           return_value="Second synthetic draft.") as b, \
                     patch("backend.services.score_service.ScoreService.review", side_effect=judge), \
                     patch("backend.services.comparison_service.event"), \
                     patch.object(baseline, "event"):
                    result = generate(request)
                    results.append(result.model_dump())
                    writer_prompts.append((a.call_args, b.call_args))
                    self.assertEqual(a.call_count, 1)
                    self.assertEqual(b.call_count, 1)
            self.assertEqual(results[0], results[1])
            self.assertEqual(judge_inputs[0], judge_inputs[1])
            self.assertEqual(writer_prompts[0], writer_prompts[1])
