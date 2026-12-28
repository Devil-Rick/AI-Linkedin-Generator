import test from "node:test";
import assert from "node:assert/strict";
import { refinePost, streamPost } from "../../frontend/src/lib/api.js";
import { capture, readDraft } from "../../frontend/src/lib/drafts.js";

const brief = { style: "Practical", learning_text: "A release note.", audience: "Engineers" };
const applied_style = { schema_version: 1, profile_id: "00000000-0000-4000-8000-000000000001",
  version: 5, style_explicit: false, preferences: { tone: "direct" } };
const comparison = { applied_style, candidates: [{ id: "draft-a", model: "fixture",
  provider: "gemini", post: "Original" }], post: "Original", judge_model: "fixture",
  judge_status: "unavailable", warnings: [], recommended_candidate_id: null, selected_candidate_id: "draft-a" };

test("Studio save and Library reopen keep comparison metadata separate from the brief", async t => {
  const saved = capture(brief, "Edited", { ...comparison, brief, sourceKey: "local" }, "draft-a", null);
  assert.deepEqual(saved.comparison, comparison);
  assert.deepEqual(saved.generation_brief, brief);
  t.mock.method(globalThis, "fetch", async () => Response.json({ id: "fixture", version: 2, ...saved }));
  const reopened = await readDraft("fixture");
  assert.deepEqual(reopened.comparison.applied_style, applied_style);
  assert.equal(reopened.editor_text, "Edited");
});

test("storage failure surfaces once without a second request", async t => {
  const sent = [];
  t.mock.method(globalThis, "fetch", async (_, options) => {
    sent.push(JSON.parse(options.body));
    return Response.json({}, {status: 503, headers: {"X-Brand-DNA": "unavailable"}});
  });
  for (const style_explicit of [false, true]) {
    await assert.rejects(streamPost({...brief, personalize: true, style_explicit}), /Brand DNA is unavailable/);
  }
  await assert.rejects(refinePost({ brief, applied_style }), /Brand DNA is unavailable/);
  assert.equal(sent.length, 3);
  assert.deepEqual(sent.map(x => x.style_explicit), [false, true, undefined]);
  assert.deepEqual(sent[2].applied_style, applied_style);
});
