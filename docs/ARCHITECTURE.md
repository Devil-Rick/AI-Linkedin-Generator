# Architecture and API

## Day 12 application map

**DEVELOPMENT PAUSED — DAYS 1–12 LEARNING AND ARCHITECTURE REVIEW**

Day 12 is closed. This map describes the current implementation. Sections labeled with previous days preserve the decisions made at those milestones.

```mermaid
flowchart TD
  author[Author] --> ui[React Studio and Library]
  ui --> proxy[Vite /api on loopback]
  proxy --> api[FastAPI validation and request ID]
  api --> ingest[Authorized TXT, Markdown, PDF or note]
  ingest --> chunks[Normalize and chunk with offsets]
  chunks --> embed[Local MiniLM tokenizer and ONNX CPU]
  embed --> db[(PostgreSQL 16 and pgvector)]
  api --> brand[Brand DNA preferences and approved samples analysis]
  brand <--> db
  api --> generation[JSON or SSE generation]
  generation --> prep[LangGraph prepare]
  brand -->|Optional style snapshot| prep
  prep --> nlp[Source spans, NLP and applicable voice]
  nlp --> scope{Use knowledge?}
  scope -->|Yes| query[Bounded source query]
  query --> search[Same MiniLM runtime and exact cosine lookup]
  db --> search
  search --> selection[Thresholds, overlap and budgets]
  selection --> snapshot[Immutable evidence and metadata]
  snapshot --> prompts[Shared dynamic prompt builder]
  scope -->|No| prompts
  prompts --> gem[LangChain Gemini writer]
  prompts --> groq[LangChain Groq writer]
  gem --> join[Merge by candidate ID and join]
  groq --> join
  join -->|One or two| judge[Native Gemini Judge]
  join -->|None| failure[Generation failure]
  snapshot -.-> judge
  judge --> rank[Validated ranking or unranked recovery]
  rank --> editor[Studio editor and comparison]
  failure --> keep[Keep existing editor]
  prep -.-> events[Typed SSE progress and terminal response]
  join -.-> events
  rank -.-> events
  events --> ui
  editor --> save[Explicit save, revisions and restore]
  save <--> db
  save --> editor
  editor --> history[Inspect or authorize original references]
  db --> history
  history --> verify[Receipt, exact ID and hash checks]
  verify -->|Unavailable| keep
  verify -->|Available| preview[Local passage preview]
  editor --> action{Author action}
  action -->|Refine| refine[Separate refinement graph and one writer]
  action -->|Manual review| manual[Same native Judge on current editor]
  verify -.-> refine
  verify -.-> manual
  refine --> decision[Accept or discard]
  decision --> editor
  manual --> editor
```

### Follow one generation

1. In [Studio](../frontend/src/App.jsx) the author chooses Transaction notes and describes moving a PostgreSQL API call without measuring the effect. The [stream client](../frontend/src/lib/api.js) posts the original brief, voice choices, explicit opt-in and document IDs. Null permits all documents. An empty list selects none. The local guard checks workspace access.
2. [FastAPI](../backend/routes/posts.py) loads the optional saved profile and closes the session. [Graph preparation](../backend/workflows/generation/nodes.py) runs once in a worker. It analyzes source spans and filters Brand preferences using the profile. A direct voice can influence wording but cannot establish a performance gain.
3. The [selector](../backend/services/knowledge_context.py) preserves whole statements within both query limits. One compatible search returns at most six candidates. It prefers similarity ≥0.40. Only when the strongest is weaker can that one result qualify at ≥0.30. Reject duplicates and whole passages that do not fit. Up to three passages, 576 WordPieces and 3,000 characters include the serialized evidence wrapper. Missing or irrelevant knowledge preserves ordinary prompts. Recognized failures report unavailable.
4. [PromptService](../backend/services/prompt_service.py) supplies both writers with the same evidence, keeping it separate from the author's uncertainty. The writers run concurrently. [Comparison](../backend/services/comparison_service.py) joins outcomes, sends anonymized survivors and the same applicable references to the [Judge](../backend/services/score_service.py) and ranks valid reviews. A Judge failure leaves drafts editable. No usable drafts skips evaluation. The frontend checks event order and request ID.
5. [Saving](../backend/services/drafts.py) stores the comparison, candidates, reviews and revisions. Only reference metadata goes into the knowledge portion of JSONB. [Historical lookup](../backend/services/historical_knowledge.py) uses original IDs, offsets, hashes and the ordered evidence digest. It never runs a new nearest-neighbor search. POST /knowledge/references previews those rows locally. Deletion removes indexed rows but cannot erase existing prose or undo transmission.
6. After separate permission, [refinement](../backend/workflows/refinement.py) uses the current editor, original brief and eligible historical style. The author can discard or accept the result. Explicit manual review evaluates current text. A changed brief is reviewed without the old references. Restoring a revision appends history without replacing the generation snapshot.

