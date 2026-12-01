export function extractPost(data) {
  if (typeof data?.post !== "string" || !data.post.trim()) {
    throw new Error("The server returned an empty or invalid draft. Please try again.");
  }
  return data.post.trim();
}

export async function generatePost(input, signal) {
  const response = await fetch("/api/generate-post", {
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
  return extractPost(data);
}

export function validateInput(idea, audience) {
  if (idea.trim().length < 10) return "Add at least 10 characters to describe your idea.";
  if (idea.trim().length > 5000) return "Keep your idea under 5,000 characters.";
  if (audience.trim().length < 2 || audience.trim().length > 120) return "Enter an audience between 2 and 120 characters.";
  return "";
}
