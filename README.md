# PostWave AI — LinkedIn Generator

Turn an idea into an editable LinkedIn draft, preview it, and copy the text. React/Vite frontend, FastAPI backend, Gemini generation. Nothing is published automatically.

## Local setup

Requires Node.js 22.12+ and Python 3.11+. From the repository root:

```powershell
npm ci
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set GEMINI_API_KEY in .env. GEMINI_MODEL defaults to gemini-2.5-flash; availability depends on your provider account. The legacy Gemini_API_Key spelling is also accepted. Never put a provider key in frontend variables.

Start these in separate terminals, both from the repository root:

```powershell
.\.venv\Scripts\python -m uvicorn Backend.main:app --reload --host 127.0.0.1 --port 8000
npm run dev
```

Open http://localhost:5173. Vite forwards /api/* to localhost:8000, removing /api. API documentation: http://localhost:8000/docs. The health endpoint confirms the app process is running, not provider readiness.

## Checks

```powershell
npm test
npm run build
.\.venv\Scripts\python -m unittest discover -s tests -p "test_*.py"
```

Backend tests mock the provider and do not spend API credits. See [testing](docs/TESTING.md) for browser and live checks.

## Documentation

- [PRD](docs/PRD.md): users, scope, requirements and acceptance criteria
- [Design](docs/DESIGN.md): layout, interaction states and accessibility
- [Architecture and API](docs/ARCHITECTURE.md): components, contracts and deployment
- [Decisions](docs/Decisions.md): implementation choices and tradeoffs
- [Flow](docs/Flow.md): generation, editing, images and reset
- [Testing and gaps](docs/TESTING.md): verification and remaining work

## Deployment boundaries

Build with npm run build. Serve dist through a web server and proxy /api/* to the backend with the /api prefix removed. Vite's development proxy is not a production deployment. Bind the backend privately, use HTTPS, and add authentication, rate limits and spend controls before exposing generation publicly.

Drafts and images are held in memory and disappear on refresh or Start fresh. Images stay in the browser and are not sent to Gemini. Idea, audience and style are sent to Gemini when Generate is selected. Verify generated claims before sharing.
