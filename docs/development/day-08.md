# Day 8 - Batch 0 audit

Day 7 committed at 308331c. The current graph prepares prompts, runs parallel synchronous writers draft-a and draft-b, joins outcomes and routes to compare, single or failed. Preserve the JSON route and add POST /generate-post/stream with one execution of the same graph. Project safe custom milestones, sequence at one consumer and validate the final comparison. Abort the stream on cancellation and guard Studio updates by revision. In-flight provider calls can continue.

Batches: offline checkpoint example, typed workflow events, FastAPI SSE, Studio reader, lifecycle and Docker regression. No new dependencies proposed. Preserve the three existing CSS changes. Proposed commit: feat: stream generation progress in Studio.

## Batch 1 completed

Added [the standalone fixture](../../backend/examples/day08_approval.py) and updated both Day 8 records. One isolated Docker execution exited 0. A accepted, B remained paused until independently rejected, both histories were retrieved, and replaying A's accept checkpoint left one accepted revision. See the [learning summary](day-08-learning-summary.md#batch-1---editorial-approval) for the command, transcript and walkthrough. The saver and simulated write store last only for this example process. Proposed commit: feat: demonstrate checkpointed editorial approval offline. Batch 2 awaits approval.

## Batch 2 - production generation milestones

The JSON entry point still awaits ainvoke on the same compiled graph. The new internal stream_generation iterator runs that graph once with astream. No HTTP transport is exposed in this batch.

| Changed file | Responsibility |
|---|---|
| backend/workflows/generation/events.py | Discriminated public event schema. Only Completed accepts a comparison. |
| backend/workflows/generation/nodes.py | Emit at preparation, writer and shared final evaluation boundaries. |
| backend/workflows/generation/graph.py | Consume custom events, correlate and sequence them, select a single terminal outcome. |
| backend/services/comparison_service.py | Recover classified Judge failures. Let unexpected defects propagate, including exceptions during local ranking. |
| tests/backend/test_api.py | Represent Judge outage with a timeout. Unexpected RuntimeError now signals an internal failure. |
| tests/backend/test_day08_events.py | Two concurrent requests with opposite writer order, transport call budgets, sanitized failures, schema rejection and terminal outcomes. |
| Both Day 8 documents | Record implementation and learning notes. |

Observed in network-isolated Docker: 26 focused cases passed. In each overlapping run the consumer released the slow writer only after receiving the fast writer's completion. Each successful two-writer request used two writer attempts and one Judge attempt. The single-writer recovery fixture used three calls including a failed Judge attempt; the zero-draft fixture used two and skipped evaluation. The existing JSON route retained its success, 502 and 503 behavior for supported outcomes. Cancellation and HTTP delivery belong to later batches.

Proposed commit: feat: emit typed generation workflow progress. Batch 3 awaits approval.

## Batch 3 - HTTP delivery

POST /generate-post/stream validates the same PostRequest as the JSON route. backend/routes/posts.py serializes the Batch 2 events as UTF-8 SSE and explicitly closes the body iterator on send termination. backend/workflows/generation/graph.py now owns and closes its nested astream iterator. Existing correlation middleware supplies X-Request-ID. The route has no replay, reconnect loop or heartbeat. Studio integration awaits Batch 4.

tests/backend/test_day08_stream_http.py starts Uvicorn and uses an HTTP client over TCP. For the proxy check the frontend container had network none, the backend shared its loopback namespace, and Vite loaded the working-tree config with BACKEND_PROXY_TARGET=http://127.0.0.1:8000. This uses the same /api rewrite as Compose without host port publication or external connectivity. The writer completion crossed Vite before the second writer could finish. No proxy change was needed.

Five focused tests passed (three real HTTP scenarios and two existing JSON parity tests with multiple fixture cases). Verified headers, frame boundaries, literal Unicode, embedded quotes and newline, partial recovery, unavailable Judge, two concurrent failed runs with distinct IDs, JSON 422 validation, JSON 502/503 compatibility and existing attempt budgets. Closing the HTTP client reached iterator cleanup while worker fixtures remained blocked. Real provider cancellation and billing are outside this proof.

Files also updated: this record and day-08-learning-summary.md. Proposed commit: feat: expose generation progress over POST SSE.

## Batch 4 - Studio generation progress

