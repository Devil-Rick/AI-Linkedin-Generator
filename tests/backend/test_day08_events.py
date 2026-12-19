"""Offline transport checks for the public generation event stream."""
import asyncio
import json
from threading import Barrier, Event
import unittest
from unittest.mock import patch

from pydantic import ValidationError

from backend.workflows.generation.events import progress_adapter
from backend.core.logging import request_id
from backend.workflows.generation.graph import stream_generation
from tests.backend.test_api import report
from tests.backend.test_day06_writers import brief
from tests.backend.writer_transport import gemini_reply, groq_reply, offline_transport


class ProgressTests(unittest.IsolatedAsyncioTestCase):
    def test_progress_rejects_inapplicable_fields(self):
        for fields in [
            {"type": "preparation_started", "candidate_id": "draft-a"},
            {"type": "writer_completed", "candidate_id": "draft-a", "post": "private"},
            {"type": "writer_started", "candidate_id": "unknown"},
            {"type": "writer_failed", "candidate_id": "draft-b", "category": "private"},
            {"type": "workflow_completed"},
        ]:
            with self.subTest(fields=fields), self.assertRaises(ValidationError):
                progress_adapter.validate_python({"request_id": "r", "seq": 1, **fields})

    async def collect(self, label, observe=lambda _: None):
        token = request_id.set(label)
        try:
            events = []
            async for item in stream_generation(brief(label)):
                observe(item)
                events.append(item)
        finally:
            request_id.reset(token)
        types = [item.type for item in events]
        self.assertEqual(types[:3], ["workflow_started", "preparation_started", "preparation_completed"])
        self.assertEqual([item.seq for item in events], list(range(1, len(events) + 1)))
        self.assertEqual({item.request_id for item in events}, {label})
        self.assertEqual(sum(t in ("workflow_completed", "workflow_failed") for t in types), 1)
        self.assertIn(types[-1], ("workflow_completed", "workflow_failed"))
        for item in events[:-1]:
            self.assertLessEqual(item.model_dump().keys(), {"type", "seq", "request_id", "candidate_id", "category"})
        return events

    async def test_live_opposite_orders_in_overlapping_requests(self):
        barrier = Barrier(4)
        first = {"alpha": "draft-a", "beta": "draft-b"}
        gates = {label: Event() for label in first}

        def reply(request, body):
            label = request_id.get()
            if body.get("generationConfig", {}).get("responseMimeType"):
                return gemini_reply(json.dumps({"reviews": [report("draft-a"), report("draft-b")]}))
            gemini = request.url.host != "api.groq.com"
            cid = "draft-a" if gemini else "draft-b"
            barrier.wait(8)
            if cid != first[label]:
                self.assertTrue(gates[label].wait(8))
            return (gemini_reply if gemini else groq_reply)("private draft " + label)

        async def run(label):
            def observe(item):
                if item.type == "writer_completed" and item.candidate_id == first[label]:
                    gates[label].set()
            events = await self.collect(label, observe)
            self.assertEqual(next(e.candidate_id for e in events if e.type == "writer_completed"), first[label])
            self.assertEqual([e.type for e in events[-3:]], ["evaluation_started", "evaluation_completed", "workflow_completed"])
            self.assertEqual([c.id for c in events[-1].response.candidates], ["draft-a", "draft-b"])
            self.assertEqual({c.post for c in events[-1].response.candidates}, {"private draft " + label})

        with offline_transport(reply) as calls:
            await asyncio.gather(*(run(label) for label in first))
            self.assertEqual(len(calls), 6)

    async def test_failures_and_call_counts(self):
        for both_fail in (False, True):
            def reply(request, body):
                if both_fail or request.url.host == "api.groq.com" or body.get("generationConfig", {}).get("responseMimeType"):
                    raise TimeoutError("private provider exception")
                return gemini_reply("private candidate")

            with offline_transport(reply) as calls:
                events = await self.collect("fixture")
            types = [item.type for item in events]
            self.assertEqual(types.count("writer_failed"), 2 if both_fail else 1)
            self.assertEqual(len(calls), 2 if both_fail else 3)
            if both_fail:
                self.assertNotIn("evaluation_started", types)
                self.assertEqual(events[-1].category, "generation")
            else:
                self.assertEqual(types[-3:], ["evaluation_started", "evaluation_unavailable", "workflow_completed"])
                self.assertEqual(events[-1].response.selected_candidate_id, "draft-a")

    async def test_internal_error_is_terminal_failure(self):
        with offline_transport(), patch("backend.services.score_service.ScoreService.review",
                                        side_effect=RuntimeError("private bug")):
            events = await self.collect("bug")
        self.assertEqual(events[-1].category, "internal")
