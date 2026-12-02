# Project structure

Docker development adds root `compose.yaml` and `.dockerignore`, backend
`Dockerfile`/`constraints-docker.txt`, and frontend `Dockerfile`/`.dockerignore`.
The backend build context is the repository root; frontend uses `frontend/`.
Existing package/source layout is unchanged. `tests/browser/Dockerfile` provides
separate browser tooling, with explicit `mock_server.py`, `integrated-browser.mjs`
and `hot-reload.mjs` verification entrypoints. None is an application startup path.
See [complete Docker structure and guide](development/day-02-docker.md).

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

## Day 2 UI foundation

- frontend/src/components/ui/: shared Button, Card, Field/Input/Textarea/Select, EmptyState and Skeleton.
- frontend/src/styles/tokens.css: palette, font, spacing, radius and motion values.
- frontend/src/styles/ui.css: typography and control states; app.css owns generator layout.
- frontend/public/fonts/: locally served Geist and OFL license.
- docs/development/day-02.md: implementation learning and separate verification results.
- tests/browser/foundation-browser.mjs: isolated browser foundation checks; screenshots go to ignored test-results/batch1/.

## Day 2 Batch 2 shell

frontend/src/components/layout/ owns shared routing/navigation, native dialogs,
planned pages and pointer decoration. main.jsx mounts BrowserRouter and AppLayout.
App.jsx remains the generator at a stable tree position; shell.css owns chrome.
See development/day-02.md for the complete file inventory and walkthrough.

## Day 2 Batch 3 Overview

- frontend/src/components/overview/Overview.jsx: composer, suggestions, feature links,
  decorative SVGs, session activity and replacement confirmation.
- frontend/src/lib/useStudioSession.js: one shared owner above route views.
- frontend/src/styles/overview.css: responsive composition and restrained interactions.
- tests/browser/overview-browser.mjs: isolated browser workflow and screenshot capture.
- test-results/batch3/: ignored visual evidence at six widths and transfer states.

## Day 2 final additions

- tests/browser/final-browser.mjs: three-engine/eight-route/seven-width verification.
- docs/development/day-02-learning-summary.md: practical curriculum source, separate
  from verification evidence.
- docs/development/day-02.md: final review, audit, Git scope and Day 3 handoff.
- test-results/batch4/: ignored screenshots and machine output, never proposed for commit.

Current frontend: main.jsx -> components/layout/AppLayout.jsx -> components/overview/
Overview.jsx and App.jsx (Studio); shared values in lib/useStudioSession.js; primitives
in components/ui; tokens/ui/shell/overview/app CSS in styles. Backend structure unchanged.
