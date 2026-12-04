# Day 4 — LangChain integration

## Final review, December 4, 2026

Batches 0 through 4 are approved. Batch 5 has completed its local review and is awaiting closure approval on feature/day-04-langchain-integration at Day 3 HEAD edc02dd3fdd269f53788460612bbccc92d9a37ba. The chronological batch records below describe the state at each checkpoint. Both production writers now use LCEL. The native Gemini Judge is the approved evaluation path.

### Verification and limits

- Backend discovery ran with final backend and test sources mounted read-only, Docker --pull=never --network none and tests/__init__.py loaded before provider exercises. All 87 checks passed after consolidating duplicate Google usage extraction. Both standalone lessons also ran under the guard.
- Seven frontend checks passed. The Vite production build transformed 1,614 modules using --configLoader runner and a writable output directory. The runner avoids a config-loader write on the read-only source mount. Browserslist emitted its existing data-age advisory.
- Chromium exercised the production bundle over loopback inside a network-disabled container. judge-browser.mjs intercepted the Studio API with synthetic responses. Recommendation, alternative selection, stale feedback, edited-draft review, copy, error retention, single survivor, unavailable Judge, reset during a pending request and mobile width passed. No page runtime errors. The initial static server redirected /studio to /studio/ and missed the application route. Serving index.html at the original route resolved the harness issue. A second Chromium run went through Vite preview and FastAPI using the repaired synthetic writer/Judge fixture. It verified the returned request ID, ranked candidates, edited review, partial generation and Judge-unavailable recovery. All three processes shared a network-disabled container namespace. The fixture now reads system instructions and the JSON source from DraftPrompt instead of matching retired string markup.
- Python 3.13.18, 51 installed runtime distributions exactly equal to the Docker constraints, excluding pip. All original pins retained. pip check passed. The installed dependency image measured 73,310,284 bytes with docker image inspect, up 13,140,443 bytes (21.84%) from Day 3. Final source was bind-mounted during verification. This measurement describes the available image. No fresh image was built for the documentation and source cleanup.
- Batch 1 attempted a synthetic template trace export under enabled tracing flags. Batch 2 stale mocks allowed unauthorized requests with invalid synthetic keys to reach providers; the providers rejected them. The isolated final runs used loopback or intercepted transports. No live generation or Judge compatibility result exists.
- One synchronous sequence runs inside each lazy, call-scoped model context. The existing two-worker pool owns parallelism. Initialization and teardown recur for every candidate; ownership and cleanup are explicit on failure. No production latency, memory, cost or throughput comparison was measured.
- The Day 3 benchmark remains prepared and unexecuted. A uses the original static prompt, B the improved instructions without NLP context, and C the full NLP-enhanced prompt. The ten briefs, common settings, blind rating procedure and historical templates remain in day-03-benchmark.md. Writing quality is unevaluated.

See [the A-I lessons and request walkthrough](day-04-learning-summary.md) for service contracts, lifecycle, scoring, and the conceptual Day 5 boundary. Git closure awaits approval. Proposed commit: `feat: integrate LangChain writer pipelines with strict response safeguards`.

### Cumulative Git inventory

The following paths are tracked modifications or new files relative to Day 3. The Docker constraints enumerate every runtime distribution and version. Source mounts contain the approved working-tree versions. Temporary browser build assets were removed after the runs. Credential-pattern and whitespace checks covered tracked changes and untracked files.

- `README.md`
- `backend/constraints-docker.txt`
- `backend/core/exceptions.py`
- `backend/core/logging.py`
- `backend/examples/__init__.py`
- `backend/examples/day04_foundation.py`
- `backend/examples/day04_runnables.py`
- `backend/requirements.txt`
- `backend/services/langchain_foundation.py`
- `backend/services/llm_service.py`
- `backend/services/model_response.py`
- `compose.yaml`
- `docs/ARCHITECTURE.md`
- `docs/Decisions.md`
- `docs/Flow.md`
- `docs/PostWave_AI_Master_Roadmap.md`
- `docs/development/day-04-learning-summary.md`
- `docs/development/day-04.md`
- `tests/__init__.py`
- `tests/backend/test_api.py`
- `tests/backend/test_diagnostics.py`
- `tests/backend/test_judge_structured.py`
- `tests/backend/test_langchain_foundation.py`
- `tests/backend/test_langchain_writers.py`
- `tests/backend/test_reliability.py`
- `tests/backend/writer_transport.py`
- `tests/browser/mock_server.py`

