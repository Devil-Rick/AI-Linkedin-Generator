const types = { txt: "text/plain", md: "text/markdown", pdf: "application/pdf" };

export function validateFile(file) {
  if (!/\.(txt|md|pdf)$/i.test(file.name)) return "Choose a TXT, Markdown or text-based PDF file.";
  if (!file.size) return "This file is empty. Choose a document with text.";
  if (file.size > 5 * 1024 ** 2) return "Choose a file up to 5 MiB.";
  if ([...file.name].length > 160) return "Shorten the filename to 160 characters.";
  return "";
}

async function request(path, options) {
  let response;
  try {
    response = await fetch("/api/knowledge/" + path, options);
  } catch {
    throw new Error("Connection lost. Refresh the collection to check its current state.");
  }
  if (response.status === 204) return {};
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) {
    throw new Error(typeof data?.detail === "string" ? data.detail : "Knowledge Base unavailable. Try again.");
  }
  return { data, created: response.status === 201 };
}

export async function collection(signal) {
  const docs = [];
  for (let offset = 0; offset < 10000; offset += 50) {
    const { data } = await request("documents?limit=50&offset=" + offset, { signal });
    docs.push(...data);
    if (data.length < 50) break;
  }
  return docs;
}

export function addDocument(file, title, note) {
  const headers = { "X-Knowledge-Authorized": "1" };
  if (file) {
    headers["Content-Type"] = types[file.name.split(".").pop().toLowerCase()];
    headers["X-Source-Filename"] = encodeURIComponent(file.name);
    headers["X-Document-Title"] = encodeURIComponent(title);
  } else {
    headers["Content-Type"] = "text/plain";
    headers["X-Note-Title"] = encodeURIComponent(title);
  }
  return request("documents", { method: "POST", headers, body: file || note });
}

export const removeDocument = id => request("documents/" + id, { method: "DELETE" });

export const originalPassages = (knowledge, signal) => request("references", {
  method: "POST", signal, headers: { "Content-Type": "application/json" }, body: JSON.stringify(knowledge),
});

export const findPassages = (query, id, signal) => request("search", {
  method: "POST", signal, headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ query, document_ids: id ? [id] : null, min_similarity: 0.30 })
});
