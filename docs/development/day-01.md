# Day 1 foundation implementation

Status: Day 1 approved local implementation and verification complete. Git commit awaits approval; live integrations and public exposure are not approved.
Starting commit: 2a69fa7. Branch: feature/day-01-foundation. No commit or push.

## Alignment and scope

Read root AGENTS.md and docs/PostWave_AI_Master_Roadmap.md. The approved Day 1
plan is narrower than the roadmap's eventual architecture. No backend/app layer,
future feature directories, framework additions or UI redesign were introduced.
The physical checkout remains AI-Linkedin-Generator. User-added guidance files
were preserved; the roadmap gained this checkpoint. Live provider calls and
commits mentioned in the broad roadmap are not authorized by this batch.

## Original and updated layout

Before: Backend/{main.py,routes,models,services,requirements*.txt}; root src/,
index.html, package*.json and Vite/Tailwind/PostCSS configs; root tests/ and docs/.
After: backend/{main.py,routes,schemas,services,requirements*.txt}; frontend/
contains src/, HTML, npm manifests and all frontend configs. Tests and docs stay
at root. See ../STRUCTURE.md for the full current tree.

## Migration and file responsibilities

| Original | Destination and responsibility |
|---|---|
| Backend/__init__.py | backend/__init__.py: Python package marker |
| Backend/main.py | backend/main.py: FastAPI assembly; imports updated |
| Backend/routes/__init__.py, health.py, posts.py | backend/routes/: package marker, health, generation/review HTTP handlers; imports updated |
| Backend/models/__init__.py, post_request.py, review_request.py, score_response.py | backend/schemas/: package marker, input brief, edited draft request and comparison contracts; imports updated |
| Backend/services/__init__.py | backend/services/__init__.py: package marker |
| Backend/services/comparison_service.py | backend/services/comparison_service.py: concurrent generation and selection; imports updated |
| Backend/services/llm_service.py | backend/services/llm_service.py: provider adapters; explicit root dotenv path |
| Backend/services/prompt_service.py | backend/services/prompt_service.py: unchanged writing prompt |
| Backend/services/score_service.py | backend/services/score_service.py: structured judge; imports updated |
| Backend/services/nlp_service.py | backend/services/nlp_service.py: retained inactive optional experiment |
| Root requirements.txt | backend/requirements.txt: identical canonical declarations |
| Backend/requirements.txt | Root requirements.txt: compatibility forwarding role reversed |
| Backend/requirements-nlp.txt | backend/requirements-nlp.txt: unchanged optional dependencies |
| src/main.jsx, App.jsx | frontend/src/: unchanged React mount and session orchestration |
| src/components/PostPreview.jsx, JudgePanel.jsx | frontend/src/components/: unchanged preview and feedback views |
| src/lib/api.js, src/styles/app.css | frontend/src/: unchanged API client and styling |
| index.html | frontend/index.html: unchanged /src/main.jsx entry relative to Vite root |
| package.json | frontend/package.json: test path updated and hosts set to loopback |
| package-lock.json | frontend/package-lock.json: byte-identical dependency lock |
| vite.config.js, tailwind.config.js, postcss.config.js | frontend/: unchanged proxy, source scanning and CSS configuration |
| node_modules/, dist/ | frontend/: existing ignored dependency/build directories moved; build regenerated |

Additional changes: tests/frontend/api.test.js points to frontend/src/lib/api.js;
tests/backend/test_api.py uses backend.schemas imports. tests/__init__.py isolates
test imports; tests/backend/test_layout.py verifies dotenv discovery. README,
STRUCTURE, ARCHITECTURE, TESTING, Decisions and Flow were updated for new paths.
This development log and roadmap checkpoint record evidence. No empty future
modules, dependency changes or changes to prompts, score weights or ranking.

## Problem and architecture

Mixing backend and frontend entry points at root obscured which tool owns which
files. The generic models name described Pydantic contracts, not database models.
Moving to backend/schemas makes that role explicit without introducing persistence.

Request lifecycle remains:
1. frontend/src/main.jsx mounts App.jsx.
2. App validates input, calls lib/api.js and tracks cancellation/loading state.
3. Vite forwards /api/generate-post to /generate-post on FastAPI.
4. routes/posts.py validates a PostRequest and calls ComparisonService.generate.
5. PromptService builds the existing prompt. Two workers call Gemini and Groq.
6. Available drafts go to ScoreService; Gemini returns structured feedback.
7. Pydantic and candidate-ID checks validate it. Grounding counts twice; four
   other criteria count once. Sum is divided by six; existing tie-break applies.
8. ComparisonResponse returns candidates and selected draft to App/ JudgePanel.
9. Manual /review-post re-evaluates the edited draft. Partial failures and
   unranked judge fallbacks retain their existing behavior.

## Important code, line by line

In backend/services/llm_service.py:

```python
from pathlib import Path
load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)
```

- Path imports Python's standard-library filesystem path abstraction; no package added.
- __file__ identifies llm_service.py, independent of the terminal's directory.
- resolve() produces an absolute path.
- parents[0] is services/, parents[1] backend/, parents[2] the repository root.
- / ".env" joins that root to the private configuration file.
- load_dotenv reads it at module import, as before.
- override=False explicitly preserves already-set process environment variables.
- Missing credentials still fail per provider when called, not on app startup.
  Model normalization and centralized settings belong to Batch 2.

An import such as `from backend.schemas.post_request import PostRequest` now names
the lowercase application package, contract package and class. Only location
changed; Pydantic fields, validation and response names did not change.

