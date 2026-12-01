import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch
from dotenv import load_dotenv
from pydantic import ValidationError

from backend.core import config
from backend.schemas.score_response import Candidate, ComparisonResponse, JudgeOutput, JUDGE_JSON_MAX_CHARS
from backend.schemas.post_request import PostRequest
from backend.services.llm_service import LLMService, ConfigurationError
from backend.services.comparison_service import ComparisonService
from backend.services.score_service import ScoreService
from tests.backend.test_api import report


class ConfigurationTests(unittest.TestCase):
    def test_defaults_and_empty_models(self):
        for value in ("", "  "):
            with self.subTest(value=value), patch.dict(os.environ, {"GEMINI_MODEL": value, "GROQ_MODEL": value, "JUDGE_MODEL": value}, clear=True):
                self.assertEqual(config.model_for("gemini"), "gemini-2.5-flash")
                self.assertEqual(config.model_for("groq"), "openai/gpt-oss-120b")
                self.assertEqual(config.judge_model(), "gemini-2.5-flash")
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(config.judge_model(), "gemini-2.5-flash")

    def test_settings_are_not_cached(self):
        with patch.dict(os.environ, {"GEMINI_MODEL": " custom ", "JUDGE_MODEL": " "}):
            self.assertEqual(config.judge_model(), "custom")
            os.environ["GEMINI_MODEL"] = "changed"
            self.assertEqual(config.judge_model(), "changed")
            os.environ["JUDGE_MODEL"] = " judge "
            self.assertEqual(config.judge_model(), "judge")

    def test_credential_alias_and_precedence(self):
        with patch.dict(os.environ, {"Gemini_API_Key": "legacy"}, clear=True):
            self.assertEqual(config.api_key("gemini"), "legacy")
            os.environ["GEMINI_API_KEY"] = "canonical"
            self.assertEqual(config.api_key("gemini"), "canonical")
            with self.assertRaises(ConfigurationError):
                config.api_key("groq")

    def test_dotenv_preserves_process_values(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"GEMINI_MODEL": "process"}, clear=True):
            path = Path(directory) / ".env"
            path.write_text("GEMINI_MODEL=file\nGROQ_MODEL=file-groq\n")
            load_dotenv(path, override=False)
            self.assertEqual(config.model_for("gemini"), "process")
            self.assertEqual(config.model_for("groq"), "file-groq")

    def test_missing_keys_fail_only_when_provider_called(self):
        with patch.dict(os.environ, {}, clear=True):
            for provider in ("gemini", "groq"):
                with self.subTest(provider=provider), self.assertRaises(ConfigurationError):
                    getattr(LLMService, "generate_" + provider)("test")

    def test_model_metadata_matches_real_adapter_arguments(self):
        from google.genai import types
        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake", "GROQ_API_KEY": "fake", "GEMINI_MODEL": " ", "GROQ_MODEL": " ", "JUDGE_MODEL": " "}, clear=True), patch("google.genai.Client") as gemini, patch("httpx.Client") as groq:
            generate = gemini.return_value.__enter__.return_value.models.generate_content
            def response(**kwargs):
                text = json.dumps({"reviews": [report("draft-a"), report("draft-b")]}) if kwargs["config"].response_mime_type else "Gemini draft"
                return MagicMock(text=text, candidates=[MagicMock(finish_reason=types.FinishReason.STOP)])
            generate.side_effect = response
            post = groq.return_value.__enter__.return_value.post
            post.return_value.json.return_value = {"choices": [{"finish_reason": "stop", "message": {"content": "Groq draft"}}]}
            result = ComparisonService.generate(PostRequest(learning_text="A useful lesson learned", audience="Developers"))
            self.assertEqual(result.candidates[0].model, generate.call_args_list[0].kwargs["model"])
            self.assertEqual(result.judge_model, generate.call_args_list[1].kwargs["model"])
            self.assertEqual(result.candidates[1].model, post.call_args.kwargs["json"]["model"])
            self.assertEqual(result.judge_model, "gemini-2.5-flash")


