import unittest

from fastapi.testclient import TestClient
from backend.main import app
from tests.backend.writer_transport import groq_reply, offline_transport


class RefineApiTests(unittest.TestCase):
    def test_selected_writer_and_request_boundary(self):
        body = {"brief": {"learning_text": "We shipped a support endpoint.", "audience": "Engineers"},
                "editor": "My edited delivery note.", "candidate_id": "draft-b", "intention": "Improve clarity"}
        with TestClient(app) as client, offline_transport(lambda request, payload: groq_reply("We shipped 42 endpoints.")) as calls:
            reply = client.post("/refine", json=body)
            self.assertEqual(reply.status_code, 200)
            self.assertTrue(reply.headers["x-request-id"])
            self.assertEqual(reply.json()["status"], "preview_available")
            self.assertEqual(reply.json()["warnings"][0]["draft_evidence"][0]["text"], "42")
            for update in ({"editor": " "}, {"intention": "rewrite"}, {"provider": "other"},
                           {"candidate_id": "unknown"}, {"editor": "x" * 12001}):
                invalid = client.post("/refine", json={**body, **update})
                self.assertEqual(invalid.status_code, 422)
                self.assertNotIn(body["editor"], invalid.text)
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][0].url.host, "api.groq.com")
