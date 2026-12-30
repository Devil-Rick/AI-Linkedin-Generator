import test from "node:test";
import assert from "node:assert/strict";
import { streamPost } from "../../frontend/src/lib/api.js";

const draft = "Café ✓";
const result = { post: draft, judge_model: "fixture", judge_status: "unavailable", warnings: [],
  recommended_candidate_id: null, selected_candidate_id: "draft-a",
  candidates: [{ id: "draft-a", post: draft, model: "fixture", provider: "gemini" }] };
const events = [
  ["workflow_started"], ["preparation_started"], ["preparation_completed"],
  ["writer_started", { candidate_id: "draft-a" }], ["writer_completed", { candidate_id: "draft-a" }],
  ["writer_started", { candidate_id: "draft-b" }], ["writer_failed", { candidate_id: "draft-b", category: "generation" }],
  ["evaluation_started"], ["evaluation_unavailable"], ["workflow_completed", { response: result }],
].map(([type, fields], index) => ({ request_id: "r", seq: index + 1, type, ...fields }));

async function read(t, items, { split = false, tail = "", id = "r" } = {}) {
  const text = items.map(item => "data: " + JSON.stringify(item) + "\r\n\r\n").join("") + tail;
  const bytes = new TextEncoder().encode(text);
  const body = new ReadableStream({ start(c) {
    if (split) for (const byte of bytes) c.enqueue(Uint8Array.of(byte));
    else c.enqueue(bytes);
    c.close();
  } });
  t.mock.method(globalThis, "fetch", async () => new Response(body, {
    headers: { "content-type": "text/event-stream", "x-request-id": id },
  }));
  return streamPost({}, new AbortController().signal, () => {});
}

test("accepts bundled frames and bytewise UTF-8 with split CRLF", async t => {
  for (const split of [false, true]) assert.deepEqual(await read(t, events, { split }), result);
});
test("rejects incomplete, malformed, foreign, out-of-order and post-terminal frames", async t => {
  for (const [items, options] of [
    [events.slice(0, -1)], [events, { tail: "data: {" }], [events, { id: "other" }],
    [[events[0], events[2]]], [[{ ...events[0], secret: "unexpected" }]],
    [[], { tail: "data: {bad}\n\n" }], [[...events, { ...events[0], seq: 11 }]],
    [[...events.slice(0, -1), { ...events.at(-1), response: {} }]],
  ]) await assert.rejects(read(t, items, options));
});
test("accepts bounded retrieval updates only inside preparation", async t => {
  const start = { type: "retrieval_started" };
  const end = { type: "retrieval_completed", outcome: "applied", passage_count: 1 };
  const frames = (...steps) => [...events.slice(0, 2), ...steps, ...events.slice(2)]
    .map((item, i) => ({ ...item, request_id: "r", seq: i + 1 }));
  assert.deepEqual(await read(t, frames(start, end)), result);
  for (const bad of [frames(end), frames(start), frames(start, { ...end, passage_count: 0 }),
    frames(start, { ...end, text: "private" })]) await assert.rejects(read(t, bad));
});

test("cancels an oversized unfinished frame before waiting for another chunk", async t => {
  let cancelled = false;
  const body = new ReadableStream({
    start(controller) { controller.enqueue(new Uint8Array(1024 * 1024 + 1)); },
    cancel() { cancelled = true; },
  });
  t.mock.method(globalThis, "fetch", async () => new Response(body, {
    headers: { "content-type": "text/event-stream", "x-request-id": "r" },
  }));
  await assert.rejects(streamPost({}, undefined, () => {}), /update could not be read/);
  assert.ok(cancelled);
});