Root requirements.txt contains `-r backend/requirements.txt`: pip includes the
canonical file rather than maintaining duplicate version declarations.

frontend/package.json uses `node --test ../tests/frontend/*.test.js`. npm runs
scripts from the frontend package directory; `..` reaches the root tests folder.
`npm --prefix frontend ...` selects that package while the terminal stays at root.
Vite's unchanged `/src/main.jsx` and Tailwind's `./src/` now refer to frontend/.

`python -m unittest discover -s tests -t .` sets the start folder to tests and the
import top-level to the repository. tests/__init__.py lets discovery import
`tests.backend.test_api` instead of shadowing the application as `backend`.

The new regression test computes the expected repository root, changes cwd to a
temporary unrelated folder, patches dotenv.load_dotenv, executes the adapter via
runpy.run_path, asserts the exact absolute .env path and override=False, then
restores cwd in finally. run_path avoids replacing imported application classes;
the mock avoids loading secrets and no provider methods execute.

## Alternatives and trade-offs

- A backend/app hierarchy is useful later but adds no value to this narrow move.
- Keeping root frontend files avoids path edits but leaves tool ownership mixed.
- Duplicating Python requirements risks drift; a forwarding file preserves old
  install commands with a single definition. It is still bounded, not locked.
- Source-relative dotenv loading is deterministic; deployments that relocate
  code should use process environment variables. Arbitrary nearby .env discovery
  is intentionally removed. Central configuration remains next batch.
- A full package install/pyproject setup could solve imports but adds tooling.
  Explicit unittest top-level solves the current test-name collision simply.
- A case-only Windows rename may be missed: Backend was renamed through a
  temporary intermediate directory. Git initially retained uppercase index paths;
  a two-step git mv recorded the case rename and models-to-schemas rename.
  These 17 rename-only entries are staged; content edits remain unstaged.
  The index alone is not a runnable snapshot and must not be committed alone.
  No commit, push or history rewrite was performed.
- Loopback dev/preview hosts were changed now to satisfy the newly supplied
  AGENTS.md rule. Broader security work remains Batch 3.

## Commands and actual evidence

Run from the repository root:

```powershell
.\.venv\Scripts\python -B -m unittest discover -s tests -t . -p "test_*.py"
npm --prefix frontend test
.\.venv\Scripts\python -m pip check
npm --prefix frontend run build
.\.venv\Scripts\python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
npm --prefix frontend run dev
```

For browser checks, use an existing Playwright installation via PLAYWRIGHT_MODULE,
serve frontend/dist on 127.0.0.1:5188, and run node tests/browser/judge-browser.mjs.
No new tooling was installed. This environment used its existing cached Node/npm
and Playwright paths; normal npm commands above are equivalent.

| Check | Actual result |
|---|---|
| Backend unit/API | 18 passed: original 17 plus cwd regression |
| Frontend Node | All original 7 passed |
| Python dependency consistency | No broken requirements |
| Production build | Passed; sandbox attempt denied esbuild filesystem access, authorized outside-sandbox rerun passed |
| Backend startup/health | Uvicorn on 127.0.0.1:8000; expected health JSON |
| Frontend startup | Vite on 127.0.0.1:5173; HTTP 200 |
| Vite proxy | /api/ returned backend health JSON |
| Mocked headless Edge | Winner, alternatives, stale feedback, re-review, clipboard, failures, partial results, reset race, mobile layout passed; no runtime errors |
| npm lockfile | SHA256 unchanged: 3198A1FA915FA49494A4CDF533C3DDE81AB72E779EC6603C31A153E931C38131 |

Runtime: Python 3.13.15, Node 24.22.1, Vite 7.3.5. Existing Starlette/httpx
deprecation and stale Browserslist-data warnings remain; no upgrades made.
Live provider integrations, account access and production deployment are unverified.

## Deferred work and next steps

Batch 2: judge-size policy, centralized settings, response invariants. Batch 3:
safe diagnostics, remaining security hygiene and dependency strategy. Batch 4:
final verification/documentation. Day 1 must remain unchecked until finished.
Day 2 roadmap objective is the design system, subject to separate approval.
NLP is inactive and its optional dependencies were neither installed nor integrated.
Public exposure remains prohibited until authentication, authorization, tenant
isolation, request limits, quotas and spending controls are verified.

## Understanding check

1. Why do /api/generate-post and /generate-post stay unchanged when Python files move?
2. Why does unittest now use -t . and a tests/__init__.py package marker?
3. How does the absolute dotenv path differ from cwd-based discovery, and which
   value wins when both the process environment and .env define the same key?

Final source comparison: 26 moved source/config files matched HEAD after accounting
for approved import and dotenv-path changes. Dependency declarations matched.
Git ignore checks confirmed frontend/node_modules, frontend/dist, .venv and
test-results remain ignored.


## Batch 2: configuration and reliability

Approved scope implemented on feature/day-01-foundation, with existing index
preserved. No dependency changes, frontend edits, paid calls, commits or pushes.

### Problems and affected files

- New backend/core/__init__.py marks the shared configuration package.
- New backend/core/config.py centralizes environment loading, model defaults,
  credential lookup and ConfigurationError. Small functions avoid configuration
  snapshots, caching and secret-bearing object representations.
- backend/services/llm_service.py delegates settings, preserves ConfigurationError
  as an import for existing callers, and separates JSON and post size policies.
- backend/services/comparison_service.py resolves each writer model once and uses
  that exact value for the worker call and candidate metadata.
- backend/schemas/score_response.py defines schema-derived size constants and
  validates final response relationships. Scoring and ranking are unchanged.