## Batch 0 findings and approved boundary

Production remains synchronous FastAPI validation, one custom NLP analysis, typed
Writing Intelligence Profile, dynamic PromptService, two concurrent native provider
calls, discarded local diagnostics, anonymous Judge and deterministic selection.
DraftPrompt is a frozen dataclass containing system/user strings. Gemini uses
google-genai; Groq uses direct HTTPX, not an existing Groq SDK.

This batch adds an unused model foundation and offline examples. Production
LLMService does not import it. Provider migration, LCEL composition and Judge
assessment remain Batches 2, 3 and 4; Batch 5 closes Day 4. Day 5 owns graph execution.

## Actual dependency inventory

The three approved direct additions in backend/requirements.txt are:

| Package | Installed version | Responsibility |
|---|---|---|
| langchain-core | 1.9.0 | Messages, model interface, templates and runnable primitives |
| langchain-google-genai | 4.2.0 | Gemini adapter over existing google-genai |
| langchain-groq | 1.2.1 | Groq adapter over newly added Groq SDK |

The other 16 additions are transitive. All are pinned in backend/constraints-docker.txt:

```text
filetype==1.2.0
groq==1.7.0
httpcore2==2.17.1
httpx2==2.17.1
jsonpatch==1.48
jsonpointer==3.12
langchain-protocol==0.0.22
langsmith==0.16.7
orjson==3.13.0
packaging==26.4
PyYAML==6.0.4
requests-toolbelt==1.0.0
truststore==0.10.5
uuid_utils==0.20.0
xxhash==4.1.0
zstandard==0.25.0
```

There are 51 constrained runtime distributions plus pip 26.2.2 (image tooling),
compared with 32 runtime distributions before. All 51 pins match installed metadata;
no unpinned runtime packages. All original pins are retained, including FastAPI
0.165.0, Pydantic 2.14.4, google-genai 1.75.0 and HTTPX 0.29.0. Python remains
3.13.18 on python:3.13-slim-bookworm. Docker installed compatible Linux wheels;
imports and pip check passed.

Latest Google adapter 4.5.4 examined in Batch 0 requires google-genai >=3.3.0 and
failed resolution against the existing <2 requirement and 1.75.0 pin. Approved
4.2.0 requires google-genai >=1.56,<2 and resolves without changing that SDK.
The three direct packages declare Python >=3.11,<4. A successful install/import
does not prove live model compatibility.

Higher-level langchain is unnecessary for these primitives and introduces LangGraph
in the inspected metadata. langchain, langchain-community, langchain-classic and
langgraph are absent. No external NLP libraries or additional integrations were
added. LangSmith, including separate httpx2/httpcore2 dependencies, is transitive;
its installation does not authorize tracing.

### Measured Docker image impact

Both measurements use `docker image inspect postwave-backend --format '{{.Size}}'`.
These are Docker-reported image sizes, not RSS, unpacked filesystem size or unique
disk space after shared-layer deduplication. Same Dockerfile/base digest retained.

| Snapshot | Bytes | Decimal MB |
|---|---:|---:|
| Day 3 image | 60,169,841 | 60.17 |
| Final Batch 1 image | 73,307,913 | 73.31 |
| Growth | 13,138,072 | 13.14 |

Growth is approximately 21.84%, including source as well as dependencies.
Before image ID: sha256:fad8feecc6c1b068d80e590eb1e05029ec7f020910a88efa1cd52798ed7da5da.
After image ID: sha256:c9ac30980493f89693321a50f8c566f8d6123cc40277e7f130621c3cc972cbe2.

## Implemented foundation

See [actual code](../../backend/services/langchain_foundation.py) and
[line-by-line learning notes](day-04-learning-summary.md).

