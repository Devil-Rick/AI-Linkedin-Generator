# Validation and remaining gaps

## Docker checks (Day 2 Batch 0)

From the project root, with Docker Desktop using Linux containers:

```powershell
docker compose up --build -d --wait
docker compose exec backend python -m unittest discover -s tests -t . -p "test_*.py"
docker compose exec backend python -m pip check
docker compose exec frontend npm test
docker compose exec frontend npm run build
Invoke-RestMethod http://localhost:5173/api/
```

Results: 44 backend and 7 frontend checks passed; Linux package parity and pip check
passed; Vite production build passed. Existing host environments are not used.
See [Batch 0 evidence](development/day-02-docker.md) for runtime/image identifiers,
hot reload, mounts, non-root identity, security boundaries and remaining warnings.

Browser tooling is a separate image, not a frontend dependency or Compose service.
It uses the version-matched Playwright package and browsers. Run the existing suite:

```powershell
docker build -t postwave-browser-check -f tests/browser/Dockerfile tests/browser
docker run --rm --network container:postwave-frontend-1 `
  --mount "type=bind,source=$($PWD.Path)\tests,target=/work/tests,readonly" `
  --mount "type=bind,source=$($PWD.Path)\test-results,target=/work/test-results" `
  postwave-browser-check
```

Create the output directory first if absent (`New-Item -ItemType Directory -Force
test-results`). The browser shares frontend's network namespace, so localhost
targets the real Vite server and supports clipboard's secure-context requirement.
Only local application content is visited. Desktop/mobile screenshots are ignored
artifacts. Browser API mocks validate UI states without provider calls.

For the full real proxy/API flow, temporarily replace backend with the explicit
mock-provider entrypoint and always restore it:

```powershell
docker compose stop backend
try {
  docker run -d --rm --name postwave-mock --network postwave_default --network-alias backend `
    --mount "type=bind,source=$($PWD.Path)\tests,target=/app/tests,readonly" `
    postwave-backend python -m tests.browser.mock_server
  if ($LASTEXITCODE -ne 0) { throw 'Mock backend startup failed' }
  # Allow the health check to confirm startup before browser execution.
  do {
    Start-Sleep -Seconds 1
    $health = docker inspect postwave-mock --format '{{.State.Health.Status}}'
  } while ($health -eq 'starting')
  if ($health -ne 'healthy') { throw 'Mock backend unhealthy' }
  docker run --rm --network container:postwave-frontend-1 `
    --mount "type=bind,source=$($PWD.Path)\tests,target=/work/tests,readonly" `
    postwave-browser-check node /work/tests/browser/integrated-browser.mjs
  if ($LASTEXITCODE -ne 0) { throw 'Integrated browser failed' }
} finally {
  docker stop postwave-mock
  docker compose up -d --wait
}
```

The mock entrypoint patches provider methods without keys; real prompts, concurrent
writers, structured judge validation, ranking, response serialization and browser
rendering run. The normal Compose file never selects mock mode. Batch 0 also proved
Windows hot reload by restoring temporary CSS/Python edits byte-for-byte. The
`hot-reload.mjs` observer waits for `--postwave-docker-hmr: verified` on the root
element and verifies the document was not reloaded. Restore any probe edit afterward.

Provider availability and quality are outside this mocked verification scope.

## Automated checks
Run from the project root:
```powershell
npm --prefix frontend test
npm --prefix frontend run build
.\.venv\Scripts\python -B -m unittest discover -s tests -t . -p "test_*.py"
```

Backend tests cover winner selection, weighted scores and ties, concurrent generation, invalid input, missing keys, provider failures, single-candidate fallback, malformed/missing/duplicate judge results, edited-draft review, anonymous judge prompts and Gemini/Groq adapter contracts. All provider calls are mocked.

Node tests cover input validation, transport failures and comparison parsing, including invalid scores, candidate IDs and unavailable-judge results.

## Browser regression
After approval, install Playwright in your development environment if needed (npm --prefix frontend install --no-save --package-lock=false playwright). Use a locally installed Microsoft Edge, or set BROWSER_CHANNEL to an installed Playwright browser channel.

Build and serve frontend/dist locally on port 5188 (for example python -m http.server 5188 --bind 127.0.0.1 --directory frontend/dist), then run:
```powershell
$env:PLAYWRIGHT_MODULE = (Resolve-Path frontend/node_modules/playwright).Path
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

## Batch 1 verification (2026-12-02 session)

18 backend tests passed (17 existing plus the cwd-independent dotenv-path regression); 7 frontend tests passed. pip check passed. Production build passed outside the sandbox after an esbuild filesystem access denial. Mocked headless Edge regression passed at desktop/mobile widths without runtime errors. Uvicorn and Vite started on loopback; direct health and proxied /api/ health returned the expected JSON, frontend returned HTTP 200. Python 3.13.15, Node 24.22.1, Vite 7.3.5. No live provider calls, installs or upgrades. Existing Starlette/httpx deprecation and stale Browserslist-data warnings remain.

## Batch 3 diagnostics

44 backend and 7 frontend tests pass. Tested Python 3.13.15, Node 24.22.1 and npm 10.9.2. No dependencies installed or upgraded. See development/day-01.md for exact checks, dependency-locking recommendations, privacy boundaries and loopback smoke evidence. pip check is a consistency check, not a vulnerability audit. Browser tooling installation requires approval; reuse PLAYWRIGHT_MODULE when available.

## Final Day 1 verification
44 backend and 7 frontend tests passed, along with pip check, imports, production build, loopback startup, health/proxy/header checks, mocked browser regression including 360px mobile, and a browser-to-real-FastAPI workflow with mocked provider methods. No paid calls. See development/day-01.md for commands, Git scope and limitations. The first Vite startup retry was blocked by automatic approval-review usage limits; the later retry and all required checks passed.

## Day 2 Batch 1 evidence

The reusable foundation passed 44 backend regressions, 7 frontend regressions, production build, existing generator browser checks, integrated FastAPI workflow with mocked providers, and foundation-browser.mjs. The latter checks font/palette/contrast, native form and error semantics, skip focus, disabled/loading/error states, reduced motion, button targets and 360/390/768px overflow. Both Compose services were healthy after restoration. This is Chromium coverage, not a complete assistive-technology audit. See development/day-02.md for Docker-only commands and screenshot paths. No live provider calls.