Studio now submits one POST to /api/generate-post/stream. api.js owns byte decoding, event validation and terminal comparison validation. App.jsx owns the active controller and operation revision. WorkflowProgress.jsx and its scoped stylesheet render the stage and independent writer labels. Manual review and refinement retain their separate JSON calls. Internal navigation keeps the existing mounted Studio session. Duplicate submits are ignored. Stop waiting or reset invalidates ownership before abort. Superseded callbacks cannot clear busy state or change the draft.

The focused Docker run passed nine frontend cases. tests/browser/day08-stream.mjs drove Chromium through Vite into the actual FastAPI endpoint. tests/browser/day08_fixture.py replaced provider execution at the service boundary and held a chosen writer until explicit release. Verified both finish orders, partial recovery, unavailable Judge, terminal failure, stop/reset, an old rejection during a newer run, generation, refinement acceptance and manual review. The browser, Vite and fixture backend shared an isolated network namespace with only loopback connectivity.

| Theme | Desktop 1440 x 960 | Mobile 390 x 844 |
|---|---|---|
| Midnight Steel | [Desktop](day-08-screenshots/midnight-steel-desktop.png) | [Mobile](day-08-screenshots/midnight-steel-mobile.png) |
| Warm Obsidian | [Desktop](day-08-screenshots/warm-obsidian-desktop.png) | [Mobile](day-08-screenshots/warm-obsidian-mobile.png) |

The Day 8 learning summary explains the reader and ownership checks. DESIGN.md adds only the progress interaction rule. The existing three locally edited stylesheets were preserved. Proposed commit: feat: show live generation progress in Studio. Batch 5 awaits approval.

## Batch 5 - closure

Reviewed the complete path from Studio's ownership guard through fetch, FastAPI, LangGraph, typed projection, SSE framing and the incremental reader to the accepted comparison. No replay or automatic retry path was found. Progress events cannot write editor text. On a connected completed run the graph emits one terminal event; Studio accepts a successful comparison only after clean EOF. Aborted runs can end without a terminal event. The JSON route remains available with the established failure mappings.

**Confirmed cleanup.** An unterminated frame could grow until timeout. The client now limits each complete frame and unfinished remainder to 1,048,576 UTF-16 code units, allowing room for the two bounded drafts, repeated selected text, reviews and JSON escaping. Oversize input cancels the reader through its existing finally block. A focused regression exercises overflow with the connection still open.

**Final offline evidence.** In Docker with network isolation, 9 backend tests passed across test_day06_generation, test_day08_events and test_day08_stream_http. They cover JSON compatibility, overlapping writers and request isolation, call budgets, live socket delivery, cleanup, partial recovery and terminal errors. Ten frontend tests passed across api.test.js and day08-stream.test.js. One Chromium desktop smoke scenario passed through Vite and FastAPI with fixture providers, covering actual progress before sibling release, refinement, manual review, unavailable Judge, partial and terminal failure, editor preservation, reset, cancellation and a late stale rejection during a new run. Batch 4 supplies both themes, mobile layouts and both orders; the closure smoke does not generate screenshots.

**Limits.** Checkpointing remains an offline learning example. SSE streams workflow progress rather than generated tokens. It improves perceived responsiveness without reducing model execution time. A browser disconnect closes asynchronous iterators; an in-flight synchronous provider call can continue and incur charges. Evidence is synthetic, with no live provider or performance claim.

**Proposed commit scope** (paths relative to the repository root):

- Backend: backend/examples/day08_approval.py, backend/routes/posts.py, backend/services/comparison_service.py, backend/workflows/generation/{events,graph,nodes}.py.
- Studio: frontend/src/App.jsx, frontend/src/lib/api.js, frontend/src/components/studio/WorkflowProgress.jsx and workflow-progress.css in that directory.
- Verification: tests/backend/{test_api,test_day08_events,test_day08_stream_http}.py, tests/frontend/day08-stream.test.js, tests/browser/day08-stream.mjs and tests/browser/day08_fixture.py.
- Documentation: README.md, docs/{ARCHITECTURE,DESIGN,PostWave_AI_Master_Roadmap}.md and docs/development/{day-08,day-08-learning-summary}.md.

Keep generated screenshots as local review evidence. Exclude them, temporary artifacts and unrelated app.css, editorial.css and shell.css edits from the proposed commit. No staging or commit performed.

**Proposed commit:** `feat: stream generation progress in Studio and demonstrate checkpointed approval`

**Next roadmap item:** Day 9 covers persistent draft history using SQLAlchemy models, sessions, repositories and relationships; local SQLite and Alembic migrations; users, profiles, drafts and generations; draft CRUD and Content Library integration. Day 9 has not started.
