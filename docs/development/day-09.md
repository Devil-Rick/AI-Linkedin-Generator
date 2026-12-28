# Day 9 · Batch 0 design for approval

Day 8 is committed at 2ac7c67 on feature/day-06-langgraph-integration. Three frontend stylesheets (app, editorial and shell) have local edits and day-08-screenshots is untracked. Preserve all four. The roadmap specifies SQLite plus users and profiles. The current brief explicitly selects PostgreSQL and local-only access. Defer identity and Brand DNA until their milestones.

## State and storage

AppLayout owns useStudioSession and keeps Studio mounted. Refresh loses idea, style, audience, post, comparison, manual review and preview images. App separately owns selectedId, editor version and refinement acceptance. Persist current form values separately from the immutable PostRequest captured at generation. A manual draft can have an incomplete form and zero candidates. Capture the selection even after the writer edits its text. Keep candidate order, recommendation, Judge availability, warnings and provenance so partial generations reopen faithfully.

Reconstruct preview, counts, comparison panels, current review applicability and sourceKey. Keep the browser edit counter separate from database version. Pending refinement preview, operation, busy state, controllers, progress events, touched fields, notices, errors, manual editor visibility, navigation, palette search, Overview starter input/selection, hover/focus and dialogs are temporary. Keep appearance preferences in their existing client mechanism. Image previews use revocable object URLs, up to four JPG/PNG/WebP files of 5 MB each. Save neither files nor URLs nor filenames. Explain preview lifetime beside the picker and clear previews when opening another draft.

## Proposed schema

All identities are server-generated UUIDs. All recorded times use timestamptz. Required unless marked optional.

| Table | Columns and constraints |
|---|---|
| drafts | id PK, create_key UUID UNIQUE, initial_payload_digest, title (trimmed, 1–160), current_source, audience, style, editor_text (1–12000, preserve whitespace), generation_brief JSONB optional, comparison_meta JSONB optional (recommendation, selection at generation, warnings, Judge model/status), selected_slot optional, version bigint positive initially 1, created_at, updated_at |
| draft_candidates | id PK, draft_id FK, slot (original API id), ordinal, provider, model, original_text. UNIQUE(draft_id,slot) and UNIQUE(draft_id,ordinal). Immutable. Deferred composite FK from drafts(id,selected_slot) to candidate(draft_id,slot) prevents cross-draft selection. |
| draft_revisions | id PK, draft_id FK, number positive, exact editor_text, source/audience/style snapshot JSONB, selected_slot optional, origin (initial/edit/refinement/restore), created_at. UNIQUE(draft_id,number). Composite candidate FK for selection. Immutable. |
| draft_reviews | id PK, draft_id FK, optional candidate_slot with same-draft composite FK, exact reviewed_text, reviewed_brief JSONB, judge_model, status, validated feedback JSONB optional, overall_score optional, created_at. Require feedback and bounded score for reviewed status and neither for unavailable. |

All child draft foreign keys cascade on explicit draft deletion. Order Library by (updated_at DESC,id DESC) with matching index. Revision uniqueness serves ordered history. Index reviews by (draft_id,created_at). Search literal title/editor substrings using escaped bound ILIKE patterns. A scan is acceptable for a local library. Use columns for predicates, identity, relations and concurrency. Use bounded schema-validated JSONB for structured snapshots consumed together, including CandidateReview. Preserve the existing score calculation. A generation has one saved draft root per explicit creation; comparing a new pair starts a distinct unsaved session after protecting edits.

```mermaid
erDiagram
    DRAFT ||--o{ CANDIDATE : preserves
    DRAFT ||--|{ REVISION : records
    DRAFT ||--o{ REVIEW : collects
```

## Storage and access

Use synchronous typed SQLAlchemy 2.x, Psycopg 3 binary and Alembic 1.x. Dedicated synchronous FastAPI CRUD handlers can run blocking work in FastAPI's worker pool. Generation, SSE and refinement retain their current async lifecycles. Async SQLAlchemy would add an await-based session lifecycle without a measured need. Resolve exact compatible wheels in the Python 3.13 Docker image against constraints-docker.txt, inspect dependency diff and run pip check. Select a supported PostgreSQL 17 Alpine patch and pin its verified image digest during Batch 1. Exact pins are pending resolution.

