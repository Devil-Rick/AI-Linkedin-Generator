# Day 6 implementation record

## Batch 0 decision and baseline

December 16, 2026. Design only. HEAD 4be541d on feature/day-04-langchain-integration. Day 5 changes are in the working tree. Review the Day 5 backend, tests, frozen inputs, reports and Day 5 documentation as one commit scope. Review mixed README and roadmap hunks individually. Keep frontend styling, Day 6 documents and the Day 6 roadmap link outside that commit. Review the private attempt log and operator key individually before selecting any benchmark artifacts for Git. Commit scope and creation of the Day 6 branch await approval.

## Production path

The synchronous FastAPI generate route accepts PostRequest, which carries learning_text, style and audience. ComparisonService.generate calls analyze_text once. EvidenceIntegrityError and Pydantic ValidationError record a sanitized evidence defect and pass None to PromptService.build_prompts. Unexpected exceptions propagate. Prompt construction returns two DraftPrompt objects.

Two workers receive independent copy_context snapshots. Middleware owns the request ID, logging scope and response header. Workers call synchronous LCEL with call-scoped SDK clients. Gemini defaults to gemini-2.5-flash and Groq to openai/gpt-oss-120b. Gemini specifies 35 seconds and wrapper max_retries=1. Groq specifies 35 seconds, a 10-second connect timeout and zero retries. Both retain a 4096-token output cap. Completion and content guards run before Candidate construction. The coordinator collects draft-a then draft-b regardless of arrival time.

With any success, review_candidates calls ScoreService.review once. It sends source, preferences and anonymous candidate IDs/text to native Gemini. The Judge defaults to the configured Gemini model, has a 35-second timeout and one SDK attempt. STOP, bounded whole JSON, strict schema and exact ID coverage precede ranking. Weighted overall score, grounding, then original order decide ties. One success receives a review and a comparison warning. Judge failure leaves the first available draft editable with no recommendation. Zero successes raise ConfigurationError (both unconfigured, HTTP 503) or GenerationError (otherwise, HTTP 502). The separate review route supplies edited-draft to the shared review service.

## Proposed workflow

START → prepare → Gemini and Groq in parallel → join both → review or fail → END. Use an explicit two-predecessor barrier. Each writer returns one validated success or sanitized failure under its fixed ID. The join reads IDs in canonical order. For one or two successes use the existing shared review function, including its distinct single-candidate warning at the orchestration boundary. For zero successes raise the existing domain error. Keep scoring, raw-provider validation, prompt construction and manual review independently callable.

Use TypedDict for in-memory state. Input is one PostRequest. Keep WritingIntelligenceProfile local to preparation and pass it directly to prompt construction. Keep the two DraftPrompt objects as named fields. The only concurrent field is a mapping from literal draft IDs to Candidate or a typed failure (configuration or generation). Merge disjoint updates into a fresh mapping and reject duplicate IDs. The output field is ComparisonResponse. JudgeOutput can remain local to review. Middleware retains request ID in ContextVar. Clients, exceptions, trace payloads and serialized copies have no consumer in state. Compile once per app process and supply fresh state on every invocation.

## Dependency and concurrency decision

Keep langchain-core 1.9.0, langchain-google-genai 4.2.0 and langchain-groq 1.2.1 pinned. Batch 1 will resolve one direct langgraph pin in a disposable Docker build using existing constraints, inspect transitive changes, pin the additions and run pip check and the offline example. Report conflicts before relaxing any pin. A transitive checkpoint library would not enable persistence. Exact compatibility is unverified.

Prefer native async writer I/O only after parity is demonstrated. The current configured_model rejects a running event loop, registers async cleanup via asyncio.run and owns both Groq clients. Gemini customizes synchronous _generate to preserve text parts, reject unsupported blocks and retain usage provenance. An inherited async path needs equivalent behavior. Share response normalization, use call-scoped async cleanup on the owning loop, propagate cancellation, and keep external tracing disabled around the entire graph. Offload synchronous preparation and native Judge work from an async endpoint. Cancellation can abandon a blocking worker while its SDK timeout still runs. The simpler fallback is graph-scheduled synchronous writer nodes with the current clients. Remove the nested application pool in either design. Async adoption requires synthetic proof of overlapping I/O, propagation of request IDs, provider bounds, response parity and cleanup on failure/cancellation. No throughput claim is implied.

