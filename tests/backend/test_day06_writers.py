"""Exercise graph scheduling at the real writers' offline HTTP boundary."""
import asyncio
from collections import Counter
from contextlib import contextmanager
from threading import Barrier, Event
import unittest
from unittest.mock import patch

import httpx

from backend.core.logging import request_id
from backend.schemas.post_request import PostRequest
from backend.services.langchain_foundation import configured_model
from backend.services.langchain_foundation import local_execution
from backend.workflows.generation.graph import generation_graph
from tests.backend.writer_transport import gemini_reply, groq_reply, offline_transport


async def run_writers(request):
    with local_execution():
        state = await generation_graph.ainvoke({"request": request}, config={"callbacks": []}, interrupt_after=["joined"])
    return state["outcomes"]


def brief(label):
    return PostRequest(learning_text=f"I revised the {label} release checklist.", audience="Engineers")


class GraphWriterTests(unittest.IsolatedAsyncioTestCase):
    async def test_overlapping_requests_and_reversed_writer_completion(self):
        barrier = Barrier(4)
        groq_done = {label: Event() for label in ("first", "second")}
        seen = []

        @contextmanager
        def track(provider, **kwargs):
            with configured_model(provider, **kwargs) as model:
                yield model
            if provider == "groq":
                groq_done[request_id.get()].set()

        def reply(request, body):
            label = request_id.get()
            self.assertIn(brief(label).learning_text, str(body))
            seen.append((label, request.url.host))
            barrier.wait(timeout=8)
            if request.url.host == "api.groq.com":
                return groq_reply(label)
            self.assertTrue(groq_done[label].wait(8))
            return gemini_reply(label)

        async def invoke(label):
            token = request_id.set(label)
            try:
                return await run_writers(brief(label))
            finally:
                request_id.reset(token)

        with offline_transport(reply), patch("backend.services.llm_service.configured_model", track):
            results = await asyncio.gather(invoke("first"), invoke("second"))
        self.assertEqual(len(set(seen)), 4)
        for label, outcomes in zip(("first", "second"), results):
            self.assertEqual(list(outcomes), ["draft-a", "draft-b"])
            self.assertEqual([item.post for item in outcomes.values()], [label, label])

    async def test_expected_failures_are_independent(self):
        for failed in ({"gemini"}, {"groq"}, {"gemini", "groq"}):
            def reply(request, body):
                provider = "groq" if request.url.host == "api.groq.com" else "gemini"
                if provider in failed:
                    raise httpx.ReadTimeout("synthetic", request=request)
                return groq_reply() if provider == "groq" else gemini_reply()

            with self.subTest(failed=failed), offline_transport(reply) as calls:
                outcomes = await run_writers(brief("pilot"))
                self.assertEqual(sorted(Counter(r.url.host for r, _ in calls).values()), [1, 1])
                for cid, provider in (("draft-a", "gemini"), ("draft-b", "groq")):
                    if provider in failed:
                        self.assertEqual(outcomes[cid], "generation")
                    else:
                        self.assertEqual(outcomes[cid].provider, provider)

    async def test_bug_propagates(self):
        with patch("backend.workflows.generation.nodes.generate_candidate",
                   side_effect=RuntimeError("fixture defect")):
            with self.assertRaisesRegex(RuntimeError, "fixture defect"):
                await run_writers(brief("pilot"))

    async def test_cancelled_waiter_allows_inflight_clients_to_close(self):
        entered = {provider: Event() for provider in ("gemini", "groq")}
        closed = {provider: Event() for provider in entered}
        release = Event()

        @contextmanager
        def track(provider, **kwargs):
            with configured_model(provider, **kwargs) as model:
                yield model
            if provider == "gemini":
                self.assertTrue(model.client._api_client._httpx_client.is_closed)
                self.assertTrue(model.client._api_client._async_httpx_client.is_closed)
            else:
                self.assertTrue(model.client._client.is_closed())
                self.assertTrue(model.async_client._client.is_closed())
            closed[provider].set()

        def reply(request, body):
            provider = "groq" if request.url.host == "api.groq.com" else "gemini"
            entered[provider].set()
            self.assertTrue(release.wait(8))
            return groq_reply() if provider == "groq" else gemini_reply()

        with offline_transport(reply) as calls, patch("backend.services.llm_service.configured_model", track):
            task = asyncio.create_task(run_writers(brief("cancelled")))
            try:
                for flag in entered.values():
                    self.assertTrue(await asyncio.to_thread(flag.wait, 5))
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await asyncio.wait_for(task, 2)
            finally:
                release.set()
                for flag in closed.values():
                    self.assertTrue(await asyncio.to_thread(flag.wait, 5))
            self.assertEqual(len(calls), 2)
