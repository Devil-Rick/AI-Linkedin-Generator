# Day 12 — Context-aware generation

**Day 12 closed · DEVELOPMENT PAUSED — DAYS 1–12 LEARNING AND ARCHITECTURE REVIEW**

The [final report](#batch-5-consolidated-verification), [application diagram](../ARCHITECTURE.md#day-12-application-map), [visual review](#final-visual-review), [complete inventory](#commit-scope) and [study plan](../learning/days-01-12-review-guide.md) describe the current result. Earlier batches below are chronological records. Their pending decisions and commands describe each checkpoint. Batch 5 supersedes them.

## Batch 0 · Approved boundary

Day 11 closed at `14f2ecb`. The generation route resolves Brand DNA. In the existing prepare node, `prepare_writing` analyzes the source once and selects applicable preferences before rendering two prompts. Eventually select knowledge there, share one evidence snapshot with both writers and the native Judge, and keep personal claims anchored to the brief. Keep reference IDs and hashes in comparison metadata, without copying deleted passages into history. No new graph node or historical writing search. These integration decisions remain future work.

## Batch 1 · Independent selection only

- [knowledge_context.py](../../backend/services/knowledge_context.py) builds a bounded query, selects complete passages, measures a proposed evidence representation and returns a status. Synchronous worker API. No generation caller yet.
- [knowledge.py](../../backend/services/knowledge.py) shares validation, contract preflight, one process-owned embedding and existing exact pgvector SQL through `search_candidates`. Standalone `search` still raises on any incompatible version and returns its existing list on success. Selection excludes incompatible versions via the existing SQL predicates and reports exclusions. An incompatible-only scope is unavailable.
- [test_knowledge_context.py](../../tests/backend/test_knowledge_context.py) contains focused checks and the synthetic offline demonstration. [Learning guide](day-12-learning-summary.md) explains the selector.

Disabled and explicit [] skip tokenization and retrieval. None allows all documents. A scope with no matching documents is empty. A safe query with no qualifying passage is no_relevant_context. Applied means selected for use, not sent to a provider. No safe query, incompatible-only scope, model or database failure returns unavailable. Invalid caller configuration raises validation errors. The selector neither retries nor logs source data.

## Offline evidence

Five synthetic Day 11 notes and one overlapping variant. One ranked retrieval per brief, then three local passes over the same results. A = FastAPI, T = Transactions, W = Workflow. Table shows survivors after overlap and budget checks. Times are individual warm selector calls in milliseconds at 0.40, including query construction, database access, embedding and packing. Excludes source analysis, indexing, model startup, threshold replay and generation. Timing includes test instrumentation.

| Brief | Best score | 0.30 | 0.35 | 0.40 | ms | Evidence WordPieces / chars at 0.40 |
|---|---:|---|---|---|---:|---|
| Learning concurrent HTTP calls | 0.91753 | A, T | A | A | 10.03 | 74 / 201 |
| Unresolved PostgreSQL waits | 0.91430 | T, A | T | T | 8.81 | 60 / 161 |
| Day 11 lock paraphrase | 0.31584 | T | — | — | 7.11 | 0 / 0 |
| Long LangGraph brief | 0.74598 | W | W | W | 27.99 | 56 / 166 |
| Commercial lease | 0.08178 | — | — | — | 8.31 | 0 / 0 |
| Overlapping network notes | 0.54137 | A | A | A | 6.47 | 74 / 201 |

The empty database returned empty before indexing. Overlap removed Parallel (0.53330), which repeated the HTTP example and added “Both returned JSON.” The long input used repeated background plus a final attributed qualification. Its 1,461 characters became 973 characters and 178 sequence tokens. See the guide for passages.

**Recommendation for review.** Keep 0.40 as the initial configured default. If no passage qualifies, consider allowing only the best candidate at 0.30 or above from the same six. This would recover the lock paraphrase without adding the unrelated 0.33215 transaction and 0.34989 API matches to strong results. That fallback is a proposal only. For a single recall-oriented threshold use 0.30. No evidence here separates 0.35 from 0.40. Six examples cannot establish general relevance or writing quality.

## Verification and reproduction

Seven tests passed on Docker with network disabled. Checked one search and embedding per populated case, zero checked-out pool connections during query inference, empty/disabled scopes, model failure, strict and mixed revisions, selection scope, exact sequence limits, duplication and cumulative metadata budgets. No live providers, application database access, new migration or frontend work. The fixture used the existing schema on temporary storage and was stopped. Normal services remained running.

Run from the repository root in PowerShell with the existing Day 11 images and model volume. Use a fresh fixture name and unused socket volume. The test expects an empty fixture. Wait for the final PostgreSQL startup before running the existing schema setup.

```powershell
docker run --pull never --rm -d --name pw12b1-db --network none -e POSTGRES_USER=postwave -e POSTGRES_DB=pw12b1 -e POSTGRES_HOST_AUTH_METHOD=trust -v pw12b1_socket:/var/run/postgresql --tmpfs /var/lib/postgresql/data postwave-pgvector:16.15-0.8.2 postgres -c listen_addresses=
docker exec -u postgres pw12b1-db pg_isready -U postwave -d pw12b1
docker run --pull never --rm --network none --cpus 2 --memory 1g -e OPENBLAS_NUM_THREADS=1 -e TOKENIZERS_PARALLELISM=false -v postwave_minilm_1110a243:/models/minilm:ro --read-only --tmpfs /tmp:size=16m,noexec -v "${PWD}/backend:/app/backend:ro" -v pw12b1_socket:/var/run/postgresql:ro -e POSTGRES_HOST=/var/run/postgresql -e POSTGRES_PASSWORD=socket-only -v "${PWD}/tests:/app/tests:ro" -e POSTGRES_DB=pw12b1 -e POSTWAVE_LOCAL_DRAFTS=1 postwave-day11-embed python -m alembic -c backend/alembic.ini upgrade head
docker run --pull never --rm --network none --cpus 2 --memory 1g -e OPENBLAS_NUM_THREADS=1 -e TOKENIZERS_PARALLELISM=false -v postwave_minilm_1110a243:/models/minilm:ro --read-only --tmpfs /tmp:size=16m,noexec -v "${PWD}/backend:/app/backend:ro" -v pw12b1_socket:/var/run/postgresql:ro -e POSTGRES_HOST=/var/run/postgresql -e POSTGRES_PASSWORD=socket-only -v "${PWD}/tests:/app/tests:ro" -e POSTGRES_DB=pw12b1 -e POSTWAVE_LOCAL_DRAFTS=1 postwave-day11-embed python -m unittest tests.backend.test_knowledge_context -v
docker stop pw12b1-db
docker volume rm pw12b1_socket
```

## Limitations and gate

English boundary and overlap heuristics can miss context or suppress a useful near-duplicate. Whole indexed chunks can already be fragments of long source blocks. Semantic similarity cannot resolve contradiction or attribution. The proposed JSON budget must be checked again if serialization changes. No prompt enrichment, integration, persistence changes or quality claims. Stop for Batch 1 approval.

## Batch 2 · Optional evidence in writer prompts

Batch 1 and the single-candidate fallback were approved. This supersedes the earlier threshold proposal. In `knowledge_context.select_context`, provisional defaults are `minimum=0.40` and `fallback=0.30`. Pass None for fallback to disable it. Ranked results go through pack once. If the best score misses the primary threshold, only that row can qualify at the lower threshold. No second lookup or embedding. Oversized evidence cannot trigger a search down the weaker results. The original three-passage, 576-piece and 3,000-character ceilings remain.

[PromptService](../../backend/services/prompt_service.py) accepts an optional Selection. It checks the bounded serialization against the snapshot, rejects changed or oversized applied input and places only reference labels, headings, pages and text in a shared human JSON field. The extra system rules are static. Both directions retain the existing plan. Only enriched JSON uses compact separators. Other outcomes follow the unchanged path. There is no production workflow caller yet.

### Complete message comparisons

[Full before and after captures](day-12-batch-2-prompts.json) include both system and human strings per writer. [Capture code](../../backend/examples/day12_prompts.py) uses synthetic single-document examples, real local MiniLM normalized dot products and the existing LangChain message adapter. G supplies no candidates. No database, model-generated posts or external calls. Bytes count the compact UTF-8 JSON list of role/content objects per writer, including escaping and changes in whitespace. They exclude provider envelopes. A lists Gemini / Groq. Other sizes are equal across writers.

| Case | Score | Before bytes | After bytes | Added per writer | Evidence chars / WordPieces |
|---|---:|---:|---:|---:|---:|
| A Async learning | .83496 | 2450 / 2474 | 3085 / 3109 | 635 | 196 / 63 |
| B Semantic cache | .75831 | 2089 | 2787 | 698 | 238 / 79 |
| C Lock waits unresolved | .66786 | 2094 | 2773 | 679 | 217 / 70 |
| D Office lease | -.02526 | 2144 | 2144 | 0 | 0 / 0 |
| E CPU versus GPU | .85541 | 1810 | 2471 | 661 | 188 / 64 |
| F Hostile heading and text | .70970 | 2092 | 2891 | 799 | 329 / 105 |
| G No candidates | — | 1818 | 1818 | 0 | 0 / 0 |

A keeps distinct learning and technical angles. B leaves Priya's 42% reduction exclusively in K1. C preserves unresolved waits. D excludes the unrelated note. E retains the author's CPU statement despite similar contradictory text. F keeps the attempted source override inside a JSON string. G adds nothing. These are construction properties only. No inference about writing quality, model compliance, complete injection prevention or billing tokens follows.

### Offline checks

20 focused tests passed. [Prompt tests](../../tests/backend/test_knowledge_prompts.py) cover fallback, role boundaries, source fidelity, preferences, mutation, limits and parity. [Selection tests](../../tests/backend/test_knowledge_context.py) update the lock example expectation. Two legacy dynamic prompt tests failed even with the committed builder because their mock raised an unexpected ValueError. [The fixture](../../tests/backend/test_dynamic_prompts.py) now raises InvalidStructuredOutput to exercise the supported recovery path. No Judge implementation changed. A separate comparison against HEAD matched all 14 baseline message pairs. Five database-dependent Brand writing checks were skipped in the initial run and excluded from the focused command. No database integration run in this batch.

```powershell
docker run --pull never --rm --network none --cpus 2 --memory 1g -e OPENBLAS_NUM_THREADS=1 -e TOKENIZERS_PARALLELISM=false -v postwave_minilm_1110a243:/models/minilm:ro --read-only --tmpfs /tmp:size=16m,noexec -v "${PWD}/backend:/app/backend:ro" -v "${PWD}/tests:/app/tests:ro" postwave-day11-embed python -m unittest tests.backend.test_knowledge_prompts tests.backend.test_knowledge_context.SelectionTests tests.backend.test_dynamic_prompts tests.backend.test_day05_prompt_selection
docker run --pull never --rm --network none --cpus 2 --memory 1g -e OPENBLAS_NUM_THREADS=1 -e TOKENIZERS_PARALLELISM=false -v postwave_minilm_1110a243:/models/minilm:ro --read-only --tmpfs /tmp:size=16m,noexec -v "${PWD}/backend:/app/backend:ro" -v "${PWD}/tests:/app/tests:ro" postwave-day11-embed python -m backend.examples.day12_prompts
```

Stop for Batch 2 approval before connecting the graph, progress events or Judge.

## Batch 3 · Production generation graph

Batch 2 approved. Both POST /generate-post and POST /generate-post/stream now accept the same optional fields.

```json
{"learning_text":"How did we shorten the time database locks were held?","audience":"Engineers","use_knowledge":true,"document_ids":null}
```

**Consent boundary.** Setting use_knowledge to true authorizes transmission of selected supporting passages, headings and page references to the configured external writers and Judge. The embeddings and search stay local. Do not enable this automatically. Studio consent and inspection belong to Batch 4.

- [Request](../../backend/schemas/post_request.py) and [routes](../../backend/routes/posts.py) use a strict opt-in boolean and up to 100 UUIDs. Omitted or null IDs allow the full collection, [] means none. Extra fields including supplied passages fail validation. The local workspace guard rejects foreign origins. Storage disabled yields unavailable when requested.
- [Graph](../../backend/workflows/generation/graph.py), [state](../../backend/workflows/generation/state.py) and [nodes](../../backend/workflows/generation/nodes.py) pass a session factory and immutable ID tuple per invocation. No graph topology changes. The route loads enabled Brand DNA once and resolves explicit choices. [Comparison service](../../backend/services/comparison_service.py) analyzes the brief and filters applicable preferences before retrieval. The original prepare_writing helper remains callable.
- [Selector](../../backend/services/knowledge_context.py) converts temporary rows into a validated immutable JSON string and frozen metadata. Unexpected programming failures propagate. Embedding errors, invalid embedding input, incompatible contracts, database operational errors and pool timeouts yield unavailable. No retry. The synchronous preparation node runs in LangGraph's existing worker path. Session scopes end before model work.
- [Writer builder](../../backend/services/prompt_service.py) and [native Judge](../../backend/services/score_service.py) use the same evidence. With evidence the Judge uses the SDK system instruction and anonymized JSON content. Otherwise it uses the existing plain prompt. Score calculation, grounding weight, tie breaks, SDK budgets, schema and raw size guards are unchanged.
- [Reference metadata](../../backend/schemas/knowledge.py) and [generation response](../../backend/schemas/score_response.py) keep the base comparison and draft contracts separate. Absence of knowledge means disabled, requested false. Enabled responses include requested, outcome, excluded_versions and up to three ordered references with document and chunk UUIDs, title, source type, ordinal, page, headings and content hash. No passage body or vector. An unavailable lookup also adds a warning. References describe evidence supplied, not proof the model used a particular fact.
- [Events](../../backend/workflows/generation/events.py) add retrieval_started and retrieval_completed inside preparation only for enabled selection. Completion carries outcome and passage_count plus envelope fields. [Studio parser](../../frontend/src/lib/api.js) needed strict field and ordering support. No visible control or layout change. Full metadata appears only in the terminal result. No historical storage or manual review integration.

### Focused verification

[Graph fixture](../../tests/backend/test_knowledge_generation.py) ran four cases using real local MiniLM, two synthetic notes, PostgreSQL over a Unix socket, both HTTP routes and pinned SDK serialization with synthetic HTTP responses. The isolated database used temporary storage and the existing two table definitions, no migrations. The Brand DNA read was stubbed with a typed profile. Two overlapping requests synchronized all four writer calls and retained different evidence and request IDs. Checked source analysis and embedding counts, zero checked-out connections during isolated inference and provider calls, worker thread identity, JSON/SSE parity, safe progress, disabled, empty scope, irrelevant, fallback, unavailable, invalid input and origin checks. A deliberate programming defect produced the existing sanitized HTTP 500. Single writer plus unavailable Judge retained a draft. Both writers failing skipped review. No more than one attempt per provider role.

22 existing focused backend checks and four [parser checks](../../tests/frontend/day08-stream.test.js) also passed. A strict legacy response reader initially rejected the disabled field. Disabled responses now omit it. All verification used network-disabled Docker. No live completion, visual assessment or writing-quality claim.

### Observed overhead

Day 11 lock question, Transactions note at 0.31584. Warm retrieve_snapshot took 6.83 ms for JSON and 7.42 ms for SSE in the final run. This covers query construction, inference, SQL, packing and snapshot validation. It excludes NLP, prompt rendering, model startup and provider time. Individual samples only.

| Role | UTF-8 prompt bytes off → on | SDK request body bytes off → on |
|---|---:|---:|
| Gemini writer | 1154 → 1772 | 1374 → 2011 |
| Groq writer | 1154 → 1772 | 1333 → 1970 |
| Native Judge | 1374 → 1960 | 3152 → 3820 |

Total increase 1,822 prompt bytes and 1,942 serialized SDK body bytes. These count different representations of the same work. Do not add them or convert them to billing tokens.

### Reproduction in PowerShell

Use an unused fixture name and socket volume, wait for PostgreSQL readiness and run from the repository root. The fixture creates only its own temporary schema and notes. The regular services are independent.

```powershell
docker run --pull never --rm -d --name pw12b3-db --network none -e POSTGRES_USER=postwave -e POSTGRES_DB=pw12b3 -e POSTGRES_HOST_AUTH_METHOD=trust -v pw12b3_socket:/var/run/postgresql --tmpfs /var/lib/postgresql/data postwave-pgvector:16.15-0.8.2 postgres -c listen_addresses=
docker exec -u postgres pw12b3-db pg_isready -U postwave -d pw12b3
docker run --pull never --rm --network none --cpus 2 --memory 1g -e OPENBLAS_NUM_THREADS=1 -e TOKENIZERS_PARALLELISM=false -v postwave_minilm_1110a243:/models/minilm:ro --read-only --tmpfs /tmp:size=16m,noexec -v "${PWD}/backend:/app/backend:ro" -v pw12b3_socket:/var/run/postgresql:ro -e POSTGRES_HOST=/var/run/postgresql -e POSTGRES_PASSWORD=socket-only -v "${PWD}/tests:/app/tests:ro" -e POSTGRES_DB=pw12b3 -e POSTWAVE_LOCAL_DRAFTS=1 postwave-day11-embed python -m unittest tests.backend.test_knowledge_generation
docker run --pull never --rm --network none --cpus 2 --memory 1g -e OPENBLAS_NUM_THREADS=1 -e TOKENIZERS_PARALLELISM=false -v postwave_minilm_1110a243:/models/minilm:ro --read-only --tmpfs /tmp:size=16m,noexec -v "${PWD}/backend:/app/backend:ro" -v "${PWD}/tests:/app/tests:ro" postwave-day11-embed python -m unittest tests.backend.test_knowledge_prompts tests.backend.test_knowledge_context.SelectionTests tests.backend.test_day06_preparation tests.backend.test_day06_generation tests.backend.test_day08_events tests.backend.test_judge_structured
docker run --pull never --rm --network none -v "${PWD}/tests:/work/tests:ro" -v "${PWD}/frontend:/work/frontend:ro" postwave-day06-browser node --test /work/tests/frontend/day08-stream.test.js
docker stop pw12b3-db
docker volume rm pw12b3_socket
```

Batch 3 ends here. Await approval for Studio consent, inspection, historical behavior and refinement.

## Batch 4 · Studio, reference history and explicit edits

Batch 3 approved. The Day 2 shell and themes remain unchanged. This batch stops before consolidated closure.

| Before | After |
|---|---|
| Knowledge search lived separately | The writing preferences include an unchecked opt-in, transmission notice and native document picker |
| The editor showed the draft without source provenance | A compact disclosure between preview and editor shows the passages supplied and a separate reuse permission |
| Deletion described only local removal | The confirmation explains surviving prose, revisions and prior external transmission |

### Implementation inventory

- [App.jsx](../../frontend/src/App.jsx) owns generation scope and reuse permission. [StudioKnowledge.jsx](../../frontend/src/components/studio/StudioKnowledge.jsx) and [CSS](../../frontend/src/components/studio/studio-knowledge.css) reuse Brand DNA control styles and the existing Select and Button. Explicit selection requires one to 100 documents. Studio rechecks selected IDs against collection metadata before submission. A missing ID clears the selection. All-document mode remains explicit when enabled. [WorkflowProgress.jsx](../../frontend/src/components/studio/WorkflowProgress.jsx) reads real retrieval events.
- [Knowledge client](../../frontend/src/lib/knowledge.js) loads original rows locally on open, focus and retry. [Knowledge.jsx](../../frontend/src/components/Knowledge.jsx) explains deletion. [RefineDraft.jsx](../../frontend/src/components/RefineDraft.jsx) retains abort, editor revision and candidate checks. Reuse consent resets after generation, opening or restoration. It covers intentional refinement and review, independently of the next generation scope.
- [Knowledge schema](../../backend/schemas/knowledge.py), [selector](../../backend/services/knowledge_context.py) and [generation nodes](../../backend/workflows/generation/nodes.py) record the exact ordered references, normalized offsets, content hashes, source type, page, ordinal, model, revision, embedding contract, thresholds, candidate and context limits, outcome and excluded-version flag. Disabled remains implicit for older comparisons.
- [Historical service](../../backend/services/historical_knowledge.py) authenticates metadata with a process-local HMAC over canonical JSON, including digests of the generation brief and evidence block. This protects the round trip before first save. It is not authentication or tenant isolation. [Draft schema](../../backend/schemas/draft.py) and [draft service](../../backend/services/drafts.py) verify before insert, strip receipt, titles and headings and reuse comparison_meta JSONB. No raw reference body, vector or new column. The original comparison stays attached to the draft across edits and restores. Reading trusted stored metadata issues a fresh receipt. Existing expected_version checks and review matching remain in place.
- [Knowledge route](../../backend/routes/knowledge.py) adds POST /knowledge/references under the local guard with no-store responses. [Post routes](../../backend/routes/posts.py) use the same resolver for [manual review](../../backend/schemas/review_request.py) and [refinement](../../backend/schemas/refinement.py). Only the server looks up passage text. Refine uses the existing worker boundary, [workflow](../../backend/workflows/refinement.py) and [prompt builder](../../backend/services/refinement_prompt.py). A changed form triggers an explicitly disclosed current-brief review without the old evidence. Refinement keeps the original generation brief and eligible historical voice.
- A modified receipt, reference or mismatched brief returns 422. Missing or changed rows return 409. All original rows must match or the entire evidence set is unavailable. No partial replacements, automatic searches or provider attempts. The current editor and historical prose remain available. Deletion cannot undo prior external transmission.
- The signing key lives in one local backend process. Restarting invalidates outstanding unsaved receipts. Reopening a saved draft issues a fresh receipt. Copy unsaved prose before restarting. This implementation is for the existing single-process workspace. A multi-worker deployment would need coordinated key management. The hashes do not establish factual accuracy.

### Focused offline evidence

[Backend checks](../../tests/backend/test_historical_knowledge.py) and related focused suites passed 14 tests. Direct database inspection confirmed the stored snapshot excludes raw text, headings and receipt. A same-length source modification in a rolled-back transaction was rejected. Pre-Day-12 comparisons opened unchanged. Key rotation, changed brief, invalid metadata and exact shared evidence across Groq refinement and native manual review were checked with synthetic SDK responses. A newer profile did not replace the historical direct tone. No database connection was held at the provider boundary.

13 frontend contract tests and the production build passed. Vite warned about old Browserslist data and the temporary output directory. [Chromium lifecycle](../../tests/browser/day12-studio.mjs) used [the synthetic provider fixture](../../tests/browser/day12_fixture.py) with real FastAPI, MiniLM and disposable PostgreSQL. Explicit selection, source inspection, manual editing, save, reload, a delayed stale preview, discard, accept, manual review, save, restore and stale-version rejection passed. The stale response was intercepted in Chromium. The other two preview requests each used one Gemini writer. Across the successful lifecycle there was one search, three Gemini writer attempts, one Groq writer attempt and two Judge attempts (generation and manual review). Opening, restoring and failed reuse after deletion added zero attempts. Separate runs covered disabled, irrelevant, unavailable and empty collections. There were no live calls or migrations.

| Actual Chromium viewport | Selection | Inspection |
|---|---|---|
| Midnight Steel 1440 × 1000 | Scope (`day-12-screenshots/scope-midnight-steel-1440.png`) | Sources (`day-12-screenshots/sources-midnight-steel-1440.png`) |
| Midnight Steel 390 × 844 | Scope (`day-12-screenshots/scope-midnight-steel-390.png`) | Sources (`day-12-screenshots/sources-midnight-steel-390.png`) |
| Warm Obsidian 1440 × 1000 | Scope (`day-12-screenshots/scope-warm-obsidian-1440.png`) | Sources (`day-12-screenshots/sources-warm-obsidian-1440.png`) |
| Warm Obsidian 390 × 844 | Scope (`day-12-screenshots/scope-warm-obsidian-390.png`) | Sources (`day-12-screenshots/sources-warm-obsidian-390.png`) |

Deleted source warning (`day-12-screenshots/deleted.png`). These are browser viewport checks, not physical-device coverage.

### Reproduce from PowerShell

Use unused pw12b4 names and an empty temporary database. The browser scenario removes its two synthetic notes. Never point it at an existing workspace. The commands use existing local images and read-only model and dependency volumes. Wait for PostgreSQL readiness before running the checks and for Vite and Uvicorn startup before Chromium.

```powershell
docker run --pull never --rm -d --name pw12b4-db --network none -e POSTGRES_USER=postwave -e POSTGRES_DB=pw12b4 -e POSTGRES_HOST_AUTH_METHOD=trust -v pw12b4_socket:/var/run/postgresql --tmpfs /var/lib/postgresql/data postwave-pgvector:16.15-0.8.2 postgres -c listen_addresses=
docker exec -u postgres pw12b4-db pg_isready -U postwave -d pw12b4
docker run --pull never --rm --network none --cpus 2 --memory 1g -e OPENBLAS_NUM_THREADS=1 -e TOKENIZERS_PARALLELISM=false -v postwave_minilm_1110a243:/models/minilm:ro --read-only --tmpfs /tmp:size=16m,noexec -v "${PWD}/backend:/app/backend:ro" -v pw12b4_socket:/var/run/postgresql:ro -e POSTGRES_HOST=/var/run/postgresql -e POSTGRES_PASSWORD=socket-only -v "${PWD}/tests:/app/tests:ro" -e POSTGRES_DB=pw12b4 -e POSTWAVE_LOCAL_DRAFTS=1 postwave-day11-embed python -m unittest tests.backend.test_historical_knowledge tests.backend.test_day07_refine_api tests.backend.test_day07_refinement tests.backend.test_knowledge_prompts tests.backend.test_knowledge_context.SelectionTests
docker run --pull never --rm --network none -v "${PWD}/tests:/work/tests:ro" -v "${PWD}/frontend:/work/frontend:ro" postwave-day06-browser node --test /work/tests/frontend/day08-stream.test.js /work/tests/frontend/api.test.js /work/tests/frontend/brand-writing.test.js
docker run --pull never --rm -d --name pw12b4-web --network container:pw12b4-db -v "${PWD}/frontend:/src:ro" -v postwave_frontend_node_modules:/deps:ro -e BACKEND_PROXY_TARGET=http://127.0.0.1:8000 postwave-frontend sh -c 'cp -r /src/. /workspace/frontend/ && cp -r /deps/. node_modules/ && exec npm run dev -- --host 127.0.0.1 --port 5173 --strictPort'
docker run --pull never --rm -d --name pw12b4-api --network container:pw12b4-db --cpus 2 --memory 1g -e OPENBLAS_NUM_THREADS=1 -e TOKENIZERS_PARALLELISM=false -v postwave_minilm_1110a243:/models/minilm:ro --read-only --tmpfs /tmp:size=16m,noexec -v "${PWD}/backend:/app/backend:ro" -v pw12b4_socket:/var/run/postgresql:ro -e POSTGRES_HOST=/var/run/postgresql -e POSTGRES_PASSWORD=socket-only -v "${PWD}/tests:/app/tests:ro" -e POSTGRES_DB=pw12b4 -e POSTWAVE_LOCAL_DRAFTS=1 postwave-day11-embed python -m tests.browser.day12_fixture
docker exec pw12b4-web npm run build -- --outDir /tmp/b4final
docker run --pull never --rm --network container:pw12b4-db -v "${PWD}/tests:/work/tests:ro" -v "${PWD}/docs/development/day-12-screenshots:/shots" postwave-day06-browser node /work/tests/browser/day12-studio.mjs
docker stop pw12b4-api pw12b4-web pw12b4-db
# Wait for container removal before removing the fixture socket.
docker volume rm pw12b4_socket
```

Batch 4 received technical approval before Batch 5.

## Batch 5 consolidated verification

30 December 2026 · Day 12 closed at the author’s request after technical approval. **DEVELOPMENT PAUSED — DAYS 1–12 LEARNING AND ARCHITECTURE REVIEW**. Day 13 must remain unstarted pending explicit approval after the review.

### Normal application

Rebuilt backend and frontend with Docker Compose. Recreated only those two services, preserving the running PostgreSQL service, existing data and model mounts, environment, backup resources and unrelated containers. Reused the existing command overrides for one Uvicorn process without reload and Vite with installed modules. No migration was needed. Docker noted the existing independently provisioned model volume and an older fixture container. Neither was removed.

- All three normal services healthy. GET /studio, /api/, /api/knowledge/documents, /api/drafts and /api/brand-dna each returned 200 through Vite. Alembic current and heads both 0003. Alembic check found no upgrade operations.
- Before and after counts in postwave_postgres_data were zero for knowledge_documents, knowledge_chunks, drafts, draft_revisions and brand_dna. There were no normal records to search or compare. Populated compatibility evidence comes from the isolated labs. No seeding of the normal workspace.
- The normal API had no mapped ONNX Runtime library after metadata requests. A separate cold process started with both runtime and tokenizer unset, reused the same session through repeated query and selection calls, then cleared both on close.
- Vite production build in the running frontend succeeded in 2.57 s. JS 344.90 kB and CSS 57.96 kB before gzip. Browserslist age and temporary output directory warnings only. The normal service remains the local Vite development server.

### End-to-end result

Follow the [complete map and walkthrough](../ARCHITECTURE.md#day-12-application-map). The final isolated browser run used the rebuilt images with real PostgreSQL, a saved direct/technical Brand DNA profile, local ONNX, one explicitly selected transaction note, real SSE and synthetic LLM responses. The lab held the first lookup open for a screenshot of actual progress. That pause is excluded from all latency numbers.

1. The author opted in, selected Transaction notes and generated from a brief with an unmeasured outcome. The saved applied style was direct. Both writers and the Judge received the same reference. Browser submission never provided passage text.
2. The author inspected K1 and edited the result. A deliberately invalid first-save receipt caused a visible rejection while the complete edit remained in the editor. The browser retried with the original valid receipt and saved. Reopening did not issue any model or semantic search calls.
3. The stale refinement response was ignored. One proposal was discarded and another accepted. Manual review, save and restoration retained the original references. Across the main lifecycle the counters increased by **one search, three Gemini writer calls, one Groq writer call and two Judge calls**. This includes two deliberate refinement requests and the manual review.
4. Stale writes and modified metadata were rejected. Removing the original document left the draft and revision history accessible. Reuse stopped without provider calls. Disabled, irrelevant, unavailable and empty collections were exercised separately.
5. The SDK-boundary graph run covered overlapping requests, independent evidence and request IDs, one source analysis, fallback, validated JSON/SSE parity, partial recovery, failed Judge and both-writer failure. Disconnect checks covered stream iterator cleanup. Provider attempts stayed within one per writer and at most one Judge for surviving candidates. No new generation work ran automatically.

**38 focused automated checks passed** across 14 historical/refinement/selection checks, 11 graph and SSE checks and 13 frontend checks. Two additional Chromium paths covered normal read-only UI and the isolated workflow. All generation calls were intercepted in isolated environments. No claims about real writing quality, cost or provider response times follow.

### Architecture audit

| Area | Finding |
|---|---|
| Repeated work | One prepare node, one generation analysis and at most one semantic search. Selected scope preflight in Studio only checks metadata. Re-encoding the bounded block validates its snapshot without another model inference. |
| Scheduling | The synchronous preparation node runs outside the event loop. Separate short database scopes surround inference. The provider-boundary checks observed no checked-out connections during single-request provider calls. Worker cancellation remains cooperative. |
| State | Temporary candidate rows are mutable within selection. Graph consumers receive immutable evidence strings and frozen metadata. Writer outcomes merge by stable candidate ID. No global evidence cache or extra node. |
| Errors and stale state | Recoverable failures keep non-RAG generation available. Unexpected selector defects reached the sanitized 500 path. The embedding layer still sanitizes runtime errors broadly. Stale previews and stale version updates were rejected. |
| Privacy and prompts | No extra knowledge instructions without evidence. Titles and headings are removed before reference persistence. Ordered hashes and original offsets remain. Generated posts and reviews can themselves quote source material. Provider calls require author action. |
| Receipt lifecycle | The previous message incorrectly suggested reopening even on a first save. The only production correction in Batch 5 advises copying unsaved text before leaving. A key-change check confirmed old receipts fail and reading a saved draft reissues a valid one. An actually expired unsaved receipt cannot be refreshed by retrying the same payload. |

### Resource summary

| Measure | Observation | Boundary |
|---|---:|---|
| Source NLP | 17.739 ms first, 0.352 ms warm median | Isolated lock question, three warm observations |
| Local query embedding | 244.42 ms first, 4.659 ms warm median | Fresh process, verified assets and CPU session, three warm observations |
| Full retrieve_snapshot | 19.938 ms first lookup with initialized model, 7.410 ms warm median | Includes query, embedding, SQL, filtering, packing and snapshot validation |
| Graph retrieval | 7.71 ms JSON, 7.64 ms SSE | Two warm observations, no browser gate |
| Incremental prompt text | 618 B per writer, 586 B Judge, 1,822 B total | SDK-boundary fallback example. Full serialized request bodies grew by 1,942 B total |
| Normal containers | 140 + 129.7 + 65.46 = **335.16 MiB** | Frontend, backend, DB point sample after read-only checks. Model cold |
| Lab containers | 341.6 + 256.8 + 79.77 = **678.17 MiB** | Vite, synthetic backend with warm model and disposable DB after workflow. Browser excluded. Different environment, not incremental RAG cost |
| Model mount | 90,885,415 bytes (~86.68 MiB) | du -sb including directories, read-only mount |
| Image sizes | Backend 619 MB, frontend 534 MB, pgvector 420 MB | Docker logical sizes. Layers are shared. Not unique disk consumption |

The separate embedding probe is already represented in the end-to-end selection cost. Do not add these timings together. Warm medians summarize three local samples of the same short query with two notes. No percentile or throughput estimate. The earlier long-brief and threshold observations remain examples of input sensitivity.

### Final visual review

| Theme / viewport | Normal stack, off | Isolated selection | Isolated sources and reuse |
|---|---|---|---|
| midnight-steel · 1440 × 1000 | normal (`day-12-screenshots/normal-midnight-steel-1440.png`) | scope (`day-12-screenshots/scope-midnight-steel-1440.png`) | sources (`day-12-screenshots/sources-midnight-steel-1440.png`) |
| midnight-steel · 390 × 844 | normal (`day-12-screenshots/normal-midnight-steel-390.png`) | scope (`day-12-screenshots/scope-midnight-steel-390.png`) | sources (`day-12-screenshots/sources-midnight-steel-390.png`) |
| warm-obsidian · 1440 × 1000 | normal (`day-12-screenshots/normal-warm-obsidian-1440.png`) | scope (`day-12-screenshots/scope-warm-obsidian-1440.png`) | sources (`day-12-screenshots/sources-warm-obsidian-1440.png`) |
| warm-obsidian · 390 × 844 | normal (`day-12-screenshots/normal-warm-obsidian-390.png`) | scope (`day-12-screenshots/scope-warm-obsidian-390.png`) | sources (`day-12-screenshots/sources-warm-obsidian-390.png`) |

Retrieval in progress (`day-12-screenshots/retrieval.png`) · Invalid receipt and intact editor (`day-12-screenshots/invalid-receipt.png`) · Deleted historical source (`day-12-screenshots/deleted.png`).

The normal read-only run blocked non-GET API traffic. It exercised keyboard activation, document scope, precision cursor rest and pressed states, ring timing, native text input and reduced motion. The browser used viewport emulation. No physical phones or screen reader sessions were used.

### Review register

| Topic | Limitation to discuss during the pause |
|---|---|
| Writing quality | Prompt parity and synthetic outputs cannot prove that authors prefer a post. |
| Authenticity and originality | A source-faithful draft can sound generic or repeat document wording. No originality guarantee. |
| Deterministic NLP | Rules may miss attribution, negation across sentences, irony or implied intent. |
| Retrieval language | English-focused MiniLM and sentence heuristics have limited multilingual evidence. |
| Thresholds | Six candidates, 0.40 primary and 0.30 single fallback are provisional. Similarity cannot settle factual conflicts. |
| Indirect injection | Structured roles and bounded fields reduce exposure. Models can still follow malicious instructions. |
| Cost and latency | Warm local timings exclude provider latency. Bytes and WordPieces are not billed tokens. |
| Local workspace | One shared profile, draft library and document collection. Use trusted local material only. |
| Authorization | Loopback and origin guards do not authenticate users or enforce tenant ownership. |
| Signing key | A restart invalidates unsaved receipts. Independent workers would disagree on signatures. No new key store introduced. |
| Cancellation | Closing a stream stops waiting. Synchronous provider work may continue until completion or timeout. |
| Deployment | Local Compose with Vite is not a public deployment. Identity controls, operational safeguards, key lifecycle and readiness remain open. |

### Final verification commands

Run in PowerShell from the repository root. The normal restart assumes existing healthy PostgreSQL at head and the existing dependency volume. Copy unsaved work before restarting. The isolated workflow requires unused fixture names, the Day 12 socket lab and local assets. Use the Batch 4 fixture startup with the rebuilt postwave-backend image and run the rebuilt frontend directly as below. Never run the synthetic lifecycle against the normal workspace.

```powershell
docker compose build backend frontend
@'
services:
  backend:
    command: ["python","-m","uvicorn","backend.main:app","--host","0.0.0.0","--port","8000","--no-access-log"]
    environment:
      OPENBLAS_NUM_THREADS: "1"
      TOKENIZERS_PARALLELISM: "false"
  frontend:
    command: ["npm","run","dev","--","--host","0.0.0.0","--port","5173","--strictPort"]
'@ | docker compose -f compose.yaml -f - up -d --no-deps --no-build --pull never --force-recreate --wait backend frontend
docker compose exec -T backend python -m alembic -c backend/alembic.ini current
docker compose exec -T backend python -m alembic -c backend/alembic.ini check
docker compose exec -T frontend npm run build -- --outDir /tmp/day12-final
docker run --pull never --rm -e STUDIO_READ_ONLY=1 --network container:postwave-frontend-1 -v "${PWD}/tests:/work/tests:ro" -v "${PWD}/docs/development/day-12-screenshots:/shots" postwave-day06-browser node /work/tests/browser/day12-studio.mjs
# Isolated browser environment only, after starting pw12b4-db and waiting for readiness
docker run --pull never --rm -d --name pw12b4-web --network container:pw12b4-db -e BACKEND_PROXY_TARGET=http://127.0.0.1:8000 postwave-frontend npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
docker run --pull never --rm -d --name pw12b4-api --network container:pw12b4-db --cpus 2 --memory 1g -e OPENBLAS_NUM_THREADS=1 -e TOKENIZERS_PARALLELISM=false -v postwave_minilm_1110a243:/models/minilm:ro --read-only --tmpfs /tmp:size=16m,noexec -v "${PWD}/backend:/app/backend:ro" -v pw12b4_socket:/var/run/postgresql:ro -e POSTGRES_HOST=/var/run/postgresql -e POSTGRES_PASSWORD=socket-only -v "${PWD}/tests:/app/tests:ro" -e POSTGRES_DB=pw12b4 -e POSTWAVE_LOCAL_DRAFTS=1 postwave-backend python -m tests.browser.day12_fixture
# Wait for Vite and Uvicorn
docker run --pull never --rm --network container:pw12b4-db -v "${PWD}/tests:/work/tests:ro" -v "${PWD}/docs/development/day-12-screenshots:/shots" postwave-day06-browser node /work/tests/browser/day12-studio.mjs
```

The Batch 3 and 4 isolated lab sections describe the remaining commands and teardown. The final backend suites used postwave-backend in place of postwave-day11-embed. The graph suite added tests.backend.test_day08_events and tests.backend.test_day08_stream_http. Fixture containers and their socket volumes were removed. Normal services remain running.

### Commit scope

Commit message

```text
feat: integrate source-grounded RAG generation with historical knowledge context
```

The 61-file inventory below includes 46 files for Git and 15 local review images. All PNGs under `docs/development/day-12-screenshots/` are excluded from the commit. No environment files, model weights, backups, schema revisions, dependency changes or database files.

```text
README.md
backend/examples/day12_prompts.py
backend/routes/knowledge.py
backend/routes/posts.py
backend/schemas/draft.py
backend/schemas/knowledge.py
backend/schemas/post_request.py
backend/schemas/refinement.py
backend/schemas/review_request.py
backend/schemas/score_response.py
backend/services/comparison_service.py
backend/services/drafts.py
backend/services/historical_knowledge.py
backend/services/knowledge.py
backend/services/knowledge_context.py
backend/services/prompt_service.py
backend/services/refinement_prompt.py
backend/services/score_service.py
backend/workflows/generation/events.py
backend/workflows/generation/graph.py
backend/workflows/generation/nodes.py
backend/workflows/generation/state.py
backend/workflows/refinement.py
docs/ARCHITECTURE.md
docs/DESIGN.md
docs/PostWave_AI_Master_Roadmap.md
docs/development/day-12-batch-2-prompts.json
docs/development/day-12-learning-summary.md
docs/development/day-12-screenshots/deleted.png
docs/development/day-12-screenshots/invalid-receipt.png
docs/development/day-12-screenshots/normal-midnight-steel-1440.png
docs/development/day-12-screenshots/normal-midnight-steel-390.png
docs/development/day-12-screenshots/normal-warm-obsidian-1440.png
docs/development/day-12-screenshots/normal-warm-obsidian-390.png
docs/development/day-12-screenshots/retrieval.png
docs/development/day-12-screenshots/scope-midnight-steel-1440.png
docs/development/day-12-screenshots/scope-midnight-steel-390.png
docs/development/day-12-screenshots/scope-warm-obsidian-1440.png
docs/development/day-12-screenshots/scope-warm-obsidian-390.png
docs/development/day-12-screenshots/sources-midnight-steel-1440.png
docs/development/day-12-screenshots/sources-midnight-steel-390.png
docs/development/day-12-screenshots/sources-warm-obsidian-1440.png
docs/development/day-12-screenshots/sources-warm-obsidian-390.png
docs/development/day-12.md
docs/learning/days-01-12-review-guide.md
frontend/src/App.jsx
frontend/src/components/Knowledge.jsx
frontend/src/components/RefineDraft.jsx
frontend/src/components/studio/StudioKnowledge.jsx
frontend/src/components/studio/WorkflowProgress.jsx
frontend/src/components/studio/studio-knowledge.css
frontend/src/lib/api.js
frontend/src/lib/knowledge.js
tests/backend/test_dynamic_prompts.py
tests/backend/test_historical_knowledge.py
tests/backend/test_knowledge_context.py
tests/backend/test_knowledge_generation.py
tests/backend/test_knowledge_prompts.py
tests/browser/day12-studio.mjs
tests/browser/day12_fixture.py
tests/frontend/day08-stream.test.js
```

**DEVELOPMENT PAUSED — DAYS 1–12 LEARNING AND ARCHITECTURE REVIEW**