### Operating boundaries

External writers and Judge receive the selected evidence only after opt-in. Progress carries no passages. The terminal response includes attribution metadata. A per-process HMAC protects the selection on its round trip. Restart invalidates outstanding receipts. Reopen saved drafts to obtain new ones and copy unsaved text before leaving the tab. Multiple independent workers cannot safely share those receipts. Workspace access is local and shared, without account isolation. The checkpoint example is separate from production. See the [review register](development/day-12.md#review-register) and [study plan](learning/days-01-12-review-guide.md).

## Day 11 · Local knowledge

The /knowledge route is independently mounted in AppLayout. Its collection request loads metadata only. The browser uses the Vite /api proxy and the local workspace guard. POST /knowledge/documents requires explicit permission, raw bytes and a percent-encoded source filename or note title. Optional X-Document-Title labels an uploaded file independently of its sanitized filename. File access and extraction are bounded. PDF parsing runs in a restricted worker.

Source → normalized document and boundaries → exact structure-v2 WordPiece chunks → offline MiniLM CPU batches → validated unit vectors → one PostgreSQL transaction. Each document owns ordered knowledge_chunks via a cascading foreign key. A unique raw digest prevents duplicate commits. Session scopes end before inference. The process initializes one tokenizer and one ONNX session lazily.

GET /knowledge/documents lists metadata. GET and DELETE /knowledge/documents/{id} operate on one document. POST /knowledge/search embeds the question and ranks compatible vector(384) rows by exact cosine distance, document UUID and ordinal. React requests a 0.30 minimum with optional document filtering. Standalone search is ephemeral. Studio uses the separate opt-in path above. See [Day 11](development/day-11.md) for versions, recovery, API details and limits.

## Production generation as of Day 6

React Studio posts a validated brief through the Vite proxy. The async FastAPI route awaits run_generation. Each backend process compiles one LangGraph workflow at module import. Each call supplies fresh typed state and inherits the middleware request ID. Source analysis runs once. Independent synchronous LCEL writer nodes use graph-scheduled workers and return ID-keyed outcomes. An explicit join waits for both. Conditional edges route two or one successes to native Gemini review, and zero successes to the existing sanitized failure. The response builder assigns deterministic scores, stable selection and warnings. Manual review calls the same native review service with the edited text.

The asynchronous graph can yield the event loop while a synchronous SDK call waits for HTTP on a worker. Each call owns its clients until completion or transport timeout, including after waiter cancellation. See the [complete lifecycle and source walkthrough](development/day-06-learning-summary.md#day-6-consolidated-request-lifecycle).

## Day 4 writer implementation (historical)

ComparisonService retains its two synchronous workers and copied request context.
Gemini calls without a schema and Groq writer calls now use LLMService._generate_writer:
exact messages → owned LangChain model → invoke with inherited callbacks excluded →
AIMessage completion/content checks → existing _text. These three stages form one synchronous LCEL sequence per worker.

The Google subclass preserves original text-part newlines and reported numeric
usage around pinned adapter conversion. The Groq subclass omits wrapper temperature/
service-tier defaults and rejects malformed choices. Both retain existing models,
caps, timeouts and one-attempt budgets. Typed reasoning is excluded; unsupported
output fails closed. Available token counts enter safe logs without new API fields.
Payload-bearing third-party log namespaces do not propagate.

Schema-bearing Gemini calls still use the original native SDK Judge path. Its
rubric, validation, ranking and manual review are unchanged. Source analysis,
prompts, diagnostics, fallback and frontend are unchanged. See
[Batch 2 report](development/day-04.md#batch-2--production-writer-migration).

## Day 4 Batch 1 foundation (historical snapshot)

The foundation was unused during Batch 1. Batch 2 connects writers as described
above, retaining its lazy call-scoped lifecycle and tracing guard.

backend/services/langchain_foundation.py maps DraftPrompt verbatim to system/human
messages and provides a lazy synchronous call-scoped writer context using core
1.9.0, Google adapter 4.2.0 and Groq adapter 1.2.1. It owns sync/async SDK resources,
preserves omitted temperature, output caps, model/key accessors and one-attempt
transport settings. Two narrow subclasses adapt wrapper temperature defaults.

The factory/examples disable automatic cloud tracing locally; Compose disables
modern/legacy tracing flags. Enabled legacy flags outside Compose are rejected
before allocation. LangSmith is transitive, not an enabled service. Existing pins
remain unchanged; LangGraph is absent. During Batch 1, production remained native
and startup did not import the foundation; Batch 2 now uses it for writers.
See [Day 4 report](development/day-04.md) for evidence and lifecycle limitations.

## Docker development (Day 2 Batch 0)

Windows browser -> loopback 5173 -> frontend Vite -> backend:8000. Compose provides
service DNS; Vite strips `/api` using the existing rewrite. Only frontend is
published, at `127.0.0.1:5173`. Backend source is mounted at `/app/backend` read-only;
frontend source is writable at `/workspace/frontend` with a nested named dependency
volume. Both application processes are non-root. Provider settings are explicitly
injected only into backend; private environment files and host dependencies are
excluded from images. Startup and health require no credentials.

Python 3.13 and Node 24 images provide runtimes. Canonical Python requirements plus
existing-version constraints preserve dependencies. npm ci synchronizes the named
volume on every frontend start. Windows edits use Vite polling and Uvicorn reload.
See [Docker guide](development/day-02-docker.md) for exact files and evidence.

## Runtime
Browser -> Vite /api proxy -> FastAPI -> concurrent Gemini + Groq drafts -> Gemini judge -> validated scores -> selected draft, alternatives and feedback.

React owns session state. FastAPI/Pydantic validates inputs and outputs. LangChain
Google/Groq adapters execute writers through their SDKs; the Judge uses native
google-genai. SDKs use HTTPX transport. No database, authentication or server-side
image storage.

## Configuration
- GEMINI_API_KEY (legacy Gemini_API_Key accepted): generation and judge.
- GEMINI_MODEL: generation model; default gemini-2.5-flash.
- GROQ_API_KEY: Groq generation credential.
- GROQ_MODEL: default openai/gpt-oss-120b.
- JUDGE_MODEL: Gemini reviewer; falls back to GEMINI_MODEL when omitted.

Keys stay server-side. Model availability depends on account access. Models cannot be selected arbitrarily by browser input. The judge can be a different Gemini model from the writer.

## API
GET / returns process health, not provider readiness.

POST /generate-post accepts:
```json
{"learning_text":"A useful lesson from building a small team.","style":"Practical","audience":"Founders"}
```

The response retains post and adds:
- selected_candidate_id: draft placed in the editor.
- recommended_candidate_id: validated judge selection, or null if unavailable.
- candidates: id, provider, model, post, review and overall_score.
- judge_status: reviewed or unavailable.
- judge_model: configured reviewer model.
- warnings: sanitized missing-provider, partial-comparison and judge-failure notices.

Each review contains candidate_id, scores (grounding, audience_fit, hook, readability, actionability), rationale, improvements and concerns. Scores are integers from 1 to 10. Improvements must have 1-5 entries, concerns 0-5. Server validation rejects missing, duplicate or unknown candidate IDs. The server computes the weighted total: (2*grounding + audience_fit + hook + readability + actionability)/6. Highest total wins; ties prefer grounding, then stable generator order (Gemini before Groq). This is a subjective editorial recommendation, not objective proof of quality.

POST /review-post accepts the same brief plus post (1-12,000 trimmed characters). It uses one judge call to review the current text, returns the same envelope with a single edited-draft candidate, and does not call either generator.

Validation failures: 422. No configured generators: 503. All generation attempts fail: 502. One successful generator: 200 with partial-comparison warnings. Failed/invalid judge: 200 with retained drafts, null reviews/scores and no recommendation. The first available draft is an explicitly unranked fallback.

## Request lifecycle
Two generation calls run concurrently as graph-scheduled synchronous nodes; one judge call follows. Gemini calls use a 35-second SDK timeout with retries disabled; Groq uses a 35-second HTTP timeout and 10-second connect timeout. The browser times out after 120 seconds. Transport timeouts are not a strict overall server deadline. Reset/unmount invalidates and aborts the browser request; it does not guarantee cancellation of server-side work or charges. Inputs and editing are locked while a request is active.

Up to three paid provider calls occur per generation; re-review uses one. There are no automatic retries or background reviews.

## Judge boundaries
The judge receives the original source, style, audience and anonymous candidate IDs/text. Provider/model labels are excluded to reduce identity bias; Gemini judging a Gemini draft may still introduce self-preference. Prompts treat drafts as untrusted content, but prompt instructions cannot guarantee resistance to manipulation. There is no external fact checking or LinkedIn publishing.

## UI state
Original candidates and scores remain available when the user edits. Current feedback is only shown when both the text and source/style/audience match the reviewed snapshot. Review current draft refreshes the feedback without discarding original alternatives. Selecting an original draft restores its original review; modified briefs still make it stale.

## Privacy and deployment
Source and brief go to Gemini and Groq; both generated drafts also go to Gemini for judging. Manual review sends the current draft and brief to Gemini. No content is intentionally logged. Errors are sanitized. Images stay local; React renders all model text as text, not HTML.

Use a same-origin reverse proxy that removes /api, HTTPS, private backend binding, authentication, rate limits and spend controls before public deployment. Python requirements are bounded, not a lockfile.

ComparisonService analyzes the validated source once with nlp_service.analyze_text. PromptService selects bounded evidence and prepares primary/alternative system and user messages. After both generation workers finish, writing_quality.analyze_candidates inspects successful drafts, compares a pair when available and discards its request-local reports. The Judge receives the original validated request and anonymized drafts. The optional spaCy experiment is archived in nlp_experiment.py. See development/day-03.md for fallback, timing and profile lifetimes.

## Provider references
- [Groq API reference](https://console.groq.com/docs/api-reference)
- [Groq models](https://console.groq.com/docs/models)
- [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output)

## Code organization
backend/main.py assembles routers from backend/routes. Request and response schemas live in backend/schemas; provider, prompt and comparison logic stays in backend/services. Frontend styles live in frontend/src/styles. Tests are grouped by runtime under tests/backend, tests/frontend and tests/browser. See [project structure](STRUCTURE.md) for the complete tree.

## Day 1 foundation
Configuration lives in backend/core/config.py. Root .env loads once without overriding process variables; uncached accessors normalize blank model settings. Requests receive a server UUID in X-Request-ID. Middleware resets context in finally, while each generation worker runs in its own copied context. Safe JSON events record operation durations and classified failures without payloads or exception messages; model identities are fingerprints.

Posts remain bounded to 12,000 characters; structured judge JSON is bounded to 401,056 serialized characters before schema and candidate-ID validation. ComparisonResponse validates nonempty/unique candidates, reference and post consistency, review/status relationships and deterministic totals. No API body fields changed. Public exposure is prohibited pending authentication, authorization, request limits, rate limits, quotas and spending controls.

## Day 2 final architecture

BrowserRouter -> AppLayout shared shell -> mounted Overview and Studio, functional Appearance and five
planned routes. useStudioSession owns shared in-memory values; Studio owns request
lifecycle refs. Brief transfer validates/confirms and changes only idea, never calls
providers. LocalStorage contains the theme and precision cursor preferences. Explicit saves use PostgreSQL as described below.
Native dialogs own modal focus; a hidden opener falls back to main on closure.
Command selection scrolls into view; keyboard input suppresses decorative motion.

Docker runs Node 24/Vite and Python 3.13/FastAPI as non-root users. Frontend alone is
published on 127.0.0.1:5173; /api forwards over internal networking and strips its
prefix. Provider credentials enter backend only. Browser tooling is a separate image.
See development/day-02.md Phase D for final evidence and limitations.

## Final Day 2 frontend architecture

`main.jsx` mounts BrowserRouter > AppLayout. AppLayout owns one useStudioSession;
Studio and Overview stay mounted behind hidden wrappers. Route changes reveal a view
without replacing the request controller, selected candidate, image URLs or draft.
Routes remain flat; no Outlet or React Context is used. PlannedPage and Appearance
are route elements. Header, QuietDock, mobile navigation and native dialogs are shared.

```
BrowserRouter
  AppLayout — useStudioSession
    QuietDock / Header / MobileNavigation
    main
      App (Studio, kept mounted) -> PostPreview, JudgePanel, UI primitives
      Overview (kept mounted) -> Honeycomb, composer, five suggestions
      Routes -> Appearance / PlannedPage / 404
    CommandPalette -> Modal
```

`theme-init.js` applies an allowlisted localStorage preference before React/style paint.
`theme.js` updates the root data-theme attribute and notifies Appearance through
useSyncExternalStore. CSS custom properties recolor existing DOM/SVG; changing theme
has no dependency on generator effects. Blocked storage falls back to a visit-local
choice; invalid stored values default to Midnight Steel.

`EnergizedSurface` owns the two approved path geometries and static gradient/filter
layers. Callers own data-energy states. SVG IDs use useId to avoid collisions.
Decorative layers ignore pointer events and accessibility traversal. Honeycomb uses
percentage positions on desktop and a mobile grid; a transparent clipped hit region
keeps corner space from intercepting clicks. GeometricIllustration supplies seven
original constructions, reused on planned pages and Appearance previews.

QuietDock has one engaged index and one visible label, keyboard arrow handling and
cleanup for blur/resize/drag. CSS opacity transitions dim surrounding icons without
moving them. Input-mode and reduced-motion rules remove geometric movement. Modal
uses the native top layer, focus wrapping, Escape, scroll lock and visible-trigger
focus restoration; backdrop dismissal uses bounds so interior padding is safe.

Images remain browser object URLs and are never uploaded to providers. The final
review changes no backend/API contracts. See DESIGN.md for material values and
trade-offs; development/day-02.md for separately recorded verification and limitations.

## Day 4 Batch 3 writer composition

Each synchronous worker enters configured_model and runs one RunnableSequence over its prompt. Message conversion supplies the owned chat model, then the response stage extracts reported counts, validates completion and content, and returns the bounded draft. Cleanup covers all three stages. The comparison executor and native Judge continue to own their existing workflow responsibilities. See the Batch 3 section of development/day-04.md.

## Day 4 Batch 4 Judge decision

The Judge retains native Google schema-constrained generation. The evaluated LangChain 4.2.0 helper parses before it returns raw output for inspection. Native execution lets PostWave check completion and the serialized Judge bound first. Both comparison and manual review share ScoreService, its candidate-ID checks and deterministic scoring. Numeric Judge usage joins existing safe operation diagnostics. See the Batch 4 assessment and examples in development/day-04.md.

## Day 7 editor refinement

Studio snapshots the generation brief, candidate ID, editor text and revisions. POST /refine validates bounds and chooses the existing server-owned candidate mapping. The separate compiled graph analyzes the source once, passes source entities into editor diagnostics, selects intent-relevant guidance and exact-text review comments, and renders system and human messages. Its single writer step uses the configured LCEL worker. Completion validation and optional grounding advisories produce a preview. There are no fallback writers, graph retries, Judge evaluations or checkpoints on this path.

Studio checks ticket identity before presentation and acceptance. Reset, navigation, candidate switches and edits invalidate pending tickets. Acceptance updates the editor and marks feedback stale; both original candidates stay available. Manual review remains a separate endpoint. See the [Day 7 implementation record](development/day-07.md).
## Studio generation transport (Day 8)

Studio sends a validated JSON brief in a POST body through Vite's /api proxy to /generate-post/stream. FastAPI returns text/event-stream, no-store, X-Accel-Buffering: no and the middleware request ID. The JSON /generate-post route and its 502/503 mappings remain available. Each submission invokes the same production graph once.

Preparation and synchronous parallel writer nodes produce custom milestones during execution. The async consumer assigns request-local sequence numbers and filters state updates to the validated comparison. The join preserves candidate order independent of arrival order. Each writer gets one attempt; one or two surviving drafts use one native Judge attempt. Zero drafts skip evaluation. Classified Judge failures preserve unranked drafts; unexpected defects fail the run. Terminal success alone carries draft content.

The browser decodes UTF-8 incrementally, validates each event against its request and preceding state, and commits the comparison after clean EOF if the operation still owns Studio. The frame limit is 1,048,576 UTF-16 code units. Reader cancellation, HTTP iterator closure and graph iterator closure release asynchronous resources. Synchronous provider calls already in flight can continue. There is no automatic replay. SSE reports workflow milestones, not generated tokens; earlier feedback improves perceived responsiveness without shortening provider execution. Checkpointing, interrupts and thread resumption are confined to the offline example.

## Day 9 local persistence

Studio and Library call /api/drafts through loopback Vite. FastAPI validates the local workspace boundary and typed payloads. Synchronous handlers inject a request-scoped Session. The service owns one transaction per operation. Repository statements use the shared bounded engine pool and Psycopg over db:5432. Compose waits for database health and migration success. Alembic owns schema evolution. Database work is independent of provider workflows and LangGraph.

Drafts own original candidates, saved revisions and exact-text review snapshots. A retry key plus an initial payload digest protects creation. Conditional writes check the expected draft version. Revision numbers track writing changes independently of title and review updates. A restore locks the draft, verifies its version and the revision's parent, copies the writing snapshot and appends a revision in one transaction. Identical state is a no-op. Matching feedback requires equal text, source, style and audience. All child rows cascade on draft deletion. See the [schema and migration record](development/day-09.md).

The local bootstrap role needs least-privilege replacement before shared deployment. Authenticate users, assign existing drafts explicitly and enforce owner scoping on every parent and child operation before remote access. Local-only access, browser-only images and deferred autosave and production checkpointing remain the operating boundaries.

## Day 10 — Local Brand DNA

The application remains one trusted local workspace. Alembic 0002 creates brand_dna with a unique slot constrained to 1. UUID, version, enabled state, name and updated_at are relational. Validated JSONB holds schema version, optional background, explicit choices, approvals and numerical evidence. There is no sample archive. PUT creation uses insert-on-conflict. Replacements, toggles and deletes compare identity and version atomically. A recreated profile cannot satisfy a stale write for the old UUID.

AppLayout keeps BrandWorkspace mounted so ordinary navigation preserves its form. BrandSamples owns its temporary text and invalidates in-flight analysis when edited. The client uses GET, PUT and DELETE /brand-dna plus POST /brand-dna/analyze under the existing /api proxy. All use the local workspace guard. Anonymous profile identifiers do not confer authority. Synchronous analysis uses the shared surface tokenizer and linguistic measurements without a database session. Feedback remains local until explicit Save. No background draft scanning or autosave.

Generation opts in with personalize and distinguishes intentional style via style_explicit. The async route awaits a worker-thread read. The session closes before graph execution. The resolver orders request choices, explicit profile choices, confirmed suggestions and defaults. Source evidence and output constraints remain mandatory. The existing preparation node filters the immutable snapshot once and renders both writer directions. Only selected voice fields go in untrusted human JSON. No onboarding information, pending inference, sample text or raw evidence goes to providers. Approved expressions can be sent. Application diagnostics exclude payloads. Keep tracing disabled.

The comparison optionally includes applied_style in JSON or completed SSE only. Day 9 comparison_meta retains this generation's profile UUID, version, schema version, style intent and applied choices. Restoring an editor revision leaves the comparison intact. Refinement checks the active identity and enabled flag, then filters historical values for the current edit. Old drafts never acquire new profile values. Reset leaves saved comparisons alone. Storage failures before provider execution return a sanitized 503. No automatic replay. Two parallel writers and at most one native Judge remain the generation budget. Refinement has at most one selected writer and no automatic Judge. See [Day 10](development/day-10.md).