Compose: db on private internal network shared with backend, named data volume, no ports, pg_isready health check. Retain backend egress for existing provider workflows. Bind only frontend to 127.0.0.1:5173. Build postgresql+psycopg URL with SQLAlchemy URL.create from environment credentials, host db, internal port 5432. Require locally supplied password. One engine and bounded pool per process, one session per request via yield/finally close. Service owns begin/commit/rollback. Serialize response before closing session and return success only after commit. Sanitize failures without logging SQL parameters or content. After Batch 2 use one migration job between healthy db and backend startup. No create_all.

Single trusted local workspace. Gate routes behind explicit local storage configuration. Accept mutating browser requests only from the configured local origin, require JSON for payloads, validate Host at the browser entry point, avoid permissive CORS and external proxies/tunnels. Loopback does not isolate local OS users. Before remote access, require authenticated identity, migrate drafts to a non-null owner FK via explicit local import/assignment, scope every query and child operation to that owner, scope idempotency keys and indexes, and verify tenant isolation.

## HTTP and transactions

Browser uses /api through Vite; backend paths below omit that prefix.

| Operation | Contract |
|---|---|
| POST /drafts | create_key, title, current form, editor, optional immutable generation brief/comparison, selection and reviewed snapshots. Validate with existing PostRequest, ComparisonResponse and CandidateReview where applicable. Enforce bounds, unique slots and cross-field consistency. One transaction inserts root, candidates, initial revision and reviews. 201 returns detail/version. Retry identical create key and validated initial payload returns existing resource (200); different payload returns 409. Retain initial digest across later edits. |
| GET /drafts | q (max 160), limit (default 20, max 50), offset (nonnegative, max 10000). Return summaries with id, title, preview, updated_at, review state, version and has_more. |
| GET /drafts/{id} | Return form, editor, comparison with candidate provenance, selection, review applicability and version. Missing resource 404. |
| PATCH /drafts/{id} | expected_version plus changed editable fields and optional review snapshot. Conditional update by id/version, increment version and updated_at once. Append revision for changed writing content/context/selection; rename or review alone needs no text revision. No-op leaves version stable after verifying it. Return detail (200), missing (404), stale (409), invalid (422). |
| DELETE /drafts/{id} | Require expected_version query, conditional delete in transaction after UI confirmation, return 204 or 404/409. |
| GET /drafts/{id}/revisions | Bounded paginated history with preview; GET individual revision for full text. |
| POST /drafts/{id}/revisions/{revision_id}/restore | Require expected_version. Load same-draft snapshot, copy to current state, append new restore revision and increment version atomically. Return detail. |

Match reviews using exact editor string and validated review brief, including audience/style. Never trim editor text to make a score match. Retain older reviews as history. Preserve unavailable status when no review was produced. Validate restored feedback as local saved application data; browser-submitted snapshots are not authenticated provider attestations.

## Studio and Library

Explicit Save snapshots payload, active draft identity and edit counter. Disable repeat submission and retain the creation key across uncertain responses. Apply committed identity/version only to the matching session. Mark clean only when the currently displayed data equals the acknowledged snapshot; edits during save remain dirty. On ambiguous PATCH failure refetch and reconcile before retry. On 409 retain local edits and offer reload after confirmation or Save as new. Guard Open, New, replacement generation and tab close with unsaved work. Restore through one coordinated state reset, invalidate outstanding tickets, hydrate without submitting generation or manual review.

Activate existing /library using existing design tokens and controls. Show title, short preview, modified time, review status, search, Open, Rename and confirmed Delete. Distinguish first-use empty, no matches, loading and retryable error. Use single-column mobile actions and reduced-motion behavior. No keystroke autosave.

## Implementation sequence and files

