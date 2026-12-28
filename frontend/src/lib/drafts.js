import { parseComparison } from "./api.js";

async function request(path, method, body, signal) {
  const response = await fetch("/api/drafts" + path, {
    method, signal, cache: "no-store",
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  if (response.status === 204 && method === "DELETE") return;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const message = response.status === 409 ? "Another session changed this draft. Your local text is still here."
      : response.status === 404 ? "This draft is no longer available."
      : typeof data?.detail === "string" ? data.detail : "Draft storage is unavailable. Try again.";
    throw Object.assign(new Error(message), { status: response.status });
  }
  if (path.includes("/revisions/") && method === "GET") {
    if (!data?.form || typeof data.editor_text !== "string") throw new Error("Revision unavailable.");
  } else if (path.includes("?")) {
    if (!Array.isArray(data?.items) || typeof data.has_more !== "boolean") throw new Error("Invalid Library response.");
  } else {
    if (!data?.id || !Number.isInteger(data.version) || typeof data.editor_text !== "string" || !data.form)
      throw new Error("The save response could not be confirmed.");
    if (data.comparison) parseComparison(data.comparison);
  }
  return data;
}

export const listDrafts = (q, offset, limit, signal) => request("?" + new URLSearchParams({ q, offset, limit }), "GET", null, signal);
export const readDraft = (id, signal) => request("/" + encodeURIComponent(id), "GET", null, signal);
export const createDraft = (body, signal) => request("", "POST", body, signal);
export const updateDraft = (id, body, signal) => request("/" + encodeURIComponent(id), "PATCH", body, signal);
export const deleteDraft = (id, version) => request("/" + encodeURIComponent(id) + "?expected_version=" + version, "DELETE");

export const briefKey = form => JSON.stringify([form.learning_text, form.style, form.audience]);
export function capture(form, editor, comparison, selected, review) {
  const original = comparison && Object.fromEntries(Object.entries(comparison).filter(([key]) => !["brief","sourceKey"].includes(key)));
  return { form, editor_text: editor, selected_slot: selected, generation_brief: comparison?.brief ?? null,
    comparison: original, review: review ? { reviewed_text: review.post, reviewed_brief: review.brief,
      judge_model: review.judge_model, status: review.judge_status, feedback: review.candidates[0].review } : null };
}

export function restoreReview(snapshot) {
  if (!snapshot) return null;
  const { reviewed_brief: brief, reviewed_text: post, feedback: review, status: judge_status, judge_model } = snapshot;
  const scores = review?.scores;
  const overall_score = scores ? Math.round(100 * (2*scores.grounding + scores.audience_fit + scores.hook + scores.readability + scores.actionability)/6)/100 : null;
  return { brief, post, sourceKey: briefKey(brief), judge_status, judge_model, warnings: [],
    candidates: [{ post, review, overall_score }] };
}

export function revisionRequest(id, suffix, signal, version) {
  const body = version ? { expected_version: version } : undefined;
  return request("/" + id + "/revisions" + suffix, body ? "POST" : "GET", body, signal);
}
