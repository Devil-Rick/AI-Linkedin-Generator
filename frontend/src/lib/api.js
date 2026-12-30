export function extractPost(data) {
  if (typeof data?.post !== "string" || !data.post.trim()) {
    throw new Error("The server returned an empty or invalid draft. Please try again.");
  }
  return data.post.trim();
}

export function parseComparison(data) {
  extractPost(data);
  const candidates = data.candidates;
  if (!Array.isArray(candidates) || !candidates.length ||
      !["reviewed", "unavailable"].includes(data.judge_status) ||
      !Array.isArray(data.warnings) || !data.warnings.every(x => typeof x === "string") ||
      typeof data.judge_model !== "string") {
    throw new Error("The server returned an invalid comparison. Please try again.");
  }
  const ids = new Set();
  for (const candidate of candidates) {
    extractPost(candidate);
    if (typeof candidate.id !== "string" || ids.has(candidate.id) ||
        typeof candidate.model !== "string" || typeof candidate.provider !== "string") {
      throw new Error("The server returned invalid candidates.");
    }
    ids.add(candidate.id);
    if (data.judge_status === "reviewed") {
      const review = candidate.review;
      const values = ["grounding", "audience_fit", "hook", "readability", "actionability"];
      if (review?.candidate_id !== candidate.id ||
          typeof review.rationale !== "string" ||
          !Array.isArray(review.improvements) || !review.improvements.length ||
          !review.improvements.every(x => typeof x === "string") ||
          !Array.isArray(review.concerns) || !review.concerns.every(x => typeof x === "string") ||
          !values.every(key => Number.isInteger(review.scores?.[key]) && review.scores[key] >= 1 && review.scores[key] <= 10) ||
          !Number.isFinite(candidate.overall_score) || candidate.overall_score < 1 || candidate.overall_score > 10) {
        throw new Error("The server returned an invalid judge review.");
      }
    } else if (candidate.review != null || candidate.overall_score != null) {
      throw new Error("An unavailable review cannot contain scores.");
    }
  }
  const selected = candidates.find(candidate => candidate.id === data.selected_candidate_id);
  if (!selected || selected.post !== data.post ||
      (data.judge_status === "reviewed" ? !ids.has(data.recommended_candidate_id) : data.recommended_candidate_id !== null)) {
    throw new Error("The server returned an invalid recommendation.");
  }
  return data;
}

function checkBrandAvailability(response) {
  if (response.headers?.get?.("x-brand-dna") === "unavailable") {
    throw Object.assign(new Error("Brand DNA is unavailable. Turn it off to continue."), { brandUnavailable: true });
  }
}

async function request(path, input, signal, parse = parseComparison) {
  const response = await fetch(path, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input), signal,
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    checkBrandAvailability(response);
    const detail = data?.detail;
    throw new Error(typeof detail === "string" ? detail :
      Array.isArray(detail) ? detail.map(item => item.msg).join(" ") :
      "Generation is unavailable. Check that the backend is running and try again.");
  }
  return parse(data);
}

export const generatePost = (input, signal) => request("/api/generate-post", input, signal);
export const reviewPost = (input, signal) => request("/api/review-post", input, signal);

export function validateInput(idea, audience) {
  if (idea.trim().length < 10) return "Add at least 10 characters to describe your idea.";
  if (idea.trim().length > 5000) return "Keep your idea under 5,000 characters.";
  if (audience.trim().length < 2 || audience.trim().length > 120) return "Enter an audience between 2 and 120 characters.";
  return "";
}

export function refinePost(input, signal) {
  return request("/api/refine", input, signal, data => {
    if (data?.candidate_id !== input.candidate_id ||
        !["preview_available", "no_change", "invalid_output", "provider_failure", "invalid_request"].includes(data.status) ||
        !Array.isArray(data.warnings) ||
        (data.status === "preview_available" && (typeof data.preview !== "string" || !data.preview.trim() || Array.from(data.preview).length > 12000))) {
      throw new Error("The revision could not be read. Your draft is saved in the editor.");
    }
    return data;
  });
}

export const initialProgress = () => ({
  workflow: "pending", preparation: "pending", evaluation: "pending",
  writers: { "draft-a": "pending", "draft-b": "pending" },
});

function requireEvent(valid) {
  if (!valid) throw new Error("The generation update could not be read. Your current draft is safe.");
}