to_messages copies final strings into SystemMessage and HumanMessage, without
formatting, normalization or serialization. PromptService still owns source,
grounding, explicit preferences, context selection and narrative direction.

configured_model(provider) is a synchronous context manager. Entering with reads
the existing model/key accessors and constructs call-scoped SDK clients. Missing
credentials raise ConfigurationError before allocation; legacy Gemini_API_Key is
preserved. The production Judge and its model accessor are not initialized here.

Both wrappers default temperature to 0.7, unlike the previous native transports'
omission. Two tiny subclasses allow None; Groq additionally removes that key from
prepared parameters instead of sending null. These pinned implementation hooks
need review when upgrading adapters.

| Setting | Gemini foundation | Groq foundation |
|---|---|---|
| Model | settings.model_for("gemini") | settings.model_for("groq") |
| Observed writer | gemini-2.5-flash | openai/gpt-oss-120b |
| Temperature | None; SDK omission | Removed from parameters |
| Token cap | max_output_tokens=4096 | model_kwargs max_completion_tokens=4096 |
| Timeout | 35 seconds → SDK config 35,000 ms | httpx.Timeout(35, connect=10), seconds |
| Retry setting | max_retries=1 → SDK attempts=1 | max_retries=0 → initial attempt only |

Google maps max_retries directly to HttpRetryOptions(attempts=...), so the numeric
settings intentionally differ. No runnable/application retry layer is added.
Groq model_kwargs retains the native max_completion_tokens field instead of
switching to max_tokens. The 4096-token generation cap and existing 12,000-character
output safeguard serve different purposes. LLMService._text is untouched.

### Lifecycle

Google's wrapper creates a google-genai Client with sync and async resources.
Client.close() only closes sync resources. The foundation registers both close()
and client.aio.aclose(). ChatGroq normally constructs Groq and AsyncGroq during
validation; the foundation owns both SDK objects and supplies completion resources
so the wrapper does not allocate additional unowned clients.

ExitStack releases both resource types in reverse order on success and exceptions.
Async close methods run through asyncio.run. Entering the factory on an active
event-loop thread is rejected before allocation. This is deliberately sync-only;
ainvoke needs a future async lifecycle. Never retain the model after context exit.
No global mutable client state or eager startup allocation is introduced.
Construction/cleanup passed networking guards using synthetic credentials.

### Tracing and privacy

local_execution uses tracing_context(enabled=False), temporarily clears the
inherited LangChain v2 tracer context variable, and restores both on exit. It does
not mutate process-wide environment. The offline template example also uses it:
template.invoke is a runnable and can inherit tracing even without a model call.

Compose explicitly sets LANGSMITH_TRACING, LANGCHAIN_TRACING_V2, LANGCHAIN_TRACING
and LANGCHAIN_HANDLER to false. Outside Compose, enabled legacy TRACING/HANDLER
flags are rejected with ConfigurationError before allocation; pinned core otherwise
raises its obsolete-v1-tracer error. Modern tracing flags and ambient contexts are
overridden locally. Custom caller-supplied external callbacks are outside this API.

An initial regression run exposed an attempted export of a synthetic template trace
under deliberately enabled test flags. No user brief, emotional profile or generated
draft was involved. The example was enclosed in local_execution. The final suite
verifies no automatic external tracer is created during synthetic invocation.

## Offline examples and verification

```powershell
docker compose build backend
docker compose up -d --no-deps --wait backend
docker compose exec -T backend python -m backend.examples.day04_foundation
docker compose exec -T backend python -m unittest discover -s tests -t . -p "test_*.py"
docker compose exec -T backend python -m pip check
docker compose exec -T frontend npm test
docker compose exec -T frontend npm run build
```

Actual results:

- 68 backend checks passed: 57 existing plus 11 foundation checks.
- Seven frontend checks and Vite production build passed. Existing Browserslist
  data-age advisory remains; no unrelated dependency update performed.
- Approved imports, all 51 runtime pins and absence of forbidden packages verified.
- pip check: no broken requirements.
- Both Compose services healthy; frontend proxy /api/ returned HTTP 200 and backend
  process-health response. The frontend container was not recreated.
