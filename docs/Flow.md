# User and data flows

## Generate
Enter source → choose style and audience → client validation → disable form → POST /api/generate-post → proxy → Pydantic validation → build prompt → provider → validate nonempty text → return post → populate editor and preview → announce success.

A failed request preserves the prior draft. Reset aborts the browser request and clears its identity so a late response cannot restore old content.

## Refine and share
Edit plain text → preview and counts update → Copy text → clipboard success or actionable failure. The app never sends to LinkedIn.

## Images
Select files → validate type, size and count → create browser object URLs → show thumbnails and preview. Remove/reset/unmount → revoke URLs. Images never enter the generation JSON.

## Configuration
Server reads .env → GEMINI_API_KEY (or legacy Gemini_API_Key) → optional GEMINI_MODEL. Missing key is detected on generation so health and API documentation still work.