- tests/backend/test_layout.py now checks the config module's root dotenv path.
- tests/backend/test_api.py uses valid JSON in its structured adapter fixture.
- New tests/backend/test_reliability.py covers configuration, real adapter call
  arguments with mocked transports, size limits and response invariants.

### Configuration resolution and alternatives

At config module import, load_dotenv reads the root .env with override=False.
Existing process values win for the same variable, including empty values.
After loading, model_for, judge_model and api_key read os.environ on every call.
There is no cached settings object: patch.dict and subsequent environment changes
remain visible. Editing .env itself requires a process restart; it is not reread
for every call. Canonical GEMINI_API_KEY wins over legacy Gemini_API_Key when
truthy, preserving the original alias behavior; each spelling independently
obeys process-over-file precedence. A whitespace-only key is rejected safely.

Functions are sufficient for five scalar settings. A dataclass would create a
snapshot and require decisions about refreshing it and hiding secrets in repr.
A Pydantic settings layer would add machinery (and potentially a dependency)
without helping these small lookups. Pydantic remains appropriate for API data.

Line-by-line walkthrough of the new configuration logic:
- Path(__file__).resolve().parents[2] locates the repository root from core/config.py.
- load_dotenv(..., override=False) loads local settings without replacing process values.
- os.getenv(name, "") returns a current string or an empty fallback.
- .strip() removes surrounding model-name whitespace.
- `or default` handles unset, empty and whitespace-only models identically.
- judge_model uses an explicit nonblank JUDGE_MODEL or the resolved Gemini model.
- api_key branches by provider, checks only that provider's credentials and raises
  a sanitized ConfigurationError when missing. Merely importing the app or
  checking health does not call api_key.
- LLMService exposes staticmethod delegates to preserve existing callers/mocks.
- The comparison task loop stores `model = LLMService.model_for(provider)` once;
  both metadata and pool.submit(..., model=model) use that value. The judge path
  already resolved its model once and continues to do so.

### Separate output contracts

A post is plain text with a 12,000-character limit. Judge output is an object
with up to two reviews. Each review contains a 40-character candidate ID,
1 rationale, up to 5 improvements and up to 5 concerns, each at most 1,500
characters. Maximum bounded string content is:

    2 * (40 + (1 + 5 + 5) * 1500) = 33,080 Unicode code points

JSON escaping may encode one supplementary-plane character as two six-character
surrogate escapes. Allow 12 serialized characters per code point and 4,096 for
fixed keys, punctuation, numeric scores and formatting:

    33,080 * 12 + 4,096 = 401,056 serialized characters

Constants used in this calculation also define the actual Pydantic field bounds.
The finite formatting allowance intentionally rejects excessive whitespace even
if the decoded object would fit. This is a character bound, not a network-byte
limit. The existing 4,096 output-token cap remains unchanged; the larger character
policy does not guarantee the provider can produce a maximal schema instance.

Line-by-line: _judge_text checks type, nonblank content and total length before
parsing. json.loads rejects malformed JSON; parsing/recursion errors become a
sanitized ValueError. strip removes only surrounding whitespace, never truncates
JSON. generate_gemini chooses this path only when a structured schema is supplied;
plain generation still uses _text and its original 12,000-character bound.
ScoreService then runs JudgeOutput.model_validate_json and the existing exact
candidate-ID coverage check. Valid JSON syntax alone does not establish a valid
judge response, and a structured-output request is not a reason to trust a model.

Alternatives: removing the limit would allow unbounded text; reusing the post
limit rejects legitimate feedback; truncating JSON corrupts it. A separate,
schema-derived policy keeps each contract explicit.

### Pydantic execution and cross-field invariants

Field constraints first validate nested types, list lengths, text and scores.
ComparisonResponse's model_validator(mode="after") then receives parsed objects:
1. Build an ID-to-candidate dictionary; compare its length to detect duplicates.
2. Require a selected ID and matching selected post.
3. Require any recommendation to reference an existing candidate.
4. Require a recommendation exactly when judge_status is reviewed.
5. For unavailable judging, require both review and score to be absent.
6. For reviewed candidates, require both fields, matching review.candidate_id,
   and an overall score equal to Scores.overall().
7. Return self to complete model validation; ValueError becomes ValidationError.

A field validator is appropriate for one value, but a model validator sees the
relationships between status, IDs, posts and scores. Validation is at the final
response boundary because orchestration temporarily constructs unranked candidates
and then assigns reviews and scores. Enabling assignment validation on each
intermediate assignment would reject these legitimate transitional objects.
No new winner-selection constraint or ranking policy was added.

### Regression and actual verification

Commands (from repository root):

```powershell
.\.venv\Scripts\python -B -m unittest discover -s tests -t . -p "test_*.py"
npm --prefix frontend test
.\.venv\Scripts\python -m pip check
.\.venv\Scripts\python -B -c "from backend.main import app; from backend.core import config"
git diff --check
git diff --cached --check
```

- 32 backend tests passed: Batch 1's 18 plus 14 focused tests.
- 7 frontend tests passed.
- pip check: no broken requirements.
- Application/config/schema imports passed; judge bound confirmed as 401056.
- Original incomplete-provider, missing/duplicate/unknown judge-ID, partial
  provider, unavailable judge, manual review and ranking tests remain passing.
- A schema-valid JSON fixture of exactly 13,805 characters passes the mocked
  Gemini adapter and ScoreService; the same content is rejected as a post.
- Maximum escaped Unicode schema content fits the bound. Empty, malformed and
  excessive JSON and posts over 12,000 characters are rejected.