1. Compose, backend requirements/constraints, backend/core/database.py and configuration. Prove synthetic connectivity in Docker.
2. backend/models/draft.py, backend/migrations/ and Alembic config. Review initial DDL. In Docker use alembic upgrade head and alembic current; demonstrate downgrade base and re-upgrade exclusively on a separate disposable database.
3. backend/schemas/draft.py, repositories/drafts.py, services/drafts.py, routes/drafts.py and main router registration. Verify conditional writes, rollback and idempotency.
4. frontend/src/lib draft API and session hook, App.jsx and existing routing, components/library and Studio controls. Verify save/open and dirty-state races.
5. Revision inspection/restore and one consolidated Docker pass with synthetic providers and provider network access blocked. Cover restart without volume deletion, migrations, CRUD/search, conflict, rollback, reviews, generation/SSE/refine/manual review and desktop/mobile. Update architecture, roadmap, README and persistence-specific design rules at closure.

Only Batch 0 documentation has been prepared. No dependency resolution, installation, migration, application change or runtime verification. Proposed eventual commit: feat: persist versioned Studio drafts and activate the local Draft Library.

## Batch 1 · Implemented and verified

Batch 0 approved. Selected PostgreSQL 16 Alpine per Batch 1 preference. The pinned Docker image postgres:16-alpine@sha256:721873c34ceb9f8d8fc265984940dc982404c105f19ad51be9fdc5970a6080ea ran PostgreSQL 16.15. Compose creates the internal database network and postgres_data volume. Only the backend joins both application and database networks. Backend startup waits for the TCP readiness check. Frontend retains its existing health dependency and loopback port. PostgreSQL initialization uses the local ignored .env password. Keep that password with the volume; changing the environment alone does not rotate a database role password. The initial local role is the image bootstrap administrator. Revisit role privileges before any shared deployment.

Reviewed a Docker pip dry run before installation. Six additions: SQLAlchemy 2.1.10, psycopg 3.3.10 with psycopg-binary 3.3.10, alembic 1.20.1, Mako 1.4.3 and MarkupSafe 3.0.4. All 63 installed distributions listed in constraints matched their exact versions; pip check passed. Previous constraints were preserved.

### Reproduce in PowerShell from the repository root

Set POSTGRES_PASSWORD in the ignored .env before starting a fresh installation. This checkout already has a local value. In commands using psql, substitute the configured database/user if overriding the postwave defaults.

```powershell
docker image inspect postgres:16-alpine --format '{{index .RepoDigests 0}}'
docker run --rm postwave-backend python -m pip install --dry-run 'SQLAlchemy>=2,<3' 'psycopg[binary]>=3,<4' 'alembic>=1,<2' -r backend/requirements.txt -c backend/constraints-docker.txt
docker compose config --quiet
docker compose up -d --build --wait
docker compose exec -T backend python -m pip check
docker compose exec -T backend python -m backend.examples.database_session
docker compose exec -T db psql -U postwave -d postwave -Atc "SELECT version(), system_identifier FROM pg_control_system()"
docker compose up -d --no-deps --force-recreate --wait db
docker compose exec -T db psql -U postwave -d postwave -Atc "SELECT system_identifier FROM pg_control_system()"
docker compose exec -T backend python -m backend.examples.database_session
docker compose ps
```

Observed the same cluster identifier, 7721412495787208739, across database container replacement. The backend demo passed before and after replacement, including the assertion of zero checked-out connections. All three Compose health checks passed. PostgreSQL had no host port binding. The example writes only to a connection-private temporary table. No provider request, production table, migration or CRUD route was needed.

Changed files: compose.yaml and .env.example (local startup contract), backend/requirements.txt and backend/constraints-docker.txt (pins), backend/core/config.py (structured URL), backend/core/database.py (pool and sessions), backend/main.py (lifespan), backend/examples/database_session.py (runnable walkthrough), and both Day 9 records. Existing unrelated changes remain outside Batch 1. Proposed batch commit: feat: establish local PostgreSQL connectivity for PostWave.

## Batch 2 · Schema implemented

Batch 1 approved. The authoritative definitions are backend/models/draft.py and the reviewed migration backend/migrations/versions/0001_initial_drafts.py. The four tables implement the Batch 0 column inventory. draft_reviews additionally has nullable revision_number, scoped by draft_id to a unique saved revision. Candidate and revision links can be absent when reviewing manually edited text before its first save. Exact text and validated reviewed_brief are required independently of links. No production draft rows were inserted during verification.

