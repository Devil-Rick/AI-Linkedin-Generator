import test from "node:test";
import assert from "node:assert/strict";
import { extractPost, validateInput, generatePost } from "../src/lib/api.js";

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
