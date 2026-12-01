# Project structure

The physical checkout remains AI-Linkedin-Generator. Run the commands below from its root.

```text
AI-Linkedin-Generator/
|-- backend/
|   |-- __init__.py
|   |-- core/ (__init__.py, config.py, exceptions.py, logging.py)
|   |-- main.py
|   |-- routes/ (__init__.py, health.py, posts.py)
|   |-- schemas/ (__init__.py, post_request.py, review_request.py, score_response.py)
|   |-- services/ (__init__.py, comparison_service.py, llm_service.py,
|   |              prompt_service.py, score_service.py, nlp_service.py)
|   |-- requirements.txt
|   `-- requirements-nlp.txt
|-- frontend/
|   |-- src/
|   |   |-- main.jsx
|   |   |-- App.jsx
|   |   |-- components/ (PostPreview.jsx, JudgePanel.jsx)
|   |   |-- lib/api.js
|   |   `-- styles/app.css
|   |-- index.html
|   |-- package.json
|   |-- package-lock.json
|   |-- vite.config.js
|   |-- tailwind.config.js
|   `-- postcss.config.js
|-- tests/
|   |-- __init__.py
|   |-- backend/ (__init__.py, test_api.py, test_layout.py, test_reliability.py, test_diagnostics.py)
|   |-- frontend/api.test.js
|   `-- browser/judge-browser.mjs
|-- docs/
|   |-- development/day-01.md
|   |-- PostWave_AI_Master_Roadmap.md
|   `-- Existing PRD, design, architecture, flow, decisions and testing documents
|-- AGENTS.md
|-- .env.example
|-- .gitignore
|-- requirements.txt
`-- README.md
```

## Responsibilities

backend/main.py assembles the FastAPI routers. routes/ owns HTTP handling;
schemas/ owns validated input/output contracts; services/ owns prompt building,
provider calls, concurrent comparison and judging. nlp_service.py remains an
inactive experiment, with optional dependencies in requirements-nlp.txt.

frontend/src/main.jsx mounts React. App.jsx coordinates the form, editor and
session state. components/ holds preview and judge views, lib/api.js performs
HTTP calls and response validation, and styles/app.css supplies the UI styles.
Vite, Tailwind and PostCSS configuration stays alongside the frontend package.

backend/requirements.txt is the canonical Python dependency definition. Root
requirements.txt forwards to it for existing installation commands. No versions
were changed. frontend/package-lock.json remains the existing npm lockfile.

## Local files

.venv/ stays at the root. Installed node_modules/ and generated dist/ moved into
frontend/. test-results/ stays at the root. These and Python caches are ignored.
The root .env is loaded by an absolute source-derived path, never a frontend path.

## Commands

```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
npm --prefix frontend run dev
npm --prefix frontend test
npm --prefix frontend run build
python -B -m unittest discover -s tests -t . -p "test_*.py"
```

The tests package and explicit discovery top-level (-t .) distinguish
 tests.backend from the application's backend package. Browser tests remain at
tests/browser/judge-browser.mjs; see TESTING.md for tooling prerequisites.
