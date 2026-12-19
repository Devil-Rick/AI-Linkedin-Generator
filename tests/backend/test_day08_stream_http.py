"""Real loopback HTTP. Set POSTWAVE_TEST_PROXY to exercise Vite in the same namespace."""
import asyncio
from contextlib import aclosing
import json
import os
import socket
from threading import Event
import unittest
from unittest.mock import patch

import httpx
import uvicorn

from backend.main import app
from backend.routes import posts
from backend.services.llm_service import LLMService
from backend.services.score_service import ScoreService


class StreamHTTPTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        proxy = os.environ.get("POSTWAVE_TEST_PROXY")
        sock = socket.socket()
        sock.bind(("127.0.0.1", 8000 if proxy else 0))
        port = sock.getsockname()[1]
        self.server = uvicorn.Server(uvicorn.Config(app, log_level="error", lifespan="off"))
        task = asyncio.create_task(self.server.serve(sockets=[sock]))

        async def shutdown():
            self.server.should_exit = True
            await asyncio.wait_for(task, 5)
            sock.close()

        self.addAsyncCleanup(shutdown)
        async with asyncio.timeout(5):
            while not self.server.started:
                await asyncio.sleep(0.01)
        self.client = httpx.AsyncClient(base_url=proxy or f"http://127.0.0.1:{port}", timeout=8)
        self.addAsyncCleanup(self.client.aclose)
        self.brief = {"learning_text": "We revised our editorial checklist.", "audience": "Editors"}

    async def test_frames_recovery_and_parallel_delivery(self):
        slow = Event()
        entered = Event()
        draft = 'Caf\u00e9 "\u2713"\nSecond line.'

        def gemini(*args, **kwargs):
            assert entered.wait(5)
            return draft

        def groq(*args, **kwargs):
            entered.set()
            assert slow.wait(6)
            raise TimeoutError("private writer detail")

        with patch.object(LLMService, "generate_gemini", side_effect=gemini) as a, \
             patch.object(LLMService, "generate_groq", side_effect=groq) as b, \
             patch.object(ScoreService, "review", side_effect=TimeoutError("private judge detail")) as judge:
            try:
                async with self.client.stream("POST", "/generate-post/stream", json=self.brief) as response:
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.headers["content-type"], "text/event-stream; charset=utf-8")
                    self.assertEqual(response.headers["cache-control"], "no-store")
                    self.assertEqual(response.headers["x-accel-buffering"], "no")
                    pending = b""
                    events = []
                    async for chunk in response.aiter_bytes():
                        pending += chunk
                        while b"\n\n" in pending:
                            frame, pending = pending.split(b"\n\n", 1)
                            self.assertTrue(frame.startswith(b"data: "))
                            self.assertNotIn(b"\n", frame)
                            self.assertNotIn(b"private", frame)
                            item = json.loads(frame[6:])
                            events.append(item)
                            self.assertEqual(item["request_id"], response.headers["x-request-id"])
                            self.assertEqual(item["seq"], len(events))
                            if item["type"] == "writer_completed":
                                self.assertEqual(item["candidate_id"], "draft-a")
                                print("Captured:", frame.decode())
                                slow.set()
                            if item["type"] == "workflow_completed":
                                self.assertIn("Caf\u00e9".encode(), frame)
                                self.assertEqual(item["response"]["post"], draft)
                    self.assertFalse(pending)
            finally:
                slow.set()
        self.assertEqual([e["type"] for e in events][-4:], [
            "writer_failed", "evaluation_started", "evaluation_unavailable", "workflow_completed"])
        self.assertEqual(sum(e["type"] in ("workflow_failed", "workflow_completed") for e in events), 1)
        self.assertEqual([a.call_count, b.call_count, judge.call_count], [1, 1, 1])

    async def test_validation_and_terminal_errors(self):
        async def post(path):
            return await self.client.post(path, json=self.brief)

        with patch.object(LLMService, "generate_gemini", side_effect=TimeoutError("private")) as a, \
             patch.object(LLMService, "generate_groq", side_effect=TimeoutError("private")) as b, \
             patch.object(ScoreService, "review") as judge:
            invalid = await self.client.post("/generate-post/stream", json={})
            self.assertEqual(invalid.status_code, 422)
            self.assertIn("application/json", invalid.headers["content-type"])
            responses = await asyncio.gather(post("/generate-post/stream"), post("/generate-post/stream"))
            self.assertNotEqual(*(r.headers["x-request-id"] for r in responses))
            for r in responses:
                self.assertEqual(r.status_code, 200)
                events = [json.loads(line[6:]) for line in r.text.splitlines() if line]
                self.assertEqual({e["request_id"] for e in events}, {r.headers["x-request-id"]})
                self.assertEqual(events[-1]["category"], "generation")
                self.assertEqual([e["type"] for e in events if e["type"].startswith("workflow_")],
                                 ["workflow_started", "workflow_failed"])
                print("Captured:", r.text.splitlines()[-2])
            self.assertEqual((await post("/generate-post")).status_code, 502)
            self.assertEqual([a.call_count, b.call_count, judge.call_count], [3, 3, 0])

    async def test_disconnect_closes_iterator(self):
        release, entered = Event(), Event()
        closed = asyncio.Event()
        original = posts.stream_generation

        async def observed(data):
            try:
                async with aclosing(original(data)) as stream:
                    async for item in stream:
                        yield item
            finally:
                closed.set()

        def blocked(*args, **kwargs):
            entered.set()
            assert release.wait(8)
            return "fixture"

        with patch.object(posts, "stream_generation", observed), \
             patch.object(LLMService, "generate_gemini", side_effect=blocked), \
             patch.object(LLMService, "generate_groq", side_effect=blocked), \
             patch.object(ScoreService, "review") as judge:
            try:
                async with self.client.stream("POST", "/generate-post/stream", json=self.brief) as response:
                    async for line in response.aiter_lines():
                        if '"writer_started"' in line:
                            break
                    self.assertTrue(await asyncio.to_thread(entered.wait, 3))
                await asyncio.wait_for(closed.wait(), 3)
            finally:
                release.set()
            judge.assert_not_called()