- Model metadata matches actual SDK/HTTP call arguments with blank model settings.
- Full build/browser checks were not repeated: frontend files, build configuration
  and public response fields did not change; Batch 1 evidence remains historical.

Mocking replaces provider transports with controlled objects, so tests exercise
request arguments and response processing without paid calls. Regression tests
capture the previously failing size case and invalid relationships, rather than
assuming a successful happy-path API call proves correctness. An initial Unicode
fixture was corrected to use chr(0x1F600) because the Windows shell altered a
literal emoji during file creation; the final suite passes.

### Remaining boundaries and understanding check

No external factual verification or live model access has been established.
The existing Starlette/httpx deprecation warning remains. Settings are process
configuration, not a live-edit API. Response models remain mutable after validation;
these checks protect construction/validation at the response boundary. Batch 3
logging/security work is not implemented. Day 1 remains incomplete.

1. If GEMINI_MODEL is whitespace and JUDGE_MODEL is unset, which model is reported
   and called? Why can patch.dict change the answer without clearing a cache?
2. Why can a 13,805-character judge response be valid while a post of that length
   must fail? Which checks still run after the larger size limit passes?
3. A response says judge_status=unavailable but includes an overall score. Where
   is it rejected, and why is a model validator appropriate?

Final Batch 2 checks: both Git whitespace checks passed. The staged diff SHA256
remained 67eb111fca34e18b3b62423da2f9eabdefcdedc3fc3b574b274f1102892b5b96,
identical to the pre-edit index. Existing staged work was preserved.


## Batch 3: observability, diagnostics and local security

### Scope, architecture and file responsibilities

Approved Batch 3 only. No changes to frontend behavior, model choices, prompts,
weights, HTTP body contracts, retries, dependencies or judge-size validation.
No paid calls, installations, commits or pushes. Existing staged work preserved.

New files:
- backend/core/logging.py: single application logger, safe JSON events, ContextVar,
  operation timing and pure ASGI request middleware.
- backend/core/exceptions.py: typed malformed/structured-output errors and safe
  exception classification using installed SDK/HTTP exception types.
- tests/backend/test_diagnostics.py: 12 focused regression tests.

Modified files:
- backend/main.py configures logging once and registers middleware.
- backend/services/comparison_service.py records generation, provider, judge and
  partial-recovery events and explicitly propagates context into each worker.
- backend/services/llm_service.py uses typed malformed-response errors and validates
  Groq response shape before accessing fields; accepted results are unchanged.
- backend/services/score_service.py uses a typed invalid-structured-output error
  for existing candidate-ID failures; Pydantic validation remains unchanged.
- .gitignore excludes private env variants, common virtual environments and caches.
- README and TESTING document safe startup and reproducibility; STRUCTURE records
  the new core modules. This log and roadmap checkpoint retain learning evidence.

Current relevant structure:

```text
backend/
  main.py
  core/
    __init__.py
    config.py
    exceptions.py
    logging.py
  routes/
  schemas/
  services/
tests/backend/
  test_api.py
  test_layout.py
  test_reliability.py
  test_diagnostics.py
```

### Logging versus observability

Logging records discrete events. Observability is the broader ability to explain
system behavior using logs, metrics, traces and evidence. This batch supplies
correlated event logs and durations, not a tracing platform or metrics database.
No usage/cost/token measurements are invented. INFO JSON events go to stderr
through one marked handler on the postwave logger; propagation is disabled so a
root handler does not print them again. Repeated initialization does not attach
another marked handler. Provider errors are logged once at their operation
boundary; recovery catches do not log the same error again.

Request flow: HTTP -> middleware UUID/context -> existing synchronous route ->
comparison -> copied context per generation worker -> judge -> existing response
with X-Request-ID -> completion event -> context reset. Body contracts are intact.

### Important new code, line by line

```python
request_id = ContextVar("request_id", default=None)
token = request_id.set(str(uuid4()))
# execute request and emit response header
request_id.reset(token)
```

- ContextVar stores a value in the current execution context, not one shared global
  request string. It prevents overlapping async requests from overwriting IDs.
- uuid4 generates a new server-controlled ID for every HTTP request. Incoming
  X-Request-ID is ignored, avoiding trusting arbitrary external values.
- set returns a token describing the previous value.
- reset(token) runs in finally, including error/cancellation paths, restoring that
  previous context rather than blindly setting a global value to None.

RequestContextMiddleware is pure ASGI: __call__ receives scope, receive and send.
Non-HTTP scopes pass through. For HTTP, send_with_id intercepts response.start,
records status and appends X-Request-ID, replacing any prior header of that name.
It does not inspect request/response bodies, headers, URL query strings or source
text. Completion runs after the application call, measuring through response send.
Unstarted unexpected failures return the normal sanitized Internal Server Error
500 body with a correlation header, without logging an exception traceback. If a
response has already started, the middleware cannot replace it and re-raises;
context still resets. Cancellation propagates and cleanup still runs; the default
500 in a completion event in that case means no response-start status was observed.

```python
pool.submit(copy_context().run, generate_candidate, fn, prompt, model, provider)
```

- Ordinary ThreadPoolExecutor schedules work on independent threads and does not
  automatically copy the submitter's ContextVars. FastAPI's synchronous dispatch
  already propagates context via its runtime, but our nested pool needs explicit work.
- copy_context() creates a separate snapshot for each task. Reusing one Context
  concurrently would be invalid.
- .run enters that snapshot for generate_candidate, then restores the worker's
  prior context even when the function raises. A reused-worker failure test proves it.
