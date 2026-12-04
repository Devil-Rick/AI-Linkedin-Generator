"""Executable offline lesson and contract checks. Run with python -m tests.backend.test_judge_structured."""
import json
import unittest

from pydantic import ValidationError
from backend.schemas.score_response import JudgeOutput, Scores
from backend.services.langchain_foundation import configured_model
from backend.services.llm_service import LLMService
from backend.services.score_service import ScoreService
from backend.schemas.post_request import PostRequest
from backend.schemas.score_response import Candidate
from backend.core.exceptions import InvalidStructuredOutput
from tests.backend.test_api import report
from tests.backend.writer_transport import gemini_reply, offline_transport


class StructuredJudgeLesson(unittest.TestCase):
    def test_fields_and_scoring(self):
        values = dict(grounding=10, audience_fit=7, hook=7, readability=7, actionability=7)
        score = Scores.model_validate_json(json.dumps(values))
        self.assertEqual(score.overall(), 8)
        for invalid in (values | {"hook": 11}, values | {"hook": "7"},
                        {k: v for k, v in values.items() if k != "hook"}):
            with self.assertRaises(ValidationError):
                Scores.model_validate(invalid)
        other = Scores(**dict.fromkeys(values, 8))
        ordered = [other, score, score.model_copy()]
        self.assertIs(max(ordered, key=lambda s: (s.overall(), s.grounding)), score)

    def test_raw_and_parsed_envelopes(self):
        good = json.dumps({"reviews": [report("draft-a")]})
        for text, finish, parsed in ((good, "STOP", True), (good, "MAX_TOKENS", True),
                                    ('{"reviews":[]}', "STOP", False)):
            with offline_transport(lambda req, body: gemini_reply(text, finish)) as requests:
                with configured_model("gemini") as chat:
                    runnable = chat.with_structured_output(JudgeOutput, method="json_schema", include_raw=True)
                    result = runnable.invoke("Synthetic evaluation", config={"callbacks": []})
                self.assertEqual(len(requests), 1)
                self.assertEqual(result["raw"].response_metadata["finish_reason"], finish)
                self.assertEqual(isinstance(result["parsed"], JudgeOutput), parsed)
                self.assertEqual(result["parsing_error"] is None, parsed)
                proposed = requests[0][1]
            if finish == "STOP" and parsed:
                with offline_transport(lambda req, body: gemini_reply(text)) as native:
                    LLMService.generate_gemini("Synthetic evaluation", schema=JudgeOutput.model_json_schema())
                baseline = native[0][1]
                self.assertEqual(proposed["contents"], baseline["contents"])
                for field in ("responseJsonSchema", "responseMimeType", "maxOutputTokens"):
                    self.assertEqual(proposed["generationConfig"][field], baseline["generationConfig"][field])

    def test_valid_schema_wrong_relationship_and_usage(self):
        raw = json.dumps({"reviews": [report("different")]})
        self.assertEqual(JudgeOutput.model_validate_json(raw).reviews[0].candidate_id, "different")
        with offline_transport(lambda req, body: gemini_reply(raw, usage={"promptTokenCount": 9})) as requests:
            with self.assertLogs("postwave") as logs, self.assertRaises(InvalidStructuredOutput):
                ScoreService.review(PostRequest(learning_text="Synthetic review source.", audience="Peers"),
                                    [Candidate(id="draft-a", provider="gemini", model="example", post="Draft")],
                                    model="gemini-2.5-flash")
        self.assertEqual(len(requests), 1)
        record = json.loads(logs.records[0].getMessage())
        self.assertEqual(record["input_tokens"], 9)
        self.assertNotIn("total_tokens", record)


if __name__ == "__main__":
    unittest.main(verbosity=2)