- Offline examples completed without provider invocation.
- Exact roles/content, JSON/braces/Markdown/code/Unicode, configured models, legacy
  credentials, missing keys, prepared request settings, tracing overrides and
  success/error cleanup verified.

Browser suites were not rerun: no frontend source, API contract or production
provider path changed. No live compatibility, account access, safety/finish behavior,
reasoning extraction or writing quality is established. Production-source comparison
confirms native LLMService, ComparisonService, PromptService, NLP, diagnostics,
Judge and schemas match the starting commit.

## Changed files and next approval

Changed: backend/requirements.txt, backend/constraints-docker.txt, compose.yaml,
docs/ARCHITECTURE.md, docs/Decisions.md, docs/Flow.md,
docs/PostWave_AI_Master_Roadmap.md. Created: backend/services/langchain_foundation.py,
backend/examples/__init__.py, backend/examples/day04_foundation.py,
tests/backend/test_langchain_foundation.py, this report and day-04-learning-summary.md.

Batch 2 must verify actual outbound payloads at a local transport boundary,
completion reasons, reasoning/nontext exclusion, error normalization, usage,
partial recovery and Judge preservation before changing production. Prepared
request checks here do not establish complete wire-level equivalence. Batch 3
will add useful LCEL; Batch 4 assesses native Judge JSON schema; Batch 5 closes.
Future graph nodes can reuse independent stages; no graph state/execution is added.

## Sources

