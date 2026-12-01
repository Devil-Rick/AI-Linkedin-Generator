# PostWave AI — LinkedIn Generator

Turn an idea into an editable LinkedIn draft, preview it, and copy the text. React/Vite frontend, FastAPI backend, Gemini and Groq generation with a Gemini editorial judge. Nothing is published automatically.

## Local setup

Requires Node.js 22.12+ and Python 3.11+. From the repository root:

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

Drafts and images are held in memory and disappear on refresh or Start fresh. Images stay in the browser and are not sent to Gemini. Idea, audience and style are sent to Gemini and Groq when Generate & compare is selected. Gemini also receives both drafts for judging. Review current draft sends the current text and brief to Gemini. Generation uses up to three provider calls; re-review uses one. Verify generated claims before sharing.

## Compare and improve
Generate & compare creates one draft per provider and selects the highest judge-scored result. The Judge feedback panel shows both alternatives, per-criterion scores, a rationale, actionable improvements and claims to verify. Edit your text and select Review current draft to refresh feedback. Partial results are clearly marked; a failed judge returns unranked drafts. See [architecture](docs/ARCHITECTURE.md) for the contract and ranking rules.

Application JSON diagnostics use server-generated X-Request-ID correlation headers and omit private payloads. Do not expose the app publicly until authentication, authorization, request limits, rate limits, quotas and spending controls are verified. See [Day 1 diagnostics and reproducibility](docs/development/day-01.md).
