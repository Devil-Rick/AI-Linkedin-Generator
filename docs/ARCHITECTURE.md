# Architecture and API

## Runtime
Browser → Vite /api proxy → FastAPI → Gemini → JSON response → editable draft and preview.

Frontend: React 19 and Vite. Server: FastAPI/Pydantic. Provider adapter: google-genai, lazily imported after configuration validation. No database, authentication or server-side image storage.

## API
GET / returns process health.

POST /generate-post accepts:
```json
{"learning_text":"A useful lesson from building a small team.","style":"Practical","audience":"Founders"}
```
Returns 200:
```json
{"post":"Generated plain-text draft"}
```
Validation: 422. Missing provider configuration: 503. Provider failure or empty provider output: 502. Error detail is a safe human-readable string; Pydantic validation errors use the normal detail array. Unknown input properties are rejected.

The browser calls /api/generate-post; the proxy strips /api. Backend invocation is python -m uvicorn Backend.main:app from the repository root.

## Request lifecycle
The frontend owns one AbortController, with a 60-second timeout and request identity check. Reset/unmount aborts the fetch. The SDK timeout is 45 seconds. Browser cancellation does not guarantee cancellation of server-side provider work or charges.

## Security and privacy
Keys stay in .env on the server. No prompt or generated content is intentionally logged. Error logging is generic. React renders text without HTML injection. Image object URLs are released on removal, reset and unmount. No draft persistence is implemented.

## Legacy modules
nlp_service.py and score_service.py are retained experimental utilities, outside the active generation route. Optional NLP dependencies are listed separately in Backend/requirements-nlp.txt and require the en_core_web_sm spaCy model. Scoring adds a second AI call and is not surfaced in the UI. These modules are not product features or part of the core test suite.

## Production prerequisites
Use a same-origin reverse proxy, HTTPS, private backend binding, authentication, rate limits, provider budget controls and operational monitoring. The app currently targets local development. Dependency constraints are bounded but Python dependencies are not a reproducible lockfile.