## Files and approval gates

1. Foundation. backend/examples/day06_graph_foundation.py demonstrates typed state, START/END, parallel edges, reducer, conditional routing, compilation, invoke and ainvoke with fake drafts. Change backend/requirements.txt and backend/constraints-docker.txt only after dependency approval.
2. Preparation. Introduce backend/workflows/generation/state.py and nodes.py. Reuse PostRequest, DraftPrompt and existing NLP fallback. Verify one analysis per request including sparse or invalid evidence.
3. Writers. Add independent writer nodes and fan-in in graph.py, preserve LCEL, verify one logical attempt per writer and stable IDs under reversed completion. Touch the model factory only as required by the async decision.
4. Routing. Keep short routing functions in graph.py. Exercise both, one and zero successes, invalid Judge and fallback with synthetic fixtures. Preserve existing review and ranking semantics.
5. Integration. Switch the generate entry point after parity approval. Remove the superseded pool. Run focused regression checks in Docker with networking disabled, including request isolation, manual review and sanitized failures.

Each batch updates this record and the learning summary and stops for approval. Batch 0 performed source and Git inspection only.

## Batch 1 completed for review

Day 5 was committed locally at 53f2fbb. The Day 6 branch starts at that commit. Docker resolved langgraph 1.3.4 against the existing constraints. The five new transitive pins are langgraph-checkpoint 4.4.1, langgraph-prebuilt 1.1.3, langgraph-sdk 0.4.17, meteorjson 3.13.0 and ormsgpack 1.13.1. The example compiles an in-memory graph with default compilation options.

