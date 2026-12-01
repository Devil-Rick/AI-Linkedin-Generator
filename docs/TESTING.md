# Validation and remaining gaps

## Automated checks
Run from the project root:
```powershell
npm test
npm run build
.\.venv\Scripts\python -B -m unittest discover -s tests -p "test_*.py"
```

Backend tests cover winner selection, weighted scores and ties, concurrent generation, invalid input, missing keys, provider failures, single-candidate fallback, malformed/missing/duplicate judge results, edited-draft review, anonymous judge prompts and Gemini/Groq adapter contracts. All provider calls are mocked.

Node tests cover input validation, transport failures and comparison parsing, including invalid scores, candidate IDs and unavailable-judge results.

## Browser regression
Install Playwright in your development environment if needed (npm install --no-save --package-lock=false playwright). Use a locally installed Microsoft Edge, or set BROWSER_CHANNEL to an installed Playwright browser channel.

Build and serve dist locally on port 5188 (for example python -m http.server 5188 --bind 127.0.0.1 --directory dist), then run:
```powershell
node tests/browser/judge-browser.mjs
```
BASE_URL can override the preview URL. PLAYWRIGHT_MODULE can point to an existing Playwright module installation. Screenshots are written to ignored test-results/. The script intercepts generation/review calls and never sends content to a real provider.

Checks include recommended draft selection, alternative selection, edit/brief invalidation, re-review, clipboard, failed regeneration preservation, unranked judge fallback, partial results, reset during generation and mobile overflow. Browser assertions are separate from unit tests.

## Recorded validation ? 2026-12-01
- Backend: 17 tests passed, all provider calls mocked.
- Frontend: 7 Node tests passed.
- Production Vite build passed.
- Headless Edge checks passed at desktop and 360px mobile width, with no page runtime errors.
- Desktop judge-panel screenshot visually inspected.
- Live Gemini/Groq calls, actual account model access, full assistive-technology audit and production deployment were not verified.

## Live integration
Set GEMINI_API_KEY and GROQ_API_KEY locally; optional GEMINI_MODEL, GROQ_MODEL and JUDGE_MODEL select models. Generate a comparison and inspect both candidates, scores and suggestions. This uses up to three paid provider calls. Review an edit to verify the single-call judge path. Health alone is not evidence of provider readiness.

## Remaining scope
No authentication, public rate limiting, durable drafts, analytics or LinkedIn publishing. Model recommendations and factual accuracy are not guaranteed; a judge can be wrong or favor its own model family. Transport timeouts and browser aborts do not guarantee cancellation of server-side work. NLP remains experimental.