```mermaid
erDiagram
    drafts ||--o{ draft_candidates : owns
    drafts ||--o{ draft_revisions : owns
    drafts ||--o{ draft_reviews : owns
    draft_candidates o|--o| drafts : selected_by
    draft_candidates o|--o{ draft_revisions : selected_at_save
    draft_candidates o|--o{ draft_reviews : reviewed_candidate
    draft_revisions o|--o{ draft_reviews : reviewed_revision
```

Each child has a non-null parent UUID with ON DELETE CASCADE. Composite foreign keys include the owning draft in candidate selection and review associations. A null optional component permits manual writing. The selected-slot constraint is initially deferred so a transaction can add the draft before its candidates. Review status enforces the score/feedback presence and 1–10 range. The modified/time and review/time indexes support ordered lists; PostgreSQL can scan the former backward. Candidate ordinal and revision number already have per-draft unique indexes.

**Service responsibilities for Batch 3.** Create a candidate or revision once. Expose no edit operation on either. A rename changes draft metadata only; a restore inserts a new numbered snapshot. Validate form/comparison structures against their intended contracts at the save boundary (a manual form may be incomplete). Compute overall_score from CandidateReview.scores.overall(), check slot consistency, and compare both reviewed text and brief before presenting feedback. Increment version via a conditional write in the same transaction. The database cannot infer a meaningful edit, and a version column alone does not implement conflict handling. Database administrators can still update historical rows directly.

### Migration procedure and evidence

Run commands from the repository root. The normal Compose startup runs a one-shot migrate service after db becomes healthy and gates backend startup on its success. The job shares the backend image and uses the central structured URL.

```powershell
docker compose up -d --wait backend
docker compose exec -T backend python -m alembic -c backend/alembic.ini upgrade head
docker compose exec -T backend python -m alembic -c backend/alembic.ini current
docker compose exec -T backend python -m alembic -c backend/alembic.ini history
docker compose exec -T backend python -m alembic -c backend/alembic.ini check
docker compose exec -T db psql -U postwave -d postwave -c '\d+ draft_reviews'
```

For a future change, edit the mappings, start from a development database at the previous revision, generate a new revision, inspect its Python upgrade/downgrade and run it on disposable data first. The explicit writable mount is for authoring revisions; the normal backend mount stays read-only.

```powershell
docker compose run --rm --no-deps -v ./backend/migrations:/app/backend/migrations:rw backend python -m alembic -c backend/alembic.ini revision --autogenerate -m "describe change"
```

For this batch the generator used --rev-id 0001 -m initial_drafts. Review found the generated selection FK needed an explicit create_foreign_key after both tables and drop_constraint before dropping candidates. Reviews are created after revisions to support the optional revision link. Downgrade removes reviews first.

Disposable verification used postwave_b2_lab_201552, created separately with createdb. Only that database ran the destructive demonstration. These commands assume the lab exists:

```powershell
docker compose exec -T -e POSTGRES_DB=postwave_b2_lab_201552 backend python -m alembic -c backend/alembic.ini upgrade head
docker compose exec -T -e POSTGRES_DB=postwave_b2_lab_201552 backend python -m alembic -c backend/alembic.ini downgrade base
docker compose exec -T -e POSTGRES_DB=postwave_b2_lab_201552 backend python -m alembic -c backend/alembic.ini upgrade head
docker compose exec -T -e POSTGRES_DB=postwave_b2_lab_201552 backend python -m unittest discover -s tests/backend -p test_draft_schema.py
```

Both databases reported clean Alembic comparisons. The persistent database reported 0001 (head); catalog inspection found one primary key per table and respectively one, one, two and three foreign keys on drafts, candidates, revisions and reviews. The disposable ORM check passed for manual and generated drafts, JSONB readback, parent/child traversal, invalid selection, wrong-parent review, duplicate slot/order, invalid revision number and database cascade. The lab remains available. The migration job exited successfully and the backend reported healthy. No live generation or frontend verification was needed for this batch.