- generate_candidate wraps the existing provider call and draft validation in
  one operation timer, so empty/oversized results count as failures, not successes.

The operation context manager calls perf_counter before work, yields to execute
it, logs a classified failure and re-raises on Exception, or records completion
on success. perf_counter is monotonic: clock corrections cannot make elapsed
wall-clock durations jump backward. Multiplying the difference by 1000 yields
milliseconds, rounded to three decimal places. Request duration uses the same clock.

The event function builds only named fields. It never accepts prompts, response
objects, arbitrary exception details or a free-form extra dictionary. Call sites
supply constant operation/provider names. Model identifiers are represented by
the first 12 hex characters of SHA256, supporting comparison without logging
arbitrary model configuration text. Fingerprints are identifiers, not encryption
or a guarantee against identifying a known model by guessing.

### Structured classification and privacy

Installed google-genai.APIError exposes numeric code and sensitive details/message;
only code is inspected. ClientError and ServerError inherit that behavior. httpx
HTTPStatusError exposes response.status_code; TimeoutException and TransportError
are classified by type. Classification order is configuration, structured errors,
malformed responses, timeouts, transport errors, then HTTP codes:

| Evidence | Category |
|---|---|
| ConfigurationError | missing_configuration |
| Pydantic ValidationError / InvalidStructuredOutput | invalid_structured_output |
| MalformedProviderResponse | malformed_provider_response |
| httpx timeout / TimeoutError | timeout |
| httpx TransportError | network_failure |
| 401 / 403 / 429 | authentication_failure / authorization_failure / rate_limit |
| 500-599 | provider_server_error |
| Other structured HTTP code | provider_http_error |
| Unrecognized exception | unexpected_internal_failure |

Unknown messages containing words such as 401 or timeout do not influence the
category. No provider-specific codes are invented. Typed errors subclass ValueError,
so existing callers/tests remain compatible. Invalid Groq JSON/field structure is
translated locally; unknown application ValueErrors are not broadly mislabeled.

Privacy is achieved by omission, not by trying to scrub secrets from raw exception
strings after logging. Tests inject fake keys, authorization text, source, prompts,
posts, raw judge text and response bodies. None appear in captured application
logs. Actual third-party debug logging or an externally configured server/proxy
logger is outside this application logger's control; do not enable payload debug
logging. Recommended Uvicorn startup disables access logs, which can include URLs.

Example from the actual loopback health smoke check:

```json
{"event":"request_received","request_id":"a926b8ef-aec2-4d57-9b89-6516219a1bae","operation":"http"}
{"event":"request_completed","request_id":"a926b8ef-aec2-4d57-9b89-6516219a1bae","operation":"http","duration_ms":30.831,"http_status":200}
```

### Local security verification

Existing frontend dev and preview scripts both explicitly use --host 127.0.0.1.
README backend startup explicitly uses --host 127.0.0.1; the Vite proxy is unchanged.
git check-ignore --no-index confirmed exclusion of .env, .env.local,
.env.production, backend/.env.local, .venv and venv contents, node_modules,
__pycache__, frontend/dist, test-results and .pytest_cache. Root and nested
.env.example remain trackable. No credential file was read, changed or exposed.

Do not expose this application publicly until authentication, authorization,
request limits, rate limits, quotas and spending controls are implemented and
verified. Tenant isolation is also required before multi-user persistence.
Loopback binding and ignore rules do not implement those controls.

### Dependency reproducibility

Actual tested runtimes: Python 3.13.15; Node.js 24.22.1; npm 10.9.2.
Existing package-lock.json SHA256 remains
3198A1FA915FA49494A4CDF533C3DDE81AB72E779EC6603C31A153E931C38131.
Python declarations are bounded requirements, not an exact lock. Recommended
future strategy: keep direct bounds as intent and produce a reviewed, transitive,
hash-pinned lock using an approved tool on supported Python/platform targets;
verify a clean-environment install in CI. Selecting/installing that tool requires
separate approval. pip check verifies installed requirement consistency, not
security or absence of vulnerabilities. No dependency tooling changed here.

