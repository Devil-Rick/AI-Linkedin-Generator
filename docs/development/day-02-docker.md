# Day 2, Batch 0: Docker development prerequisite

Implemented December 2, 2026 on `feature/day-02-ui-foundation`, preserving
Day 1 commit `e6a8483bcfcad1ae6ae0ba4c4ea14ba17887f598`. No commit or push in
this batch. UI redesign, new design skills and MCP configuration remain deferred.

## Architecture and scope

```text
Windows VS Code / Codex -> source files -> bind mounts
Windows browser -> 127.0.0.1:5173 -> frontend Vite
                                      | /api stripped
                                      v
                                backend:8000 FastAPI
                                      |
                                existing providers
```

Only two Compose services exist. Python packages live in the backend image;
frontend packages live in `postwave_frontend_node_modules`. The existing host
`.venv` and `frontend/node_modules` remain untouched and are not runtime inputs.
The root `.env` remains absent. Startup and health work without provider keys.
The API contracts, prompts, scoring, model defaults and UI are unchanged.

## Final structure and file responsibilities

```text
AI-Linkedin-Generator/
  .agents/skills/landing-page-design/SKILL.md  existing, preserved
  .dockerignore                             backend build filtering
  .env.example                              existing provider template
  compose.yaml                              two-service development topology
  backend/
    Dockerfile                              Python image and reload command
    constraints-docker.txt                  existing dependency version snapshot
    requirements.txt                        unchanged canonical requirements
    core/ routes/ schemas/ services/         existing implementation
    main.py                                 unchanged app assembly
  frontend/
    .dockerignore                           frontend build filtering
    Dockerfile                              Node image and npm ci startup
    package.json / package-lock.json        unchanged
    vite.config.js                          proxy target and polling switch
    src/                                    unchanged UI
  tests/
    backend/ frontend/                      existing regression suites
    browser/
      Dockerfile / .dockerignore             isolated browser tooling
      judge-browser.mjs                     existing browser suite, unchanged
      integrated-browser.mjs                real proxy/API with mocked adapters
      mock_server.py                        explicit verification-only entrypoint
      hot-reload.mjs                        browser HMR observation
  docs/
    development/day-02-docker.md             this guide
    ARCHITECTURE.md / STRUCTURE.md           runtime and layout additions
    Decisions.md / Flow.md                   decisions and request flow
    TESTING.md                              Docker verification commands
    PostWave_AI_Master_Roadmap.md            early Day 2 prerequisite
  README.md                                 Docker-first setup
```

## Learning: Docker concepts

An **image** is a packaged filesystem plus defaults for starting a process. A
**container** is a running instance of an image with its own writable layer,
processes and network interface. Rebuilding an image does not alter an already
running container; Compose recreates it when the image/configuration changes.

A **Dockerfile** is the image recipe. `FROM` selects its starting image; `WORKDIR`
sets the directory for later commands; `COPY` adds selected files; `RUN` executes
build-time commands; `ENV` sets non-secret defaults; `USER` selects runtime
identity; `EXPOSE` documents a port; `HEALTHCHECK` defines a recurring probe;
`CMD` supplies the default startup command. Build-time installation as root does
not imply root runtime execution.

The **build context** is the set of files Docker can read for `COPY`. Backend uses
the repository root so `backend` remains a Python package below `/app`. Frontend
uses only `frontend/`. Each context has its own `.dockerignore`; ignore rules
filter build inputs, not runtime bind mounts. Never rely on them to hide a file
that is separately bind-mounted into a container.

Image **layers and caching** let Docker reuse unchanged build steps. Dependency
manifests are copied before source, so source-only changes need not reinstall
packages. Changing requirements or constraints invalidates the backend dependency
layer. Changing either npm manifest invalidates the frontend dependency layer.
Base tags can move; actual resolved digests are recorded below for this run.

A **bind mount** exposes a Windows directory inside a container. Saving in VS Code
changes what the running process sees. `:ro` prevents container writes while still
allowing Windows edits. Frontend is writable so approved npm commands can update
host manifests or generate source. Backend and test mounts are read-only.