Inventory: compose.yaml (startup ordering), backend/models/draft.py (typed storage), backend/alembic.ini and backend/migrations/ (discovery, revision template and initial DDL), tests/backend/test_draft_schema.py (isolated synthetic exercise), and both Day 9 records. Proposed batch commit: feat: model draft history and migrate the local PostgreSQL schema.

## Batch 3 · Local CRUD API

Batch 2 approved. The local Vite proxy exposes these backend routes under /api. The backend and database have no host port bindings. Compose opts into the single trusted local workspace with POSTWAVE_LOCAL_DRAFTS=1. The router checks Host, Origin when present, and cross-site browser metadata. These checks supplement loopback binding; they do not authenticate local processes or protect deployments behind external tunnels. All local clients share one library.

| Request example | Result |
|---|---|
| POST /drafts with the JSON below | 201 saved detail; replay the same validated payload/key for 200 and the current saved version |
| GET /drafts?q=notebook&limit=10&offset=0 | items, limit, offset and has_more; summaries carry version, preview, modification time and review state |
| GET /drafts/{id} | Current form and editor, original comparison/brief, selected slot, latest revision, exact applicable review and version |
| PATCH /drafts/{id} with {"expected_version":1,"title":"Renamed"} | 200, version 2, still revision 1 |
| PATCH /drafts/{id} with {"expected_version":2,"editor_text":"Second saved paragraph."} | 200, version 3, revision 2 |
| DELETE /drafts/{id}?expected_version=3 | 204 and database cascades |

```json
{"create_key":"35d8ad98-b0c6-455b-9c21-35c004039660","title":"Notebook","editor_text":"First saved paragraph.","form":{"learning_text":"","audience":"","style":"Practical"}}
```

On generated creation, add generation_brief (PostRequest) and comparison (the validated comparison response). Supply selected_slot if the user selected another original. The current form can differ from generation_brief. The optional review snapshot has reviewed_text, reviewed_brief, judge_model, status and optional CandidateReview feedback. Status and feedback must agree. Stored historical judgments come from the local client; PostWave validates their structure and computes the aggregate without contacting the Judge. Original candidate scores are available within comparison; only current_review is feedback on the current form and text.

A conflicting creation key or stale expected_version returns 409; the latter includes detail.current_version. Missing draft is 404; invalid input is 422; rejected browser origin is 403; storage failure is 503. Request IDs remain available in X-Request-ID. The service builds a detached response inside the transaction and sends it only after successful commit.

The list uses a single statement with correlated review lookup, bounded projections and a 160-character preview. Case-insensitive literal substring search escapes wildcard characters. Limit is 1–50, offset 0–10000. Offset pages can shift if another client changes the ordering between requests. Each detail read holds a short shared parent-row lock across its related reads so it sees a coherent aggregate. Patch takes an exclusive parent lock to classify changes and number revisions, then executes a version-qualified UPDATE. No-op and review-only saves avoid duplicate content history. Revision listing and explicit restore remain Batch 5 work. Creation keys live with their draft; deleting the draft also removes its retry record.

Changed: backend/schemas/draft.py (wire contracts), backend/repositories/drafts.py (queries), backend/services/drafts.py (transactions, revisions, snapshots), backend/routes/drafts.py and backend/main.py (local sync routes and sanitized validation), compose.yaml (local opt-in), tests/backend/test_draft_crud.py and these learning records. Existing ORM schema, generation workflows and frontend code required no changes.

### Docker verification

```powershell
docker compose run --rm --no-deps -e POSTGRES_DB=postwave_b2_lab_201552 -e POSTWAVE_LOCAL_DRAFTS=1 -v ./tests:/app/tests:ro migrate python -m unittest discover -s tests/backend -p test_draft_crud.py
docker compose up -d --wait backend
```

The synthetic HTTP exercise passed on the database-only internal network. Simultaneous creates returned 201/200, simultaneous edits 200/409. It covered literal search and pagination, generated and manual detail, candidate preservation, rename, content revision, manual review, audience-only staleness, redundant saves, stale deletion, rollback after an injected related-write failure, cascading deletion and zero checked-out connections. Provider workflow entry points recorded zero calls. A read-only GET through the running Vite proxy returned 200, a request ID and the expected items collection. Persistent user data was not used for write verification. Proposed commit: feat: add transactional local draft CRUD with versioned saves.

