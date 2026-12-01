import test from "node:test";
import assert from "node:assert/strict";
import { extractPost, validateInput, generatePost } from "../../frontend/src/lib/api.js";

test("accepts the explicit post contract", () => assert.equal(extractPost({post:" draft "}), "draft"));
test("rejects malformed and empty output", () => {
  for (const value of [null, {}, [], {post: ""}, {post: 123}]) assert.throws(() => extractPost(value));
});
test("validates trimmed boundaries", () => {
  assert.ok(validateInput("          ", "Founders"));
  assert.ok(validateInput("a".repeat(5001), "Founders"));
  assert.ok(validateInput("a".repeat(10), " "));
  assert.equal(validateInput("a".repeat(5000), "Founders"), "");
});
test("handles transport, HTTP and malformed response failures", async () => {
  const original = globalThis.fetch;
  try {
    globalThis.fetch = async () => ({ok:false, json:async () => ({detail:"Try later"})});
    await assert.rejects(generatePost({}), /Try later/);
    globalThis.fetch = async () => ({ok:true, json:async () => ({})});
    await assert.rejects(generatePost({}), /invalid draft/);
    globalThis.fetch = async () => { throw new Error("Offline"); };
    await assert.rejects(generatePost({}), /Offline/);
  } finally { globalThis.fetch = original; }
});

import { parseComparison } from "../../frontend/src/lib/api.js";
function fixture() {
  const candidate = {
    id: "draft-a", provider: "gemini", model: "test-model", post: "A draft.",
    overall_score: 8, review: {
      candidate_id: "draft-a", scores: { grounding: 8, audience_fit: 8, hook: 8, readability: 8, actionability: 8 },
      rationale: "Clear.", improvements: ["Add a next step."], concerns: [],
    },
  };
  return { post: candidate.post, selected_candidate_id: candidate.id, recommended_candidate_id: candidate.id,
    candidates: [candidate], judge_status: "reviewed", judge_model: "test-judge", warnings: [] };
}
test("preserves valid comparison and review metadata", () => {
  const value = fixture();
  assert.deepEqual(parseComparison(value), value);
});
test("rejects invalid IDs, scores and malformed reviews", () => {
  for (const change of [
    data => { data.selected_candidate_id = "missing"; },
    data => { data.recommended_candidate_id = "missing"; },
    data => { data.candidates[0].review.scores.hook = 11; },
    data => { data.candidates[0].review.improvements = null; },
    data => { data.candidates[0].review.candidate_id = "other"; },
    data => { data.candidates.push(data.candidates[0]); },
    data => { data.post = "Different text"; },
  ]) {
    const data = fixture(); change(data);
    assert.throws(() => parseComparison(data));
  }
});
test("unavailable judge requires unranked results", () => {
  const data = fixture();
  data.judge_status = "unavailable";
  assert.throws(() => parseComparison(data));
  data.recommended_candidate_id = null;
  data.candidates[0].review = null;
  data.candidates[0].overall_score = null;
  assert.equal(parseComparison(data).judge_status, "unavailable");
});