A **named volume** is storage managed by Docker. Mounting it at frontend
`node_modules` masks the same path in the Windows source mount. Linux dependencies
and native binaries stay in Docker. A fresh volume is populated from the image's
dependency directory, including its Node-user ownership. Container recreation
preserves the volume; `docker compose down -v` removes it. Normal `down` does not.

**Compose** describes how services are built, configured, connected and started.
Its default project network gives service-name DNS: Vite reaches
`http://backend:8000`. Inside frontend, `localhost` means frontend itself. Browser
code cannot resolve Docker's service DNS and continues using relative `/api`
requests. Vite removes that prefix before forwarding to FastAPI.

**Port publishing** connects a host address/port to a container port. Both servers
listen on `0.0.0.0` inside their isolated containers. Only Vite is published on
Windows, and only at `127.0.0.1:5173`. `EXPOSE 8000` is metadata, not a public
backend port. This preserves local-only access; it is not production security.

**Non-root users** reduce the privileges of application processes. Backend runs
as `appuser` UID/GID 10001; frontend runs as `node` UID/GID 1000. The frontend
volume must be writable by UID 1000. `no-new-privileges` prevents privilege gain
through executable permission mechanisms. `init: true` supplies a small init
process to forward signals and reap orphaned processes.

**Environment injection** supplies settings when a container is created. Compose
reads the supported values from the host shell and root `.env`; shell values take
precedence. `${NAME-}` uses an empty fallback only when unset, preserving explicit
empty values. Backend config still uses `load_dotenv(..., override=False)` and its
existing blank-model and legacy-key fallbacks. No private file is copied or mounted;
provider values are passed only to backend. Docker administrators can inspect
container environment, so this is development configuration, not a secret vault.
Avoid sharing resolved `docker compose config` or complete container inspections
after adding credentials. Changing `.env` requires `docker compose up -d`, not
merely restarting an existing container.

**Health checks** are recurring commands whose exit status reports availability.
Backend checks its existing `/` route; frontend checks Vite's root. They do not
contact providers and do not establish provider readiness. Start periods allow
initialization; repeated failures mark a container unhealthy. Compose waits for
backend health before starting frontend; it does not continuously restart frontend
when backend later fails. `--wait` waits for startup health.

**Hot reload** reconnects editing to running code. Vite polls Windows-mounted files
and pushes updates over its HMR WebSocket. Uvicorn's installed basic reloader polls
Python modification times and restarts its worker. The backend's read-only mount
does not prevent Windows edits. No extra watcher dependency was added. Editing
Python/source does not rebuild images; editing dependency declarations does.

**npm and npx in containers** work like their native equivalents, but the executable
and package cache run in Linux. `npm ci` uses the lockfile and cleans/reinstalls
`node_modules`; it fails on manifest/lock disagreement rather than rewriting the
lockfile. `npx` runs a package CLI, potentially downloading executable code. Use it
only for an approved tool. Source output reaches Windows only through a writable
bind mount. Global installation inside an ephemeral container does not install a
tool for Windows Codex.

## Actual Dockerfiles and Compose configuration

### backend/Dockerfile

```dockerfile
FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY backend/requirements.txt backend/constraints-docker.txt backend/
RUN python -m pip install --no-cache-dir -r backend/requirements.txt -c backend/constraints-docker.txt
RUN useradd --create-home --uid 10001 appuser
COPY --chown=appuser:appuser backend/ backend/
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2)"
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload", "--reload-dir", "/app/backend", "--no-access-log"]
```

### frontend/Dockerfile

```dockerfile
FROM node:24-bookworm-slim

WORKDIR /workspace/frontend
RUN chown node:node /workspace/frontend
USER node
COPY --chown=node:node package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY --chown=node:node . .
EXPOSE 5173
HEALTHCHECK --interval=10s --timeout=3s --start-period=60s --retries=5 \
    CMD node -e "fetch('http://127.0.0.1:5173/').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"
CMD ["sh", "-c", "npm ci --no-audit --no-fund && exec npm run dev -- --host 0.0.0.0 --port 5173 --strictPort"]
```

### compose.yaml