function advance(state, event) {
  const { type, candidate_id: id, category } = event;
  const writer = ["writer_started", "writer_failed", "writer_completed"].includes(type);
  const fields = ["type", "request_id", "seq"];
  if (writer) fields.push("candidate_id");
  if (type === "retrieval_completed") fields.push("outcome", "passage_count");
  if (["workflow_failed", "writer_failed"].includes(type)) fields.push("category");
  if (type === "workflow_completed") fields.push("response");
  requireEvent(Object.keys(event).length === fields.length && fields.every(key => Object.hasOwn(event, key)));
  if (state.workflow === "pending") {
    requireEvent(type === "workflow_started");
    return { ...state, workflow: "running" };
  }
  requireEvent(state.workflow === "running");
  if (type === "workflow_failed") {
    requireEvent(["configuration", "generation", "internal"].includes(category));
    return { ...state, workflow: "failed" };
  }
  if (type === "retrieval_started" || type === "retrieval_completed") {
    const starting = type === "retrieval_started";
    requireEvent(state.preparation === "running" &&
      state.retrieval === (starting ? undefined : "running"));
    if (!starting) {
      const { outcome, passage_count: count } = event;
      requireEvent(["empty", "no_relevant_context", "applied", "unavailable"].includes(outcome) &&
        Number.isInteger(count) && count >= 0 && count <= 3 && (count > 0) === (outcome === "applied"));
    }
    return { ...state, retrieval: starting ? "running" : "completed" };
  }
  if (type === "preparation_started" || type === "preparation_completed") {
    requireEvent(state.retrieval !== "running");
    const starting = type === "preparation_started";
    requireEvent(state.preparation === (starting ? "pending" : "running"));
    return { ...state, preparation: starting ? "running" : "completed" };
  }
  requireEvent(state.preparation === "completed");
  if (writer) {
    requireEvent(id === "draft-a" || id === "draft-b");
    const status = type.slice("writer_".length);
    requireEvent(state.writers[id] === (status === "started" ? "pending" : "running"));
    if (status === "failed") requireEvent(["configuration", "generation"].includes(category));
    return { ...state, writers: { ...state.writers, [id]: status === "started" ? "running" : status } };
  }
  const successful = Object.keys(state.writers).filter(key => state.writers[key] === "completed");
  requireEvent(successful.length && Object.values(state.writers).every(s => ["completed", "failed"].includes(s)));
  if (type === "evaluation_started") {
    requireEvent(state.evaluation === "pending");
    return { ...state, evaluation: "running" };
  }
  if (["evaluation_completed", "evaluation_unavailable"].includes(type)) {
    requireEvent(state.evaluation === "running");
    return { ...state, evaluation: type.slice("evaluation_".length) };
  }
  requireEvent(type === "workflow_completed" && ["completed", "unavailable"].includes(state.evaluation));
  const comparison = parseComparison(event.response);
  requireEvent(comparison.candidates.length === successful.length &&
    comparison.candidates.every(c => successful.includes(c.id)) &&
    (comparison.judge_status === "reviewed") === (state.evaluation === "completed"));
  return { ...state, workflow: "completed" };
}

// Allows both bounded drafts, the repeated selected draft, reviews and JSON escaping.
const MAX_FRAME_CHARS = 1024 * 1024;

export async function streamPost(input, signal, onProgress) {
  const response = await fetch("/api/generate-post/stream", {
    method: "POST", signal, headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify(input),
  });
  if (!response.ok) {
    await response.body?.cancel();
    checkBrandAvailability(response);
    throw new Error(response.status === 422 ? "Check your writing brief and try again." : "Generation is unavailable.");
  }
  const requestId = response.headers.get("x-request-id");
  if (!requestId || response.headers.get("content-type")?.split(";")[0].trim() !== "text/event-stream" || !response.body) {
    await response.body?.cancel();
    throw new Error("The server did not return a generation stream.");
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8", { fatal: true });
  let pending = "", sequence = 0, result;
  let state = initialProgress();
  try {
    while (true) {
      const { value, done } = await reader.read();
      signal?.throwIfAborted();
      pending = (pending + decoder.decode(value, { stream: !done })).replace(/\r\n/g, "\n");
      let boundary;
      while ((boundary = pending.indexOf("\n\n")) >= 0) {
        requireEvent(boundary <= MAX_FRAME_CHARS);
        const frame = pending.slice(0, boundary);
        pending = pending.slice(boundary + 2);
        requireEvent(frame.startsWith("data:") && !frame.includes("\n"));
        let event;
        try { event = JSON.parse(frame.slice(5)); } catch { requireEvent(false); }
        requireEvent(event?.request_id === requestId && event.seq === ++sequence);
        state = advance(state, event);
        onProgress(state);
        if (state.workflow === "completed") result = event.response;
        if (state.workflow === "failed") throw new Error("Generation could not finish. Your current draft is safe.");
      }
      requireEvent(pending.length <= MAX_FRAME_CHARS);
      if (done) break;
    }
    if (pending || !result) throw new Error("Generation ended before a complete result arrived.");
    return result;
  } finally {
    try { await reader.cancel(); } finally { reader.releaseLock(); }
  }
}
