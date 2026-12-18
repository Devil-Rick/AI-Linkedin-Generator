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

async function request(path, input, signal, parse = parseComparison) {
  const response = await fetch(path, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input), signal,
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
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