```yaml
name: postwave

services:
  backend:
    build:
      context: .
      dockerfile: backend/Dockerfile
    init: true
    environment:
      GEMINI_API_KEY: "${GEMINI_API_KEY-}"
      Gemini_API_Key: "${Gemini_API_Key-}"
      GROQ_API_KEY: "${GROQ_API_KEY-}"
      GEMINI_MODEL: "${GEMINI_MODEL-}"
      GROQ_MODEL: "${GROQ_MODEL-}"
      JUDGE_MODEL: "${JUDGE_MODEL-}"
    volumes:
      - ./backend:/app/backend:ro
      - ./tests:/app/tests:ro
    security_opt:
      - no-new-privileges:true

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    init: true
    environment:
      BACKEND_PROXY_TARGET: http://backend:8000
      DEV_POLLING: "true"
    ports:
      - "127.0.0.1:5173:5173"
    volumes:
      - ./frontend:/workspace/frontend
      - frontend_node_modules:/workspace/frontend/node_modules
      - ./tests:/workspace/tests:ro
    depends_on:
      backend:
        condition: service_healthy
    security_opt:
      - no-new-privileges:true

volumes:
  frontend_node_modules:
```

### Backend Dockerfile, line by line

| Line | Explanation |
|---|---|
| 1 | Python 3.13 on Debian Bookworm slim; Linux packages, not host Python |
| 3 | Disable `.pyc` writes into mounted source |
| 4 | Flush Python output promptly to container logs |
| 5 | Disable pip's version-check notification |
| 6 | Set `/app` as the import/working directory |
| 7 | Copy canonical requirements and version constraints first |
| 8 | Install required packages with exact existing-version constraints; omit download cache |
| 9 | Create appuser with UID 10001 and a home directory |
| 10 | Copy the package with appuser ownership after dependency installation |
| 11 | Drop root for startup, health checks and normal exec commands |
| 12 | Document port 8000 without publishing it |
| 13 | Probe every 10 seconds, 3-second limit, 15-second grace, five failures |
| 14 | Standard-library HTTP request with a 2-second timeout; failure exits nonzero |
| 15 | Run `backend.main:app` on container interfaces, port 8000, with reload limited to backend and access logs disabled |

### Frontend Dockerfile, line by line

| Line | Explanation |
|---|---|
| 1 | Node 24 on Debian Bookworm slim, with its bundled npm |
| 3 | Set working directory so `../tests/frontend` retains its existing meaning |
| 4 | Give the Node user ownership of the working directory |
| 5 | Run subsequent installation and startup as non-root |
| 6 | Copy both unchanged npm manifests with Node-user ownership |
| 7 | Install locked dependencies during build; disable audit/funding network notices |
| 8 | Copy filtered frontend source after the cacheable dependency step |
| 9 | Document container port 5173 |
| 10 | Probe every 10 seconds, allow 60 seconds for initial dependency installation |
| 11 | Use built-in fetch; HTTP/network failure returns a failing exit code |
| 12 | Reinstall locked dependencies into the mounted volume, then replace the shell with npm; override the native loopback flag inside Docker, require port 5173 |

`npm ci` runs both at build and startup intentionally. Build prepares a standalone
image and seeds ownership; startup synchronizes even a previously existing volume.
It adds several seconds and can require registry access. A failed install prevents
Vite startup. Offline startup is not guaranteed, even though the built image can
run commands offline. Do not run another `npm ci` concurrently with active Vite;
restart frontend for externally changed manifests. No synchronization script exists.

### Compose, line by line

Blank lines separate sections and have no effect.