The only runtime dependency edits are in backend/requirements.txt and backend/constraints-docker.txt. The standalone example lives in backend/examples/day06_graph_foundation.py. See the [code walkthrough](day-06-learning-summary.md#batch-1-walkthrough).

Run from the repository root:

```powershell
docker build -f backend/Dockerfile -t postwave-day06-foundation .
docker run --rm --network none postwave-day06-foundation python -m pip check
docker run --rm --network none postwave-day06-foundation python -m backend.examples.day06_graph_foundation
```

The image built successfully. The offline dependency check reported no broken requirements. Both invocation modes returned the same state in all four cases. The two-writer case returned draft-a then draft-b, each single-writer case returned its own ID, and the zero-writer case ended with an empty review list. Verification used deterministic fixtures. Batch 2 awaits review.

## Batch 2 implementation, December 17

Batch 1 approved. GenerationState and its reducer live in backend/workflows/generation/state.py. The prepare node in nodes.py calls prepare_prompts, extracted from ComparisonService.generate. Both paths now use the same analysis, fallback, diagnostics and prompt builder. The active API still calls its existing synchronous coordinator. The only compiled Batch 2 graph lives in backend/examples/day06_preparation.py and ends immediately after preparation.

Verification used the Batch 1 image with current backend and tests mounted read-only and networking disabled. The three new preparation tests and existing Day 5 evidence suite passed (20 tests total). Both demonstration briefs ran. The release brief attributed relief to the teammate and marked the incident unresolved. The onboarding brief retained the qualified time-saving claim in the original source and produced no derived context. The examples exercise prompt construction only. Batch 3 awaits approval.

Reproduce from the repository root in PowerShell:

```powershell
$mounts = @('--mount', "type=bind,source=$PWD/backend,target=/app/backend,readonly", '--mount', "type=bind,source=$PWD/tests,target=/app/tests,readonly")
docker run --rm --network none @mounts postwave-day06-foundation python -m backend.examples.day06_preparation
docker run --rm --network none @mounts postwave-day06-foundation python -m unittest tests.backend.test_day06_preparation tests.backend.test_day05_evidence
```

## Batch 3 parallel writers, December 17

Batch 2 approved. The standalone entry point is await run_writers(request) in backend/workflows/generation/graph.py. It accepts a validated PostRequest and returns ordered writer outcomes. The compiled graph shares topology between invocations. The request, prompts and outcomes are invocation-local. nodes.py assigns Gemini draft-a and Groq draft-b. The FastAPI coordinator continues to own its original executor until the production integration gate.

### Adapter audit and decision

Inspected the installed non-streaming _agenerate methods inside the pinned Batch 1 Docker image. Groq 1.2.1 (LangChain adapter) constructs message dicts, awaits self.async_client.create and calls self._create_chat_result. That last call dispatches to PostWave's Groq validation override. The Google adapter 4.2.0 prepares the request and awaits self.client.aio.models.generate_content. Its final _response_to_result(response) bypasses the extra response processing in PostWave's synchronous _generate override.

| Contract | Evidence and consequence |
|---|---|
| System/human messages, model and generation settings | Both paths have the same upstream DraftPrompt message conversion. Both adapter async methods use their request builders. The existing sync transport tests verify actual serialized content, model and options. Native async wire parity was not exercised. |
| Metadata, reasoning, formatting and usage | Google sync reconstructs original text parts, marks thought and unsupported parts, and retains available numeric usage before adapter defaults. The inherited async conversion omits these corrections. Groq shares result construction. PostWave's common final_text and _text enforce completion, exclude reasoning and reject unsupported or oversized output. |
| Timeouts and attempts | Google writer specifies timeout 35 and wrapper max_retries=1. Groq specifies 35 seconds, 10 seconds to connect and zero SDK retries. The graph configures no retry policy. Offline HTTP fixtures count one request per configured writer, including timeout cases. |
| Request correlation and tracing | run_writers scopes local_execution around the entire graph and supplies empty callbacks. Concurrent graph invocations carried distinct ContextVar IDs through actual synchronous writer transports. |
| Lifecycle | configured_model rejects creation on a running loop. ExitStack owns both sync and async resources and uses asyncio.run for async cleanup on the worker. Native async needs a different owning context, cancellation-safe cleanup and shared Google response normalization. |

Chosen design uses graph-scheduled synchronous nodes. Its cost is a worker occupied throughout each outstanding provider call. Native async could save those workers under concurrent I/O. The verified sync contracts and small two-way fan-out support retaining the current adapters for this batch. Cancellation stops the caller's wait. Started worker calls finish or hit SDK transport timeouts and then close their clients. A transport timeout is not a whole-graph deadline.

Focused network-isolated Docker verification ran tests.backend.test_day06_writers and tests.backend.test_langchain_writers (20 tests). A four-party barrier required both real SDK writers in each of two requests to reach synthetic HTTP simultaneously. Gemini's synthetic response waited for Groq's client cleanup before returning. A separate check cancelled an awaiting task with both transports blocked, then released them and checked all four client handles closed. Additional checks covered partial and total failures, attempt counts, and escaping programming errors. Reuse the Batch 2 Docker mounts with those two unittest module names. Batch 4 awaits approval.

## Batch 4 conditional review and recovery

Batch 3 approved. The standalone run_generation(request) entry point returns ComparisonResponse. The production and manual-review routes keep their existing entry points. The Batch 3 writer-only entry point still stops after the join. Both compiled graphs use the same writer topology.

After the join, graph.py routes two Candidate objects to compare, one to single and zero to failed. Both review paths use final_response in nodes.py. It collects drafts in reducer order, copies candidates before review annotates them, and converts failures to the coordinator's warning text. Shared functions in comparison_service.py supply warnings, the partial-generation diagnostic, the domain failure and the existing response builder.

ScoreService sends anonymous IDs and draft text to the native Gemini Judge. Its transport still requires STOP, bounded complete JSON, Pydantic validation and exact ID coverage. The Judge retains its 35-second timeout and one attempt. Overall score weights grounding twice. Ties use grounding and then candidate order. A Judge failure preserves the first available selection and all editable drafts, with absent scores and recommendation. Two configuration failures raise ConfigurationError (existing API mapping 503). Other all-failed combinations raise GenerationError (502). Unexpected writer defects propagate as in Batch 3.

Verification in Docker with --network none passed nine test methods across tests.backend.test_day06_generation, tests.backend.test_judge_structured and tests.backend.test_day06_writers. The new parity cases compare complete response dumps or domain errors against the synchronous coordinator using synthetic HTTP. Cases include tied scores, a higher-scoring second draft, each writer failing independently, both timing out, missing credentials, Judge timeout, malformed JSON and unknown review ID. Configured writers made two HTTP attempts total per invocation, followed by one Judge attempt only when drafts existed. Both missing credentials produced zero HTTP calls. Batch 5 awaits approval.

## Batch 5 production integration and closure

December 17, 2026. The async /generate-post route awaits run_generation. One compiled graph per backend process owns the production schedule. Input, outcomes and final response belong to each request. Synchronous preparation, writer calls and native Judge evaluation run as graph-scheduled worker functions. No application-level writer pool remains in backend. Manual review uses its existing route and reusable review_candidates function.

The old ComparisonService.generate class and writer-only production graph have been retired. Current regression callers exercise the graph or actual HTTP endpoint. Writer-specific scheduling tests interrupt the production graph after the join. Historical Day 5 performance scripts describe the retired implementation and should be reproduced from the corresponding Day 5 checkout (53f2fbb for the closeout). Their archived measurements are independent of Day 6 performance.

### Day 6 file inventory

- backend/requirements.txt and backend/constraints-docker.txt pin the graph environment. Direct addition is langgraph 1.3.4. Transitive additions are langgraph-checkpoint 4.4.1, langgraph-prebuilt 1.1.3, langgraph-sdk 0.4.17, meteorjson 3.13.0 and ormsgpack 1.13.1. Compilation uses the default in-memory execution configuration.
- backend/workflows/generation/state.py, nodes.py and graph.py define state, the deterministic reducer, scheduled work, conditional edges and the production entry point.
- backend/services/comparison_service.py retains shared preparation, provider instrumentation, review, warning and failure helpers. backend/routes/posts.py integrates async generation.
- backend/examples/day06_graph_foundation.py and day06_preparation.py demonstrate graph mechanics and source-grounded preparation.
- tests/backend/test_day06_preparation.py, test_day06_writers.py and test_day06_generation.py cover preparation, scheduling, recovery and the actual API. The existing test_api.py, test_day05_batch3.py, test_day05_evidence.py, test_langchain_writers.py, test_reliability.py and test_writing_quality.py now target the current entry point or provide typed transport failure fixtures.
- README.md, docs/ARCHITECTURE.md, docs/PostWave_AI_Master_Roadmap.md and both Day 6 development documents record the lifecycle, scope and decisions.

### Closure evidence

The consolidated unittest discovery pass reported 130 tests, OK, with Docker networking disabled. The route scenarios observed a single awaited invocation of the compiled graph, checked response selection and failure statuses, and counted synthetic SDK HTTP calls. Request-correlation tests overlapped two actual API requests and observed separate IDs in their workers and Judge.

The existing integrated-browser.mjs passed in Chromium against Studio, Vite and the real FastAPI app with synthetic provider methods. All three containers shared only the loopback network of a --network none container. The check generated two candidates, verified the request-ID response header and selected draft, edited text, requested manual review, and exercised partial generation and unavailable Judge UI states. The two disposable servers were stopped. The verification image was built with the repository's existing Playwright Dockerfile.

### Limitations and handoff

Calls in progress occupy synchronous workers until SDK completion or timeout. Client-side cancellation can stop waiting before worker cleanup finishes. The synthetic checks establish control-flow and contract behavior; live provider compatibility, writing quality and production capacity remain unmeasured in this milestone.

Proposed commit message: `feat: orchestrate PostWave generation with LangGraph`.

Day 7 in the master roadmap covers bounded refinement and originality-aware improvement, including explicit stopping rules, preservation of the best valid draft and a ceiling of two automatic revisions. This is future scope pending approval. Day 6 ends at the closure review, with the working tree uncommitted.