Install commands, for user setup (not executed in this batch):

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
```

Browser regression needs Playwright plus an installed supported browser. The
existing suite defaults to Microsoft Edge; PLAYWRIGHT_MODULE can identify an
existing external Playwright installation and BROWSER_CHANNEL selects a channel.
If tooling is absent, approve its installation first; it is not a locked project
dependency today. Serve frontend/dist on loopback port 5188 and run
node tests/browser/judge-browser.mjs with that environment configured.

Existing warnings: Starlette TestClient deprecates its httpx integration; the
previous Vite build reported stale Browserslist data. No upgrades were attempted.

### Judge bound review

No defect confirmed; policy left unchanged. Two reviews each allow a 40-character
ID and eleven 1,500-character strings: 2*(40+11*1500)=33,080 code points.
Worst-case JSON surrogate escaping uses 12 ASCII characters per code point;
33,080*12+4,096=401,056 serialized characters. Fixed keys, punctuation and score
numbers fit the additional allowance, which also permits bounded formatting.
Arbitrarily padded otherwise-valid JSON is intentionally not accepted. This is
conservative and justified for this schema, not a recommended typical response
size. Character limits differ from bytes and tokens; max_output_tokens remains
4,096 and can stop a response long before the maximum schema size. Completion
checks still reject truncated responses. Generated plain-text posts retain their
separate 12,000-character rule. No scoring or prompt changes were made.

### Actual results and limitations

- Full backend suite: 44 passed (32 baseline plus 12 diagnostic tests).
- Full frontend suite: 7 passed.
- pip check: no broken requirements; application/core imports passed.
- Ignore checks passed as listed above; template exclusions verified separately.
- Uvicorn started on 127.0.0.1:8011 with --no-access-log. GET / returned HTTP 200,
  the original health JSON, and a server UUID different from the supplied ID.
- Concurrent request test synchronized four provider workers: each pair and its
  judge retained its own request's correlation ID. Failure/cancellation cleanup,
  worker reuse, handler idempotence, monotonic duration, classified fallback and
  no private log content all passed. The temporary smoke server was stopped.
- Frontend runtime/build checks were not repeated; no frontend/config change.
- No live provider integration, production readiness or vulnerability claim.
- No authentication, external telemetry, token metrics or durable logs introduced.

### Alternatives and learning questions

Thread-local storage alone would not isolate async tasks on the same thread.
Passing a request ID through every service signature is explicit but intrusive;
ContextVar plus copied worker contexts preserves APIs. Decorator middleware is
shorter but pure ASGI makes header interception and context lifetime explicit.
A new observability framework is unnecessary for this local milestone.

1. Why does each ThreadPoolExecutor task need its own copy_context(), and what
   prevents an old request ID from surviving on a reused worker after failure?
2. A provider raises HTTP 429 with a body containing a private draft: which fields
   should appear in logs, and why must str(exception) never be logged?
3. How do pip check, npm ci and a future hash-pinned Python lock differ in what
   they prove? Why does a successful health check not establish provider readiness?

Batch 3 is complete; Batch 4 remains unapproved and Day 1 remains incomplete.


## Batch 4 final review and acceptance

Starting commit 2a69fa7; branch feature/day-01-foundation. This batch changed only
documentation and ignored verification artifacts. Earlier staged/unstaged work was
preserved; nothing was staged, committed, pushed or merged. Day 2 not started.

### Before and after

```mermaid
flowchart LR
 A[Root React src] --> B[Vite proxy]
 B --> C[Backend routes]
 C --> D[Concurrent Gemini and Groq]
 D --> E[Gemini judge and weighted ranking]
 E --> A
```

```mermaid
flowchart LR
 A[frontend/src unchanged UI] --> B[Vite loopback proxy]
 B --> C[UUID middleware and backend/routes]
 C --> D[Services with copied worker contexts]
 F[core/config] --> D
 D --> E[Providers and structured judge]
 E --> G[schemas and response invariants]
 G --> A
 C --> H[Safe JSON diagnostics]
 D --> H