| Lines | Explanation |
|---|---|
| 1 | Stable project prefix `postwave` for containers, network and volume |
| 3 | Start the service map |
| 4 | Backend service and DNS name |
| 5-7 | Build from repository root using `backend/Dockerfile` |
| 8 | Add signal/reaping init |
| 9 | Begin explicit backend environment allowlist |
| 10 | Canonical Gemini credential, empty when absent |
| 11 | Preserve legacy Gemini credential spelling |
| 12 | Groq credential, empty when absent |
| 13 | Gemini model; blank invokes existing backend default |
| 14 | Groq model; blank invokes existing backend default |
| 15 | Judge model; blank falls back to Gemini model |
| 16 | Begin backend mounts |
| 17 | Bind only backend source read-only; preserve `/app/backend` package |
| 18 | Mount root tests read-only for in-container commands |
| 19-20 | Disallow privilege escalation |
| 22 | Frontend service and DNS name |
| 23-25 | Build from frontend context with its Dockerfile |
| 26 | Add signal/reaping init |
| 27 | Begin frontend environment, without provider settings |
| 28 | Give Vite the backend's internal service URL |
| 29 | Enable Windows-friendly polling |
| 30-31 | Publish container 5173 exclusively on host IPv4 loopback 5173 |
| 32 | Begin frontend mounts |
| 33 | Bind frontend source for edits and approved CLI-generated files |
| 34 | Overlay Docker-managed dependencies at `node_modules` |
| 35 | Mount root tests where the existing npm test script expects them |
| 36-38 | Wait for backend's inherited Dockerfile health check |
| 39-40 | Disallow privilege escalation |
| 42-43 | Declare the persistent dependency volume |

Vite additionally reads `BACKEND_PROXY_TARGET` with native fallback
`http://localhost:8000`, and `DEV_POLLING === "true"` for polling. Its `/api`
rewrite and `changeOrigin` are unchanged. Neither variable has the browser-exposed
`VITE_` prefix. No application component or API client needed modification.

## Commands and routine development

Run from the repository root in PowerShell:

```powershell
docker compose up --build -d
docker compose ps
docker compose logs --tail 100 frontend backend
docker compose stop
docker compose start
docker compose down
```

`stop` retains containers; `start` resumes them. `down` removes containers/network
but retains dependencies. `up --build` builds and creates/recreates as needed.
Use `docker compose up --build -d --wait` when a caller needs health before returning.

For approved future frontend dependencies, stop Vite while changing its volume:

```powershell
docker compose stop frontend
docker compose run --rm --no-deps frontend npm install <approved-package>
docker compose up -d frontend
```

The one-off command replaces the image CMD, so it does not first run startup
`npm ci`. Manifests update on Windows, while dependencies stay in the named volume.
For an approved source-generation CLI:

```powershell
docker compose run --rm --no-deps frontend npx <approved-tool>
```

After external lockfile edits: `docker compose restart frontend`. After approved
Python requirement changes: update constraints deliberately and use
`docker compose up --build -d backend`. Do not install new Python packages with
`docker compose exec pip install`; that creates disposable container drift.

Provider setup is optional: copy `.env.example` to `.env`, edit locally, then
`docker compose up -d`. Never paste keys into commands, screenshots or reports.
Without credentials the health route works; generation reports configuration
failure. This batch used mocks for generated content and created no fake keys.

### Troubleshooting

```powershell
docker compose ps -a
docker compose logs --tail 100 backend
docker compose logs --tail 100 frontend
docker compose exec frontend id
docker compose exec frontend stat -c '%u:%g %n' node_modules
docker compose exec backend python -m pip check
docker compose exec frontend node --version
docker compose exec backend python --version
Invoke-RestMethod http://localhost:5173/api/
```

If 5173 is occupied, stop the conflicting local process deliberately; strict port
mode will not silently switch. If Vite does not start, inspect npm/network errors.
If edits do not appear, confirm source mounts and polling. If backend is unhealthy,
inspect imports and startup logs. Network errors after container replacement may
require frontend restart. For a corrupt dependency volume, `docker compose down -v`
discards this project's generated dependency volume; use only intentionally, then
rebuild/start. Never delete host dependency folders as a Docker repair step.

The OpenAPI JSON is at `/api/openapi.json`. Swagger at `/api/docs` still references
the backend-native `/openapi.json`; no root-path/API behavior change was made.

## Later design tooling: commands only, not installed

The approved disposable tool approach uses Node 24 with Git available in the full
Bookworm image. Mount only `.agents` so the installer cannot read a future root
`.env`. The existing `.agents` directory is already present:

```powershell
function Invoke-DesignSkillTool {
    docker run --rm -it `
        --mount "type=bind,source=$($PWD.Path)\.agents,target=/workspace/.agents" `
        --workdir /workspace `
        node:24-bookworm `
        npx --yes skills@latest @args
}

# Later, after separate approval:
Invoke-DesignSkillTool add https://github.com/pbakaus/impeccable/tree/main/.agents/skills/impeccable --agent codex --copy
Invoke-DesignSkillTool add emilkowalski/skills --agent codex --copy
Invoke-DesignSkillTool add WatermelonCorp/watermelon-platform --skill watermelon-ui --agent codex --copy
```