## Batch 4 · Studio persistence and Draft Library

Batch 3 approved. Studio keeps useStudioSession as the owner of brief, editor, candidates and manual review. App retains the existing generation/refinement ownership counters. useDraftStorage owns only persistence identity, acknowledged snapshot, retry payload and save request. New post in the dock and Start fresh use the replacement guard. Successful regeneration starts a separate unsaved identity. Overview can still transfer just the source brief. No saves run on keystrokes.

The initial title is the first line of the editor (up to 100 characters); rename is available in Library. An active saved draft is addressable at /studio?draft=UUID. Opening it restores source, preferences, original comparison and brief, current selection, editor and feedback. A small additive detail-response field, latest_manual_review, lets Studio restore a stale manual assessment separately from current_review. Older assessments remain in PostgreSQL. Feedback is shown as applicable only for matching text and brief. Candidate scores stay with their originals. Draft images, prompts, graph state and temporary UI flags are excluded.

The Library queries eight summaries at a time. Search matches titles and editor text on the server. The summary API supplies no revision count, so none is displayed. A conflict requires an explicit decision to keep/copy local text or open the newer saved version. A failed replacement save leaves the dialog and editor intact. Retry identity lasts for the current tab session; a refresh during an unconfirmed first save loses the browser retry payload. The Library can be searched to recover a committed draft.

### Implementation inventory

- frontend/src/lib/drafts.js and useDraftStorage.js: validated REST client, capture/restore mapping, save identity and retry lifecycle.
- frontend/src/App.jsx: guarded replacement, explicit Save, hydration and feedback selection; existing generation and editor actions remain in place.
- frontend/src/components/DraftLibrary.jsx and draft-library.css: list, search, pagination, rename/delete dialogs and responsive layout.
- frontend/src/components/layout/AppLayout.jsx, QuietDock.jsx and navigation.js: activate the existing route and distinguish New post from ordinary Studio navigation.
- backend/schemas/draft.py and backend/services/drafts.py: include latest historical manual review in draft detail. No migration.
- tests/browser/day09-library.mjs and docs/development/day-09-screenshots/: browser exercise and actual captures. DESIGN.md records the persistence interaction rules.

### Docker exercise

Used a separate postwave_day09_b4_visual database on the local Compose PostgreSQL service. The fixture backend ran on the internal database network only. Vite and Chromium shared its network namespace; no fixture ports were published. The existing Day 8 fixture substitutes synthetic writer output and an unavailable Judge. The three AI workflow requests observed were explicitly triggered generation/SSE, refinement and manual review. Save/open/search/rename/delete issued zero AI workflow requests.

Representative commands from the repository root, using an unused lab database and container names for a new run:

```powershell
docker compose exec -T db createdb -U postwave postwave_day09_b4_visual
docker compose run --rm --no-deps -e POSTGRES_DB=postwave_day09_b4_visual migrate python -m alembic -c backend/alembic.ini upgrade head
docker compose run -d --name postwave-b4-fixture --no-deps -e POSTGRES_DB=postwave_day09_b4_visual -e POSTWAVE_LOCAL_DRAFTS=1 -e PYTHONPATH=/app -v ./tests:/app/tests:ro migrate python tests/browser/day08_fixture.py
docker run -d --name postwave-b4-vite --network container:postwave-b4-fixture -e BACKEND_PROXY_TARGET=http://127.0.0.1:8000 -v ./frontend/src:/workspace/frontend/src:ro postwave-frontend npm run dev -- --host 127.0.0.1 --port 5173
docker run --rm --network container:postwave-b4-fixture -v .:/work -w /work postwave-day06-browser node tests/browser/day09-library.mjs
docker compose exec -T frontend npm run build
```