```

The modular service boundary can later host LangChain adapters or LangGraph
orchestration without moving HTTP/UI responsibilities. Neither is implemented.

### Review findings by severity

- Critical/high regressions: none confirmed in the approved local scope.
- High release limitation: unauthenticated paid endpoints remain unsuitable for
  public exposure. Auth, authorization, request/rate limits, quotas and spending
  controls are deferred requirements, not completed security controls.
- Medium technical debt: Python dependencies are not transitively locked; provider
  access, model availability and factual/judge quality are unverified. Browser
  tooling is externally installed rather than project-locked. Abort does not
  cancel server work or establish a spend budget.
- Low: existing Starlette/httpx deprecation and stale Browserslist warnings remain.
  Logging after an already-started response cannot replace its status; third-party
  logs are outside the application logger. No unrelated refactoring performed.
- Documentation drift corrected: implemented config/diagnostics and validation,
  current checkpoint, future dark UI distinction, test evidence and Git review.

Reviewed tracked changes against 2a69fa7 plus all relevant untracked core/test
files. Lowercase backend paths are in the Git index; no uppercase duplicate
implementation remains. Empty __init__.py files are legitimate package markers.
Routes, prompts, score weights, stable tie-break and model defaults remain intact.
Frontend source is unchanged. Writing prompt and dependency declarations were
compared to original content. Lockfile's Git object is identical to baseline:
70547d4ddb9564b1430ccf5f295b6f3c301ee62a. Working-copy SHA256 remains the recorded
3198a1fa915fa49494a4cdf533c3dde81ab72e779ec6603c31a153e931c38131. Windows CRLF
means working bytes differ from the LF Git blob; this is not a lockfile edit.

### Executed verification

| Check | Result |
|---|---|
| Backend unittest discovery, -s tests -t . | 44 passed versus original 17 |
| npm --prefix frontend test | 7 passed versus original 7 |
| python -m pip check | No broken requirements; not a vulnerability audit |
| Application/core imports | Passed |
| npm --prefix frontend run build | Passed, Vite 7.3.5 |
| Backend startup | Real FastAPI app, mocked provider methods, 127.0.0.1:8000 |
| Frontend startup | Vite 127.0.0.1:5173, strict port |
| Direct health | HTTP 200, original body and UUID header |
| Frontend health | HTTP 200 |
| Vite /api/ proxy | HTTP 200, backend UUID header |
| Existing mocked Edge suite | Passed: selection/edit/review/copy/failures/reset/mobile |
| Mobile overflow | 360px check passed; screenshot generated |
| Integrated browser/Vite/FastAPI | Passed with provider methods mocked, no browser API interception |
| Git ignore and templates | Private env/artifacts ignored; .env.example trackable |
| Current-source secret patterns | 55 proposed files scanned; no matched patterns |
| Whitespace checks | Both working and staged diff passed |

Integrated verification used ignored test-results/day1_mock_server.py and
 day1_integrated.mjs. It executed actual input validation, prompt construction,
concurrent writers (barrier synchronized), request context assertions, real
ScoreService JSON/schema/ID validation, weighted ranking, response serialization,
frontend rendering and manual review. Partial writer timeout and malformed judge
JSON exercised actual fallback paths. Existing diagnostic tests cover sanitized
logs, invalid IDs, context isolation and deterministic weighted ties.

Commands used existing cached Node/npm/Playwright binaries, equivalent to:

```powershell
.\.venv\Scripts\python -B -m unittest discover -s tests -t . -p "test_*.py"
npm --prefix frontend test
.\.venv\Scripts\python -m pip check
npm --prefix frontend run build
npm --prefix frontend run dev -- --strictPort
node tests/browser/judge-browser.mjs
node test-results/day1_integrated.mjs
```

Browser suite BASE_URL was http://127.0.0.1:5173; PLAYWRIGHT_MODULE pointed to the
existing cached Playwright. Headless Edge was used. Production build was separately
verified; browser workflows ran against Vite dev. An automatic approval-review
usage limit initially blocked Vite startup; retry after user continuation passed.
No remaining required check is blocked. Python 3.13.15, Node 24.22.1, npm 10.9.2.

### Security review limits

Current-source scan checked Gemini/Groq token patterns and private-key headers,
without printing matching values. It is heuristic, not exhaustive secret detection
or a history scan. No real private environment files were inspected. Provider
credentials remain backend-only. No generated artifacts or environments appear in
proposed source scope. Tests establish safe application logging with injected fake
private values; they do not certify externally configured logging or deployment.
The app is NOT approved for public exposure. No live provider requests were made.

### Learning and readiness

Regression tests check that existing behavior still works. Integration tests check
components working together; this final run connects browser, proxy and backend.
Mocks make failures/concurrency deterministic and avoid costs; they cannot prove
actual credentials, provider availability, latency, pricing or content quality.
Passing local tests cannot supply missing access controls or deployment evidence.

Review Git in three views: git diff --cached shows the proposed index snapshot;
git diff shows working changes not in that snapshot; git ls-files --others
--exclude-standard finds untracked source. All three matter here: committing only
the current index would omit the final reliability and diagnostics implementation.

Day 2 is ready for planning, not authorized implementation: roadmap design-system
work covers React composition, reusable components, typography/spacing, responsive
shell/navigation and dark mode. Any shadcn dependency needs approval. Current
product UI remains unchanged, and future milestones are preserved.

Acceptance: all approved local implementation, test, documentation, privacy and
Git-review checks satisfied. Commit status is separately pending. Live provider
verification and production security are explicitly excluded/deferred.

Five practical questions:
1. Trace one request from frontend input through both writers, judge and editor.
2. Why does schema-valid judge JSON need a different size policy from a post?
3. How do process settings, root .env and uncached model resolution interact?
4. How are correlation IDs isolated across requests and reused worker threads?
5. Which staged, unstaged and untracked files must be reviewed before a complete
   commit, and what do mocked tests still leave unverified?

Recommended commit message: refactor: establish PostWave Day 1 foundation
Do not commit .env variants, .venv, node_modules, dist, caches, test-results or
local mock-server/browser artifacts.

### Final Git review snapshot

```text
 M .gitignore
A  AGENTS.md
D  Backend/requirements.txt
MM README.md
R  Backend/__init__.py -> backend/__init__.py
RM Backend/main.py -> backend/main.py
R  Backend/requirements-nlp.txt -> backend/requirements-nlp.txt
A  backend/requirements.txt
R  Backend/routes/__init__.py -> backend/routes/__init__.py
R  Backend/routes/health.py -> backend/routes/health.py
R  Backend/routes/posts.py -> backend/routes/posts.py
R  Backend/models/__init__.py -> backend/schemas/__init__.py
R  Backend/models/post_request.py -> backend/schemas/post_request.py
R  Backend/models/review_request.py -> backend/schemas/review_request.py
RM Backend/models/score_response.py -> backend/schemas/score_response.py
R  Backend/services/__init__.py -> backend/services/__init__.py
RM Backend/services/comparison_service.py -> backend/services/comparison_service.py
RM Backend/services/llm_service.py -> backend/services/llm_service.py
R  Backend/services/nlp_service.py -> backend/services/nlp_service.py
R  Backend/services/prompt_service.py -> backend/services/prompt_service.py
RM Backend/services/score_service.py -> backend/services/score_service.py
MM docs/ARCHITECTURE.md
 M docs/DESIGN.md
MM docs/Decisions.md
MM docs/Flow.md
 M docs/PRD.md