These command forms were checked against upstream documentation, not executed.
The CLI requires Node >=22.20, supports `--agent codex`, `--copy`, named skills and
direct repository subpaths. Project installation is the default. Copying avoids
Linux symlinks. `/workspace/.agents/skills` maps directly to the project's Windows
`.agents/skills`; host Codex can discover those files. Reload the project/session
if newly installed skills are not shown. Record installer/source revisions at
installation; `latest` and branch URLs are moving references. Root installer lock
metadata is ephemeral with this narrow mount; explicitly export it during the later
installation batch if reproducible skill restoration is required.

Do not run Impeccable's hook installer inside Linux for Windows Codex. Its skill
supports `scripts/impeccable.cmd` on Windows and a self-contained native engine.
Skill copying does not approve hooks. The uploaded landing-page skill is already
present and requires no npm package.

Watermelon offers a hosted HTTP MCP endpoint. The later host-side command is:

```powershell
codex mcp add watermelon --url https://mcp.watermelon.sh/mcp
```

Run that only in Windows with the existing Codex client, after separate approval.
Running Codex configuration inside a disposable Linux container would configure
that container instead. No MCP configuration was changed in Batch 0.

Motion Primitives is a Motion/Tailwind component library, not an established skill
installation command. Select components and review dependencies during Day 2.
Watermelon's platform uses Tailwind 4 while PostWave uses Tailwind 3; copying its
components requires a compatibility review. No design/frontend packages installed.