Passed manual and generated saves, refresh/open, edit and save, debounced search, pagination, rename, delete cancellation and confirmation, stale audience feedback, preservation of original candidates, conflict inspection/cancellation, and Save/Discard/Cancel replacement. Held an actual committed response to check duplicate-click suppression and edits during save. Dropped another committed response and retried after editing: the same UUID advanced to version 2. Desktop 1440x960 and mobile 390x844 rendered without horizontal overflow. Eight PNGs cover Studio and Library in both themes. Verification used synthetic drafts; previous unrelated stylesheet edits were preserved. Revision browsing and restore remain Batch 5. Proposed commit: feat: save Studio sessions and open drafts from the local Library.

## Batch 5 and final Day 9 closure

Day 9 replaces the planned SQLite store with PostgreSQL. The Batch 2 diagram and migration 0001 define the final four-table schema. Batch 1 records all six package versions and the PostgreSQL image digest. Normal Compose startup applies upgrade head; use the Batch 2 commands for current, history and check. No further migration was required.

GET /drafts/{draft_id}/revisions returns newest-first summaries with UUID, number, origin and timestamp, current_number and has_more (default 10, maximum 50). GET /drafts/{draft_id}/revisions/{revision_id} returns the saved text, form, selection and revision metadata. POST to the same resource with /restore and {"expected_version":5} returns committed draft detail. A foreign or missing revision returns 404. An outdated version returns 409, even for an otherwise identical restore.

Restoration copies editor text, source, audience, style and selected candidate. Title, original brief, provider metadata, original candidates and all intervening history stay intact. A changed restore increments version and appends origin restore. Equal state leaves both counters intact. The service reuses the matching historical assessment. The Studio dialog previews without writing, warns before discarding unsaved edits and applies only a confirmed response. New generation clears the previous draft's restored feedback reference.

### Consolidated Docker verification

Used isolated Compose project pw9final and database postwave_b2_lab_final. PostgreSQL reported healthy, Alembic current returned 0001 (head), check reported no operations. Two focused schema and CRUD tests passed, including concurrent requests, candidate ownership, session return, injected rollback during creation and restoration, cross-draft rejection, exact review recovery, no-op restoration and preservation of intervening snapshots. Chromium exercised manual save, refresh, desktop preview and cancellation, mobile confirmation and history, search, rename and delete through Vite. Synthetic SSE progress, generation, refinement acceptance and manual review ran with an unavailable Judge. Scored feedback was exercised using structured backend fixtures. Persistence produced zero provider workflow requests. After an ordinary database restart the generated draft returned HTTP 200 at version 2 with both originals. Production frontend build passed with a Browserslist data-age warning. No live provider verification.

### Proposed commit inventory

- Root: .env.example, compose.yaml, README.md.
- Backend: requirements.txt, constraints-docker.txt, main.py, core/config.py, core/database.py, examples/database_session.py, models/draft.py, alembic.ini, migrations/env.py, migrations/script.py.mako, migrations/versions/0001_initial_drafts.py, schemas/draft.py, repositories/drafts.py, services/drafts.py, routes/drafts.py.
- frontend/src: App.jsx, lib/drafts.js, lib/useDraftStorage.js, components/DraftLibrary.jsx, components/DraftHistory.jsx, components/draft-library.css, components/layout/AppLayout.jsx, components/layout/QuietDock.jsx, components/layout/navigation.js.
- Tests: tests/backend/test_draft_schema.py, tests/backend/test_draft_crud.py, tests/browser/day09-library.mjs, tests/browser/day09-history.mjs.
- Documentation: docs/ARCHITECTURE.md, docs/DESIGN.md, docs/PostWave_AI_Master_Roadmap.md and both Day 9 development records.

Exclude screenshots, temporary artifacts, secrets and pre-existing changes in app.css, editorial.css and shell.css. Proposed commit message: feat: persist local Studio drafts with PostgreSQL, Library and revision history

Local clients share one workspace. Authentication and authenticated ownership remain pending. Restrict the bootstrap application role before any shared or public deployment. Image attachments are ephemeral. Autosave and production LangGraph checkpointing remain deferred. Refresh during an unconfirmed first save loses the browser retry payload; look for a committed copy in Library. Historical reviews are client-supplied snapshots. Day 10 remains pending approval and covers Brand DNA onboarding, role, industry, goals, audience, voice, content pillars, optional writing samples and editable profile context for generation.