AM docs/PostWave_AI_Master_Roadmap.md
MM docs/STRUCTURE.md
MM docs/TESTING.md
AM docs/development/day-01.md
R  index.html -> frontend/index.html
R  package-lock.json -> frontend/package-lock.json
R  package.json -> frontend/package.json
R  postcss.config.js -> frontend/postcss.config.js
R  src/App.jsx -> frontend/src/App.jsx
R  src/components/JudgePanel.jsx -> frontend/src/components/JudgePanel.jsx
R  src/components/PostPreview.jsx -> frontend/src/components/PostPreview.jsx
R  src/lib/api.js -> frontend/src/lib/api.js
R  src/main.jsx -> frontend/src/main.jsx
R  src/styles/app.css -> frontend/src/styles/app.css
R  tailwind.config.js -> frontend/tailwind.config.js
R  vite.config.js -> frontend/vite.config.js
M  requirements.txt
A  tests/__init__.py
MM tests/backend/test_api.py
AM tests/backend/test_layout.py
M  tests/frontend/api.test.js
?? backend/core/
?? tests/backend/test_diagnostics.py
?? tests/backend/test_reliability.py
```

Staged summary:
```text
 AGENTS.md                                          |  66 ++++
 Backend/requirements.txt                           |   1 -
 README.md                                          |  16 +-
 {Backend => backend}/__init__.py                   |   0
 {Backend => backend}/main.py                       |   4 +-
 {Backend => backend}/requirements-nlp.txt          |   0
 backend/requirements.txt                           |   6 +
 {Backend => backend}/routes/__init__.py            |   0
 {Backend => backend}/routes/health.py              |   0
 {Backend => backend}/routes/posts.py               |  10 +-
 {Backend/models => backend/schemas}/__init__.py    |   0
 .../models => backend/schemas}/post_request.py     |   0
 .../models => backend/schemas}/review_request.py   |   2 +-
 .../models => backend/schemas}/score_response.py   |   0
 {Backend => backend}/services/__init__.py          |   0
 .../services/comparison_service.py                 |   8 +-
 {Backend => backend}/services/llm_service.py       |   3 +-
 {Backend => backend}/services/nlp_service.py       |   0
 {Backend => backend}/services/prompt_service.py    |   0
 {Backend => backend}/services/score_service.py     |   4 +-
 docs/ARCHITECTURE.md                               |   4 +-
 docs/Decisions.md                                  |   4 +
 docs/Flow.md                                       |   4 +
 docs/PostWave_AI_Master_Roadmap.md                 | 415 +++++++++++++++++++++
 docs/STRUCTURE.md                                  | 124 +++---
 docs/TESTING.md                                    |  15 +-
 docs/development/day-01.md                         | 190 ++++++++++
 index.html => frontend/index.html                  |   0
 package-lock.json => frontend/package-lock.json    |   0
 package.json => frontend/package.json              |   6 +-
 postcss.config.js => frontend/postcss.config.js    |   0
 {src => frontend/src}/App.jsx                      |   0
 {src => frontend/src}/components/JudgePanel.jsx    |   0
 {src => frontend/src}/components/PostPreview.jsx   |   0
 {src => frontend/src}/lib/api.js                   |   0
 {src => frontend/src}/main.jsx                     |   0
 {src => frontend/src}/styles/app.css               |   0
 tailwind.config.js => frontend/tailwind.config.js  |   0
 vite.config.js => frontend/vite.config.js          |   0
 requirements.txt                                   |   7 +-
 tests/__init__.py                                  |   1 +
 tests/backend/test_api.py                          |  10 +-
 tests/backend/test_layout.py                       |  21 ++
 tests/frontend/api.test.js                         |   4 +-
 44 files changed, 816 insertions(+), 109 deletions(-)
```

Unstaged summary:
```text
 .gitignore                             |   7 +
 README.md                              |   4 +-
 backend/main.py                        |   4 +
 backend/schemas/score_response.py      |  50 ++-
 backend/services/comparison_service.py |  27 +-
 backend/services/llm_service.py        |  62 ++--
 backend/services/score_service.py      |   3 +-
 docs/ARCHITECTURE.md                   |   5 +
 docs/DESIGN.md                         |   5 +-
 docs/Decisions.md                      |   3 +
 docs/Flow.md                           |   3 +
 docs/PRD.md                            |   3 +
 docs/PostWave_AI_Master_Roadmap.md     |  18 +-
 docs/STRUCTURE.md                      |   3 +-
 docs/TESTING.md                        |   9 +-
 docs/development/day-01.md             | 562 ++++++++++++++++++++++++++++++++-
 tests/backend/test_api.py              |   4 +-
 tests/backend/test_layout.py           |   2 +-
 18 files changed, 716 insertions(+), 58 deletions(-)
```

Relevant untracked files:
```text
backend/core/__init__.py
backend/core/config.py
backend/core/exceptions.py
backend/core/logging.py
tests/backend/test_diagnostics.py
tests/backend/test_reliability.py
```

Complete proposed final file scope (plus deletion of original moved paths):
```text
.env.example
.gitignore
AGENTS.md
README.md
backend/__init__.py
backend/core/__init__.py
backend/core/config.py
backend/core/exceptions.py
backend/core/logging.py
backend/main.py
backend/requirements-nlp.txt
backend/requirements.txt
backend/routes/__init__.py
backend/routes/health.py
backend/routes/posts.py
backend/schemas/__init__.py
backend/schemas/post_request.py
backend/schemas/review_request.py
backend/schemas/score_response.py
backend/services/__init__.py
backend/services/comparison_service.py
backend/services/llm_service.py
backend/services/nlp_service.py
backend/services/prompt_service.py
backend/services/score_service.py
docs/ARCHITECTURE.md
docs/DESIGN.md
docs/Decisions.md
docs/Flow.md
docs/PRD.md
docs/PostWave_AI_Master_Roadmap.md
docs/STRUCTURE.md
docs/TESTING.md
docs/development/day-01.md
frontend/index.html
frontend/package-lock.json
frontend/package.json
frontend/postcss.config.js
frontend/src/App.jsx
frontend/src/components/JudgePanel.jsx
frontend/src/components/PostPreview.jsx
frontend/src/lib/api.js
frontend/src/main.jsx
frontend/src/styles/app.css
frontend/tailwind.config.js
frontend/vite.config.js
requirements.txt
tests/__init__.py
tests/backend/__init__.py
tests/backend/test_api.py
tests/backend/test_diagnostics.py
tests/backend/test_layout.py
tests/backend/test_reliability.py
tests/browser/judge-browser.mjs
tests/frontend/api.test.js
```