class JudgeSizeTests(unittest.TestCase):
    def test_large_schema_valid_judge_passes_adapter_and_service(self):
        from google.genai import types
        reviews = [report("draft-a"), report("draft-b")]
        for review in reviews:
            review["rationale"] = "r" * 1500
            review["improvements"] = ["i" * 1500] * 4
        raw = json.dumps({"reviews": reviews})
        # Reproduce the audited exact serialized length without violating schema.
        while len(raw) > 13805:
            for index in range(4):
                if len(reviews[1]["improvements"][index]) > 1:
                    reviews[1]["improvements"][index] = reviews[1]["improvements"][index][:-1]
                    break
            raw = json.dumps({"reviews": reviews})
        self.assertEqual(len(raw), 13805)
        JudgeOutput.model_validate_json(raw)
        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake"}), patch("google.genai.Client") as factory:
            response = factory.return_value.__enter__.return_value.models.generate_content.return_value
            response.candidates = [MagicMock(finish_reason=types.FinishReason.STOP)]
            response.text = raw
            candidates = [Candidate(id=cid, provider="test", model="test", post="Draft") for cid in ("draft-a", "draft-b")]
            result = ScoreService.review(PostRequest(learning_text="A useful lesson learned", audience="Developers"), candidates, model="judge")
            self.assertEqual(len(result.reviews), 2)
            with self.assertRaises(ValueError):
                LLMService.generate_gemini("draft request")

    def test_invalid_judge_transport(self):
        for raw in (None, "", "  ", "not json", "{", " " * (JUDGE_JSON_MAX_CHARS + 1)):
            with self.subTest(length=len(raw) if isinstance(raw, str) else None), self.assertRaises(ValueError):
                LLMService._judge_text(raw)
        with self.assertRaises(ValueError):
            LLMService._judge_text(json.dumps({"padding": "x" * JUDGE_JSON_MAX_CHARS}))

    def test_maximum_schema_with_unicode_escaping_fits_bound(self):
        reviews = []
        for _ in range(2):
            r = report("x" * 40)
            r.update(rationale=chr(0x1F600) * 1500, improvements=[chr(0x1F600) * 1500] * 5, concerns=[chr(0x1F600) * 1500] * 5)
            reviews.append(r)
        raw = json.dumps({"reviews": reviews}, ensure_ascii=True)
        self.assertLess(len(raw), JUDGE_JSON_MAX_CHARS)
        JudgeOutput.model_validate_json(LLMService._judge_text(raw))

    def test_draft_limit_is_unchanged(self):
        self.assertEqual(len(LLMService._text("x" * 12000)), 12000)
        with self.assertRaises(ValueError):
            LLMService._text("x" * 12001)


class ResponseContractTests(unittest.TestCase):
    def payload(self):
        return dict(post="Draft", selected_candidate_id="a", recommended_candidate_id="a", judge_status="reviewed", judge_model="judge", warnings=[], candidates=[dict(id="a", provider="gemini", model="writer", post="Draft", review=report("a"), overall_score=8)])

    def test_valid_partial_and_manual_responses(self):
        for cid in ("a", "edited-draft"):
            data = self.payload()
            data.update(selected_candidate_id=cid, recommended_candidate_id=cid)
            data["candidates"][0].update(id=cid, review=report(cid))
            ComparisonResponse.model_validate(data)

    def test_valid_unavailable_responses(self):
        data = self.payload()
        data.update(judge_status="unavailable", recommended_candidate_id=None)
        data["candidates"][0].update(review=None, overall_score=None)
        ComparisonResponse.model_validate(data)

    def test_invalid_cross_field_relationships(self):
        base = self.payload()
        changes = [dict(candidates=[]), dict(candidates=base["candidates"] * 2), dict(selected_candidate_id="missing"), dict(recommended_candidate_id="missing"), dict(post="Different"), dict(recommended_candidate_id=None), dict(judge_status="unavailable")]
        for change in changes:
            with self.subTest(change=list(change)), self.assertRaises(ValidationError):
                ComparisonResponse.model_validate(base | change)
        for change in (dict(review=report("wrong")), dict(review=None), dict(overall_score=None), dict(overall_score=7), dict(overall_score=float("nan"))):
            data = copy.deepcopy(base)
            data["candidates"][0].update(change)
            with self.subTest(candidate_change=list(change)), self.assertRaises(ValidationError):
                ComparisonResponse.model_validate(data)

    def test_unavailable_cannot_contain_partial_review_metadata(self):
        for change in (dict(review=None), dict(overall_score=None)):
            data = self.payload()
            data.update(judge_status="unavailable", recommended_candidate_id=None)
            data["candidates"][0].update(change)
            with self.assertRaises(ValidationError):
                ComparisonResponse.model_validate(data)