- [Messages](https://docs.langchain.com/oss/python/langchain/messages)
- [Models](https://docs.langchain.com/oss/python/langchain/models)
- [Google adapter 4.2.0 source](https://github.com/langchain-ai/langchain-google/blob/libs/genai/v4.2.0/libs/genai/langchain_google_genai/chat_models.py)
- [Google metadata](https://pypi.org/pypi/langchain-google-genai/4.2.0/json)
- [Core metadata](https://pypi.org/pypi/langchain-core/1.9.0/json)
- [Groq adapter metadata](https://pypi.org/pypi/langchain-groq/1.2.1/json)

Lifecycle/configuration findings were checked against installed pinned source in
Docker, rather than assuming latest documentation matches it.

## Batch 2 — production writer migration

Batch 1 was approved with its changes still uncommitted on the Day 4 branch. Those
changes were preserved. No dependencies, pins, Compose configuration, frontend,
NLP, prompt philosophy, benchmark definitions or response schemas changed in Batch 2.

### Before and after

Before: generate_gemini used google-genai for both writer and schema-based Judge;
generate_groq constructed an HTTPX client and posted chat-completion JSON.

Now: generate_gemini without schema and generate_groq call _generate_writer.
It constructs messages, enters configured_model, invokes the selected chat model,
extracts supported final text and calls the original LLMService._text validator.
Schema-bearing Gemini calls still execute the original native SDK Judge logic.
ScoreService, its rubric, weighted formula, ID validation, tie-breaks and manual
review logic are unchanged. The unused native Groq writer implementation was removed.

```text
ComparisonService's existing two workers (copied request context)
  Gemini writer → configured_model(gemini) → ChatGoogleGenerativeAI.invoke
  Groq writer   → configured_model(groq)   → ChatGroq.invoke
  each: AIMessage → finish/content inspection → existing _text → candidate
  successful candidates → existing diagnostics → native Gemini Judge → response
```

Source analysis still runs once and prompts are built before worker submission.
No extra pools, asynchronous orchestration, fallback requests, LCEL or graph exist.
The factory accepts the model ID already selected by ComparisonService so request
configuration and candidate metadata use the same snapshot.

### Outbound configuration, inspected after SDK serialization

HTTP-boundary fixtures exercised actual invoke, both adapters and both SDKs up to
HTTPTransport.handle_request. This checks built bodies and timeout extensions,
not just constructor arguments. No network transport is used by these fixtures.

| Parameter | Previous native request | Current serialized request |
|---|---|---|
| Gemini model | configured URL model | same configured URL model |
| Gemini roles | system_instruction + user contents | systemInstruction + user contents, exact strings |
| Gemini cap | max_output_tokens 4096 | maxOutputTokens 4096 |
| Gemini temperature | omitted | omitted |
| Gemini timeout | 35000 ms SDK setting | 35 seconds at HTTPX boundary |
| Gemini attempts | 1 | 1; representative failures make one HTTP attempt |
| Groq model/messages | configured model + system/user | same configured model and exact messages |
| Groq cap | max_completion_tokens 4096 | same field and value |
| Groq temperature | omitted | omitted |
| Groq timeout | 35 seconds, connect 10 | same read/write/pool/connect values |
| Groq retries | no retry loop | SDK max_retries=0; one observed attempt |
| Groq endpoint | fixed api.groq.com | explicitly same endpoint; new SDK base-URL environment override ignored |
| Reasoning controls/tools | omitted | omitted |
| Groq service tier | omitted | omitted after removing wrapper's on_demand default |

Remaining harmless serialization differences: Google explicitly sends candidateCount=1
and safetySettings=[]; Groq explicitly sends n=1 and stream=false. These request one
nonstreaming result and no custom safety settings, rather than relying on omitted
defaults. SDK headers/user agents differ. No new reasoning or tool settings are sent.

The Groq adapter's None-valued optional defaults are removed before SDK submission.
Its service_tier field is optional with None in the PostWave subclass, retaining
provider-side tier selection. Both temperature corrections from Batch 1 remain.

### Response handling and narrowly required adapter corrections

final_text in model_response.py requires a complete AIMessage (not a streaming
chunk), exact STOP for Google or stop for Groq, and no valid/invalid tool calls,
function-call result or executed-tool metadata. Plain strings and ordered string/
text blocks are supported. Explicit thinking/reasoning blocks are discarded.
Other nontext/unknown/malformed blocks are rejected. Inline think/analysis markers
are rejected rather than attempting to repair a reasoning transcript. A legitimate
post quoting such markers can therefore require retrying with a different brief;
there is no automatic regeneration.

Google adapter 4.2.0 strips trailing newlines from every nonstream text part. Two
parts "First.\\n\\n" and "Second." would otherwise collapse into "First.Second.".
The existing subclass now overrides the model's _generate hook to use the pinned
request builder and result converter, then restore exact original text/thinking
blocks. Unknown nontext parts stay unsupported. It does not patch framework globals.
This also preserves reported numeric usage before the adapter fills missing fields
with zeros. These version-bound helpers need explicit upgrade review.

Groq keeps its separate reasoning field in additional_kwargs.reasoning_content;
the application never reads that field into a post. Its result-conversion hook
rejects missing/empty choices or missing message objects before LangChain would
raise an unrelated indexing error. Other programming errors are not blanket-caught.

_text still rejects empty/whitespace output and values longer than 12000 characters
before stripping. This application limit is separate from the provider's 4096-token
cap and completion status. Pydantic still validates the candidate/response envelope.

### Errors, cleanup and usage

error_category recognizes Groq API timeout/connection/status/response-validation
errors and follows Google's known wrapper cause when it contains a native APIError.
It retains existing authentication, authorization, rate-limit, timeout, network,
HTTP/server, malformed-response and missing-configuration categories. Arbitrary
RuntimeError causes remain unexpected_internal_failure. No exception messages are
added to logs or client responses. ComparisonService's existing sanitized fallback
and recovery behavior remains unchanged.

The owned model context includes invocation, extraction and _text validation. Both
sync/async resources close on success, timeout, empty/oversized output and exceptions.
Native synchronous workers are compatible with the factory's event-loop restriction.
No global clients or lifecycle redesign were added. Local synthetic durations are
not production latency benchmarks; no live performance claim is made.

writer_response_accepted/rejected events add allowlisted integer input_tokens,
output_tokens and total_tokens when reported. Existing provider-generation events
retain request ID, provider, fingerprinted model, duration and failure outcome.
Response-event duration includes construction/invocation/extraction; the outer
provider duration also includes cleanup. No public response fields were added.

Google input/total counts come from original SDK usage; output combines reported
candidate tokens and reported thought tokens when present. Missing fields are
absent, not invented zeros. Groq uses original token_usage fields rather than the
adapter's synthetic zeroes or summed total. A reported zero is retained. Reasoning
accounting is provider-specific and these counts are not final-post character counts
or a cost estimate. Raw usage/response dictionaries are never logged.

### Tracing and payload-free logs

The complete invocation/extraction lifetime stays inside local_execution. It
overrides environment/ambient tracing and clears/restores the v2 tracer context.
invoke also receives config={"callbacks": []}, excluding callbacks inherited from
an outer runnable. No shared environment mutation is used. Obsolete enabled v1
flags fail closed as in Batch 1. Synthetic tests cover modern inherited flags,
ambient tracing and callbacks on success/failure; export entry points are forbidden.

Google's empty-response warning can include raw prompt feedback. SDK debug loggers
can include payloads. configure_logging now routes the Google/Groq adapter and SDK
HTTP namespaces to a NullHandler without propagation. PostWave's safe operation and
response events remain the diagnostics. No external callback, tracing service or
telemetry integration was added. Native Judge execution uses no LangChain invocation.

### Verification and incident record

Final Docker verification: 84 backend checks passed (68 prior checks retained,
16 new writer checks), seven frontend checks passed and production build passed.
Existing Browserslist age advisory remains. New checks cover exact serialized
source/messages/settings, reasoning/paragraph preservation, completion rejection,
size/empty safeguards, reported usage, resource cleanup, one attempt on HTTP
400/401/403/429/503 and timeout/network errors, real writer concurrency, one source
analysis, worker request context, partial recovery, native Judge/manual review and
tracing isolation. Manual review made one synthetic schema-bearing native request
while the LangChain factory was configured to fail if used.

During the first full regression run, old tests mocked native client entry points
that no longer intercepted the migrated writers. Synthetic invalid keys reached
provider endpoints and were rejected; no completion succeeded and no valid project
credentials were used by those paths. This violated the no-live-request boundary.
Those tests were migrated to intercepted HTTP fixtures. tests/__init__.py now blocks
external HTTP destinations, DNS and socket connections before transmission, even
if a fixture is stale; loopback remains available for the existing browser server.
Final verification is offline. This incident is not live compatibility evidence.

The final guard is itself verified: an unmocked external HTTP destination and
external DNS lookup fail locally, while intercepted SDK fixtures still work.
The SDK's new GROQ_BASE_URL environment option is explicitly ignored by owned
clients to preserve the native fixed endpoint; a synthetic override test verifies it.
Backend rebuild, pip check, healthy backend/frontend and local proxy HTTP 200 passed.
All 51 runtime pins remain matched; no additional distributions were introduced.

Changed in Batch 2: langchain_foundation.py, llm_service.py, new model_response.py,
core/exceptions.py, core/logging.py, tests/__init__.py, three existing adapter-test
files, new writer_transport.py and test_langchain_writers.py, this report, learning
notes, ARCHITECTURE.md, Decisions.md, Flow.md and roadmap status. Dependencies and
the native Judge's ScoreService/schema/rubric are unchanged.

Remaining limits: live account/model compatibility unverified; no human quality
benchmark; synchronous-only lifecycle; version-bound adapter correction hooks;
unsupported content fails conservatively; no cost calculation or output regeneration.
Browser suites were not rerun because frontend/API behavior is unchanged. Batch 3
can compose the now-explicit message/model/extraction stages after approval, while
retaining validation, metadata handling and cleanup. No Batch 3 work has begun.

## Batch 3 — compose one writer call

Batch 2 is approved. The current writer constructs and invokes one LCEL sequence inside each configured_model context. Its three stages convert DraftPrompt (or a legacy plain string) to messages, execute the owned chat model, and accept an AIMessage as validated text. The last stage reads token metadata before extracting text and retains accepted/rejected events and the existing exception categories. The synchronous worker owns construction, invocation and cleanup. The chain cannot escape with a closed client. ComparisonService still runs the two writers concurrently and the Gemini Judge uses the native SDK.

The Batch 3 diff changes the writer method, adds backend/examples/day04_runnables.py, and updates this report, the learning summary and architecture overview. No package, API or frontend changes. Batch 4 awaits approval.

Verification used the local images with Docker --pull=never --network none and read-only source mounts. Backend discovery imported tests/__init__.py before executing provider checks. That guard rejects external HTTP destinations, socket connections and DNS lookups. Intercepted SDK requests exercise serialization and response handling. The Python hooks apply within their process. Docker network isolation also covers subprocesses and leaves existing Compose networking in place. No live provider requests were made.

All 84 backend checks passed, including outbound parity, one-attempt failures, inherited tracing/callback isolation, both providers in parallel, request IDs, reported usage, cleanup and native manual review. All seven frontend checks passed. Vite's default config loader attempted to write a temporary file on a read-only mount. The build passed with --configLoader runner and output in /tmp. All 51 runtime pins matched and pip check passed. Live compatibility and writing quality remain unevaluated.

## Batch 4 — Judge assessment

Batch 3 approved. Batch 4 selected Option C, retaining the native Gemini Judge. The production change records available numeric usage on receipt, including when later validation rejects the evaluation. Existing operation events record the request ID, duration, fingerprinted model and final outcome.

| Option | Finding from the pinned implementation |
|---|---|
| A. with_structured_output | Version 4.2.0 accepts Pydantic classes, TypedDict and schema dictionaries for json_schema. It binds application/json and the schema to the model. Its include_raw pipeline invokes a parser before returning the envelope. The parser fallback captures errors locally. A complete-looking synthetic JSON document with MAX_TOKENS produced a parsed JudgeOutput. PostWave needs to enforce its serialized size bound before any JSON parser runs. |
| B. Explicit JSON binding and downstream parsing | Technically possible using model.bind and inspecting the AIMessage first. It would require a Judge-specific extraction boundary and ownership of adapter behavior for a single Google operation that already accepts the exact schema. Writer final_text and its 12,000-character limit are inappropriate here. |
| C. Native Gemini SDK | Direct access to candidates, finish reason and serialized text lets PostWave apply its existing ordering. Comparison and edited-draft review already share this path. |

The intercepted LangChain and native requests had identical user contents, nested responseJsonSchema, responseMimeType and maxOutputTokens. The adapter explicitly requests one candidate and empty safety settings. Native settings use the existing Judge accessor (observed default gemini-2.5-flash), omit temperature, cap output at 4096 tokens, set a 35000 ms timeout and one SDK attempt. No parser repair call occurs. Offline serialization covers nested score objects, arrays, bounds and forbidden extra properties. Provider-side acceptance of the full schema is unverified.

ScoreService builds a single prompt containing the unchanged rubric, original source, style, audience and anonymous IDs/text. Comparison assigns draft-a and draft-b in stable writer order. Manual review submits only edited-draft and the current text. Native client creation is lazy and synchronous, with the SDK context exiting even on request failure. Parsing and relationship validation occur after this context exits. Existing SDK sync-context ownership is retained. The Judge executes no LangChain runnables or tracing callbacks.

STOP is required before _judge_text checks nonempty text, the 401056-character serialized limit and whole-document JSON syntax. JudgeOutput then enforces strict integer scores and bounded feedback. PostWave checks exact candidate ID coverage and computes the weighted score locally. Judge failure leaves the first available draft selected for editing, with null scores and no recommendation. Manual review performs one Judge request and preserves the submitted text.

Synthetic offline examples and executable assertions are in tests/backend/test_judge_structured.py. Run python -m tests.backend.test_judge_structured inside the isolated backend container. The fixture intercepts SDK HTTP before transmission, deliberately enables inherited tracing flags and forbids external trace creation. Docker --network none and the Python test guard cover discovery and the probe. All 87 backend checks and seven frontend checks passed. pip check passed and all 51 pins matched. No live requests. Batch 5 awaits approval.

Batch 4 files: backend/services/llm_service.py, tests/backend/test_judge_structured.py, docs/development/day-04.md, docs/development/day-04-learning-summary.md and docs/ARCHITECTURE.md.