Sources checked December 2, 2026:
- [Skills CLI requirements](https://github.com/vercel-labs/skills)
- [CLI flags and source formats](https://github.com/vercel-labs/skills/blob/main/docs/commands.md)
- [Impeccable Windows launcher](https://github.com/pbakaus/impeccable/blob/main/.agents/skills/impeccable/SKILL.md)
- [Emil installation](https://github.com/emilkowalski/skills)
- [Watermelon skill and hosted MCP](https://github.com/WatermelonCorp/watermelon-platform)
- [Motion Primitives](https://github.com/ibelick/motion-primitives)
- [Codex skills](https://learn.chatgpt.com/docs/build-skills)
- [Compose precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/)
- [Vite server options](https://vite.dev/config/server-options)

## Five learning questions and answers

1. **Why can Vite use `backend:8000` but browser code cannot?** Compose provides
   service DNS inside its network. The browser runs on Windows and uses `/api` on
   the published frontend origin; Vite performs the internal request.
2. **Why use both a source bind mount and a dependency volume?** The bind mount
   shares editable Windows source. The nested named volume keeps Linux packages
   separate and masks any existing host `node_modules`.
3. **Does `EXPOSE 8000` publish FastAPI?** No. Only a port-publishing rule does.
   Compose publishes frontend on loopback and contains no backend port mapping.
4. **When do I restart versus rebuild?** Source edits reload automatically;
   externally changed npm manifests need frontend restart; Python dependencies or
   Dockerfile changes need rebuild/recreation; environment changes need recreation.
5. **Why is `npm ci` repeated at startup?** A named volume outlives its image and
   may contain stale dependencies. Reinstalling from the current lockfile restores
   consistency, at the cost of startup time and possible network access.

## Verification results (separate from the learning curriculum)

All checks below ran in Batch 0. Browser plugin unavailable; isolated Playwright
1.62.1/Chromium used, matching the already available browser base image. Application
dependencies were not changed for browser tooling. The flow was: application loads,
generate/compare, select/edit/review, partial failure, unavailable judge and reset.

| Check | Result |
|---|---|
| Both application image builds | Passed |
| No-credential startup | Both healthy; root `.env` absent and credential values empty; generation returned 503 without provider access |
| Windows frontend and `/api/` | HTTP 200 through localhost:5173 |
| Publication | Exactly `127.0.0.1:5173`; backend has no published port |
| Runtime users | Backend UID/GID 10001; frontend UID/GID 1000 |
| Volume ownership | `node_modules` owned by 1000:1000 |
| Volume isolation | Container marker absent from host dependency directory |
| Dependency synchronization | Temporary whitespace lockfile edit + restart; npm ci removed volume marker and installed versions matched lockfile; host lockfile restored byte-for-byte |
| Python dependencies | All 32 pinned installed distributions match existing environment; Linux wheels installed; pip check passed |
| Backend regressions | 44 passed |
| Frontend regressions | 7 passed |
| Production build | Passed, Vite 7.3.5 |
| Existing browser regression | Passed desktop 1440x1000 and mobile 360x800, clipboard, alternatives, stale reviews, failures/reset; no runtime errors |
| Integrated browser | Passed real Vite/FastAPI with only provider methods mocked; real structured validation/ranking and manual review |
| Frontend hot reload | Windows CSS edit appeared in the open browser without document reload |
| Backend hot reload | Windows Python route edit changed response through Vite; restored route returned original response |
| Host dependency independence | Standalone images with no mounts and `--network none`: backend app imported and frontend built |
| Credentials | No actual/fake keys created; none in frontend environment; root .env not mounted; builds explicitly copy filtered source only |
| Preservation | Branch/HEAD, application manifests, API/UI source, `.agents` and existing host environments retained |

The mock server was temporary and removed; normal Compose services were restored.
Existing diagnostic regressions use their own mock fixtures; no live provider calls
were made. Screenshots are ignored artifacts under `test-results/`.

### Actual runtimes and image identifiers

| Component | Resolved version |
|---|---|
| Docker Engine / Compose | 29.7.2 / v5.3.1 |
| Backend | Python 3.13.18 |
| Frontend | Node v24.23.0, npm 11.21.3, Vite 7.3.5 |
| Browser tooling | Playwright 1.62.1, separate image |

Base image digests from build resolution:
- Python: `sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3`
- Node: `sha256:f3690d9da7fcdea20facb2f14f08cbd0f6e442164d8b4bae44f11e850597b48f`
- Browser: `sha256:dcc5531e97840b9b5e794f2814476b21571c5124a3fca2267d73041f56e7580e`

Application image IDs reported by Docker for this completed build:
- `postwave-backend:latest`: `sha256:3ae57a6e482fd7cb47107e50597316140665cc5cd16d736b891750a2a62a08cd`
- `postwave-frontend:latest`: `sha256:b4c66b8bed5865b51938f4948a3eb6531dd6a0938d0b4583a213d246c865ec80`
- `postwave-browser-check:latest`: `sha256:be54940074fb51b3c0ee9e8dd462174bd3bf7568d6f1030bf662f89e212461a4`

These are local build evidence, not permanent tag guarantees. Runtime patch versions
come from the approved Python 3.13/Node 24 tags. Application dependency versions did
not change. Constraints exclude pip (image tooling); no Windows-only distribution
was present to exclude. Constraints are version pins, not a hash-locked supply-chain
manifest. A future incompatibility/version change requires approval.

### Known limitations and next step

Development-only: no authentication/public deployment approval. Real provider
credentials, availability and generation quality remain unverified by design.
Windows polling consumes extra CPU; registry failures can block npm ci startup.
Existing Starlette/httpx deprecation and stale Browserslist warnings remain. Bundled
npm reports an esbuild install-script approval warning; Linux build and browser
execution passed without changing package policy or dependency versions.
Swagger's root-path behavior is unchanged. Browser Chromium coverage does not
establish every browser/platform. No production image optimization was attempted.

Batch 0 ends here. Design skills, MCP setup and Day 2 UI implementation need the
next explicit approval. No commits or pushes were performed.

## Day 2 Batch 4 verification update

Docker configuration and dependency versions are unchanged. Both services restored
healthy after temporary opt-in provider-mocked integration. Backend UID 10001, frontend
UID 1000; only 127.0.0.1:5173 published. The existing isolated Playwright image also
runs Firefox 153.0 and WebKit 26.5 alongside Chromium 151.0.7922.34; no browser install
on Windows or application package addition. Earlier Batch 0 tooling-installation
statements are historical: project design skills are now installed locally. Proposed
Git handling and the unchanged eight-package dev audit are in day-02.md Batch 4.
