# PostWave AI — LinkedIn Generator

Turn an idea into an editable LinkedIn draft, preview it, and copy the text. React/Vite frontend, FastAPI backend, Gemini and Groq generation with a Gemini editorial judge. Nothing is published automatically.

FastAPI awaits a compiled LangGraph workflow for generation. It prepares both prompts once, runs the Gemini and Groq LCEL writers in parallel, and sends surviving drafts to the native Gemini Judge. A Judge failure leaves valid drafts available for editing. See the [implementation record](docs/development/day-06.md) and [request lifecycle](docs/development/day-06-learning-summary.md#day-6-consolidated-request-lifecycle).

In Studio, choose **Refine** beside the current editor, select an intention, then inspect the revision before accepting or discarding it. Each refinement can call the selected writer once. Use **Review current draft** for a fresh Judge assessment. See the [Day 7 implementation record](docs/development/day-07.md).

Studio now reports preparation, each writer's progress, and evaluation as they happen. Stop waiting preserves the editor; a running provider call can still finish. The existing JSON generation endpoint remains available. See the [Day 8 closure](docs/development/day-08.md#batch-5---closure) and [learning walkthrough](docs/development/day-08-learning-summary.md).

## Local draft storage

Choose **Save draft** in Studio. **Draft Library** supports search, reopen, rename and confirmed deletion. **History** previews saved revisions. Confirming restore appends changed writing state and preserves later history. These operations require no AI keys. Image previews stay in the tab. Autosave is deferred.

Compose starts PostgreSQL 16 Alpine on an internal network and runs Alembic before FastAPI. Inspect the installed revision with `docker compose exec -T backend python -m alembic -c backend/alembic.ini current`. The named postgres_data volume survives ordinary restarts. Keep the application on loopback. All local clients share one workspace. Authentication, ownership checks and a restricted database role are prerequisites for sharing. See the [Day 9 record](docs/development/day-09.md) and [learning guide](docs/development/day-09-learning-summary.md).

## Docker development (recommended)

Requires Docker Desktop running Linux containers. Before first startup, create a local `.env` from `.env.example` if needed. Set a unique nonempty POSTGRES_PASSWORD and retain it with the database volume. Run these commands from the repository root.

```powershell
docker compose up --build -d
docker compose ps
```

Open http://localhost:5173. No Windows Node/npm installation or Python virtual
environment is required. Provider settings are optional for saving and browsing. Configure them in the local backend environment for AI features.

Only Vite is published, at `127.0.0.1:5173`; FastAPI is reachable through Vite's
`/api` proxy and Docker networking. OpenAPI JSON is available at
http://localhost:5173/api/openapi.json. Swagger's backend-native schema URL is
unchanged; its UI is not configured for the `/api` prefix.

Edit source normally on Windows. Vite polls bind-mounted files; Uvicorn reloads
Python changes. Dependencies stay in the backend image and frontend named volume.
Frontend startup runs `npm ci` every time: predictable lockfile synchronization,
but slower startup and registry access may be required. Restart frontend after
external lockfile edits. Existing host dependencies are preserved and unused.

```powershell
docker compose logs --tail 100 frontend backend
docker compose exec frontend npm test
docker compose exec frontend npm run build
docker compose exec backend python -m unittest discover -s tests -t . -p "test_*.py"
docker compose down
```

See [Day 2 Docker guide](docs/development/day-02-docker.md) for line-by-line
configuration, dependency management, security, tooling and actual verification.

## Optional native setup

Requires Node.js 22.12+ and Python 3.11+. Before first startup, create a local `.env` from `.env.example` if needed. Set a unique nonempty POSTGRES_PASSWORD and retain it with the database volume. Run these commands from the repository root.

```powershell
npm --prefix frontend ci
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set GEMINI_API_KEY and GROQ_API_KEY in .env. GROQ_MODEL defaults to openai/gpt-oss-120b. JUDGE_MODEL selects the Gemini reviewer and falls back to GEMINI_MODEL if omitted. GEMINI_MODEL defaults to gemini-2.5-flash; availability depends on your provider account. The legacy Gemini_API_Key spelling is also accepted. Never put a provider key in frontend variables. The backend loads the repository-root .env independently of the working directory; existing process variables take precedence. backend/requirements.txt is canonical; the root requirements.txt forwards to it.

Start these in separate terminals, both from the repository root:

```powershell
.\.venv\Scripts\python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000 --no-access-log
npm --prefix frontend run dev
```

Open http://localhost:5173. Vite forwards /api/* to localhost:8000, removing /api. API documentation: http://localhost:8000/docs. The health endpoint confirms the app process is running, not provider readiness.

## Checks

```powershell
npm --prefix frontend test
npm --prefix frontend run build
.\.venv\Scripts\python -m unittest discover -s tests -t . -p "test_*.py"
```

Backend tests mock the provider and do not spend API credits. See [testing](docs/TESTING.md) for browser and live checks.

## Documentation

- [Project structure](docs/STRUCTURE.md): directories, responsibilities and generated files

- [PRD](docs/PRD.md): users, scope, requirements and acceptance criteria
- [Design](docs/DESIGN.md): layout, interaction states and accessibility
- [Architecture and API](docs/ARCHITECTURE.md): components, contracts and deployment
- [Decisions](docs/Decisions.md): implementation choices and tradeoffs
- [Flow](docs/Flow.md): generation, editing, images and reset
- [Testing and gaps](docs/TESTING.md): verification and remaining work

## Deployment boundaries

Build with npm --prefix frontend run build. Serve frontend/dist through a web server and proxy /api/* to the backend with the /api prefix removed. Vite's development proxy is not a production deployment. Bind the backend privately, use HTTPS, and add authentication, rate limits and spend controls before exposing generation publicly.

Save draft stores text and writing context in local PostgreSQL. Unsaved changes and image previews expire on refresh. Images stay in the browser and are not sent to Gemini. Idea, audience and style are sent to Gemini and Groq when Generate & compare is selected. Gemini also receives both drafts for judging. Review current draft sends the current text and brief to Gemini. Generation uses up to three provider calls; re-review uses one. Verify generated claims before sharing.

## Compare and improve
Gemini and Groq run independent LangChain writer pipelines. A native Gemini Judge reviews the accepted drafts. Follow one Studio submission in the [Day 4 learning guide](docs/development/day-04-learning-summary.md#walk-through-a-studio-request).

Generate & compare creates one draft per provider and selects the highest judge-scored result. The Judge feedback panel shows both alternatives, per-criterion scores, a rationale, actionable improvements and claims to verify. Edit your text and select Review current draft to refresh feedback. Partial results are clearly marked; a failed judge returns unranked drafts. See [architecture](docs/ARCHITECTURE.md) for the contract and ranking rules.

Application JSON diagnostics use server-generated X-Request-ID correlation headers and omit private payloads. Do not expose the app publicly until authentication, authorization, request limits, rate limits, quotas and spending controls are verified. See [Day 1 diagnostics and reproducibility](docs/development/day-01.md).

Day 2 references: [Docker development](docs/development/day-02-docker.md) and
[UI foundation walkthrough and verification](docs/development/day-02.md).

## Day 2 workspace status

Overview at / uses the Precision Honeycomb workspace, a safe quick brief, five writing
suggestions. AI Studio at /studio generates, compares,
edits, reviews and copies drafts. The Quiet Dock becomes bottom navigation on narrow
or short screens. Settings at /settings provides working Appearance controls:
Midnight Steel (default) and Warm Obsidian. Theme and cursor preferences are browser-local.
Brand DNA, Knowledge Base, Planner, Library and Analytics remain planned pages.

Navigation preserves the editor. Refreshing a saved Studio URL loads the last committed state.
No account, database, publishing, or saved-draft functionality is implied.
See [final design](docs/DESIGN.md), [Day 2 closure report](docs/development/day-02.md#phase-d-final-review-and-day-2-closure),
and [consolidated learning summary](docs/development/day-02-learning-summary.md).
The final local screenshot gallery is http://127.0.0.1:5180/day-02-final/ while the
separate preview container is running. It is not an application route or deployment.
The generation path analyzes the brief once before drafting. Explicit preferences and the original source govern both candidates. Since Day 5 Batch 3, draft diagnostics run only when explicitly invoked offline; ordinary generation proceeds directly from valid candidates to the native Judge. The analyzer remains available for diagnostics and benchmarking. See [Day 5 performance and parity](docs/development/day-05-batch-3-report.md), [Day 3 implementation](docs/development/day-03.md) and the [blind benchmark worksheet](docs/development/day-03-benchmark.md).
