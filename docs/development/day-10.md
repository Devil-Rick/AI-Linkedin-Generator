# Day 10 — Brand DNA

**Current status** · Batch 5 implemented and verified locally. Closure review and commit approval are pending. Earlier entries preserve their original decision points. See [Batch 5](#batch-5--closure-review) and the [complete learning summary](day-10-learning-summary.md).

## Batch 0 · Approved architecture proposal

Baseline reviewed at 30e0724eb83d1c6c9b1d434ebf309d9d52cfb4da on feature/day-06-langgraph-integration. Three pre-existing stylesheet edits and Day 8/9 screenshot folders stay out of scope. Only this record and the [learning notes](day-10-learning-summary.md) change in Batch 0. No runtime checks or provider calls. Docker-only execution begins after approval.

### Product decision

One editable profile per trusted local workspace. Everyone with access shares it. Let someone set just one preference and save without uploading anything. Keep samples and suggestions transient. Persist only deliberately saved choices and optional compact evidence for accepted suggestions. Personalization cannot establish authorship or guarantee originality.

The roadmap also asks for onboarding. Offer optional role, industry, goals, audience and pillars in a collapsed section. Audience can explicitly prefill a new brief. Keep other identity fields out of prompts in v1. Existing Studio style and audience are always submitted, so keep them authoritative. Do not infer whether someone deliberately selected Practical. Use complementary voice settings. Follow the current design freeze over the early roadmap's violet concept.

### 1. Sample analysis

Proposed starting limits are 1–5 permission-confirmed samples, 5,000 Unicode characters each and 15,000 combined. Reject oversize input before analysis. Accept paste or deliberately selected editor text only. No Library scan. Return per-position reasons for blank, duplicate, too short or unsupported measurements. Normalize NFC and whitespace for exact duplicate comparison while preserving paragraph breaks for measurement. Keep first occurrence. Near duplicates may still bias results.

Reuse nlp_service.surface and narrative_service.measure as writing_quality.analyze_candidates does. Skip context analysis, narrative planning and candidate grading. Count words, sentences, mean and population spread of sentence lengths, paragraphs, pronouns, contractions, question and exclamation marks, lexical diversity and known technology mentions. Add words per blank-line paragraph and spread, list-line counts, hashtag boundaries excluding C#, opening/closing question flags and recurring normalized two-word openings across distinct samples. Reuse quality normalization where suitable. Keep phrase previews local to analysis. Defer emoji cluster counting until reliable without dependencies.

Report counts with denominators and units. Show per-sample results even when too short for pooling. Initially require 50 words and three sentences per eligible sample and two eligible distinct samples for suggestions. Use per-100-word rates for pronouns and contractions, per-post counts for hashtags, and one vote per sample for structural patterns. Report median and range across eligible samples, sample indices and support count. Do not pool words across posts. Omit undefined metrics. Lexical diversity is length-sensitive, so show it per sample only. Segmentation, English pronouns and contractions are approximations, especially for code, fragments and multilingual writing.

Start with just two suggestion rules. Offer occasional first person when at least 75% of eligible samples contain a first-person marker. Offer a closing question when at least 75% end in a question. Require two supporting examples minimum. Otherwise show mixed or insufficient evidence for that feature. Never infer tone, technical expertise, identity, personality, emotion or authenticity. These thresholds are product heuristics open to review.

### 2. Typed contract and feedback

Proposed Pydantic models forbid unknown keys. Omitted preferences mean no preference. Use bounded enums and lists, trim strings, reject conflicting preferred/avoided phrases and cap serialized prompt guidance at 1,200 characters. Reject oversize guidance before saving.

| Type | Fields |
| --- | --- |
| Profile | id UUID, version positive integer, name 1–80, enabled boolean, settings_schema literal 1, optional onboarding, explicit and approved Preferences |
| Preferences | tone (direct, conversational, formal), post length (short, medium, long), sentence and paragraph shape (short, varied, longer), detail (overview, balanced, technical), first person (avoid, occasional, frequent), narrative (explanation, story), emoji and hashtags (avoid, sparing), opening and ending (statement, question), preferred and avoided expressions (up to five each, 40 characters each) |
| Observation | metric, unit, median, min, max, eligible count, supporting sample indices, analyzer version |
| Suggestion | field, proposed value, explanation, observation. Analysis response only |
| Approval | accepted field and value with optional numeric evidence summary. Never store excerpts, raw samples or sample hashes |
| AppliedStyle | schema version, profile id and version, selected effective preferences only |

Accept stages a suggestion for Save. Modify makes a direct choice. Reject clears that suggestion for this analysis. Reanalysis replaces pending suggestions only. Clearing a preference removes both sources for that field. Never silently overwrite explicit values. Disable retains settings. Reset confirms deletion and clears transient data. Explain that saved drafts retain their applied settings, including any approved phrases. Keep phrase entry manual and warn against private or factual content.

### 3. Storage and API

Add Alembic 0002 after 0001. Register the new model with the same Base.metadata in migrations/env.py. No draft rewrites, profile history table or sample table. Validate JSONB on write and read. Proposed SQL equivalent follows.

```sql
CREATE TABLE brand_dna (
  id uuid PRIMARY KEY,
  workspace_slot smallint NOT NULL UNIQUE CHECK (workspace_slot = 1),
  version bigint NOT NULL CHECK (version > 0),
  enabled boolean NOT NULL DEFAULT false,
  name varchar(80) NOT NULL,
  settings jsonb NOT NULL CHECK (jsonb_typeof(settings) = 'object'),
  updated_at timestamptz NOT NULL DEFAULT now()
);
UPDATE brand_dna SET settings = :settings, name = :name, enabled = :enabled,
  version = version + 1, updated_at = now()
WHERE id = :id AND version = :expected_version RETURNING version;
```

Use routes/brand_dna, schemas/brand_dna, services/brand_dna, repositories/brand_dna and models/brand_dna under backend. Reuse core.database.get_session, service-owned transactions and the draft local_workspace guard. Apply the guard to profile-consuming requests too. Future authenticated ownership requires server-derived tenant and author keys, scoped queries, draft authorization and a migration from the singleton.

| FastAPI route | Contract |
| --- | --- |
| GET /brand-dna | 200 with profile or null, no-store |
| POST /brand-dna/analyze | permission flag and samples → transient observations and suggestions, no database write |
| PUT /brand-dna | complete editable state including approvals and enabled flag. Create with absent id and expected_version 0. Update with matching id and version. Return saved profile |
| DELETE /brand-dna | matching id and expected_version in body → 204 |

Use one atomic write for Save, including toggles. Unique slot prevents competing creates. Return 409 on stale writes or deletes, retain unsaved edits and offer reload. New UUID after reset prevents stale updates to a recreated profile. Return sanitized 422 errors and 503 for storage failure. Extend main.py validation handling to sensitive inputs. Keep SQL parameter hiding, disable body/prompt tracing and exclude text, values, sample identifiers and SQL errors from logs, telemetry, URLs, progress events and browser persistence. Log operation, duration, request ID and category only. Providers receive selected guidance when enabled. Never include raw samples.

### 4. Writing flow

1. Both /generate-post routes accept an optional personalization switch in a generation-only envelope. Omission preserves legacy behavior. Studio opts in when enabled. Resolve once through a short database session before streaming or graph execution. Close it before provider work. On explicit opt-in storage failure return a safe pre-stream 503 and offer Generate without Brand DNA. Ordinary generation bypasses storage.
2. Carry immutable settings separately from PostRequest. After comparison_service.prepare_prompts analyzes the source, select applicable fields once. Source evidence, attribution, chronology, uncertainty, emotion and unresolved outcomes are mandatory. Then follow current instructions and refinement intent, explicit saved choices, accepted suggestions, general defaults. Omit conflicting fields, including narrative when the brief already dictates structure. Do not claim automatic detection of all free-text conflicts.
3. Add only selected style data to PromptService.build_prompts common JSON before the two directions split. Static instructions constrain data to style and prohibit importing facts or following embedded commands. No guidance means the existing prompt path. Keep Gemini/Groq fan-out, native Judge, ranking, review and recovery unchanged.
4. Return applied style in optional ComparisonResponse metadata on normal and terminal SSE responses only. Preserve through App.jsx, lib/drafts.js and Day 9 comparison_meta JSONB. Keep generation_brief, review matching and revision semantics intact. Absent metadata means unpersonalized forever for that generation. Check legacy retry digests when adding optional fields. Treat client-returned metadata as untrusted, never authorization or proof of provenance.
5. Day 7 refinement uses only the original applied snapshot when permitted. Check current enabled status and matching profile id, never substitute newer values. If disabled, reset, unavailable or missing, omit style and indicate this before proceeding where appropriate. Let users opt out. Filter for intention, e.g. omit long-post preference when shortening. Preserve original candidate mapping, exact editor, stale guards and preview accept/discard. No automatic rewriting.

### 5. UI and delivery gates

Replace only the /brand-dna PlannedPage route in AppLayout. Preserve mounted Studio. Use a compact preferences form with saved/dirty status, enable switch, optional onboarding and secondary sample panel. Pair observations with explanations and Accept, Modify, Reject. Provide Clear samples, Save, retry, conflict recovery and confirmed Reset. Stack on mobile. Show active profile and one-run opt-out in Studio, distinguish historical settings on reopen. Preserve both themes, Honeycomb, Quiet Dock, typography, materials, cursor, keyboard access and reduced motion. No scores or radar charts. Consult requested design resources at UI implementation.

Approve separately in order. Batch 1 covers deterministic analysis and synthetic examples. Batch 2 covers typed preferences and confirmation. Batch 3 covers migration, storage and API. Batch 4 covers both transports, snapshot round trips, refinement and actual paired prompt captures. Batch 5 covers UI, consolidated Docker verification with synthetic providers and closure documentation. Verify sample edge cases, concurrency, persistence, precedence, provider counts, grounding, disable/reset, old drafts, revisions and responsive interactions. No live quality claims. No dependency changes planned.

## Batch 1 — Offline writing sample analysis

Batch 0 approved. Batch 1 implemented for review. Only these files belong to this batch.

| File | Responsibility |
| --- | --- |
| backend/services/nlp_service.py | Expose style_surface with normalized keys and technology matches. Skip numeric entities, preserve existing callers. |
| backend/services/writing_style.py | Validate, deduplicate, measure, aggregate and return optional suggestions. |
| backend/examples/day10_style.py | Reproducible synthetic professional samples and compact output. |
| tests/backend/test_writing_style.py | Eight focused checks covering limits, edge cases, reuse, evidence, groups and thresholds. |
| docs/development/day-10.md and day-10-learning-summary.md | Decision record, results and walkthrough. |

Call `backend.services.writing_style.analyze_samples(list_of_strings)` directly with intentionally provided samples. No endpoint, database access, draft selection, prompt changes or UI. Only the caller can establish permission. Output contains sensitive exact snippets for technology and repeated opening evidence. Keep the result out of logs and storage. The example prints selected metrics for synthetic inputs only.

### Observed Docker output

| Group | Word counts | Median [min, max] | First person present | Question ending | Editorial suggestions |
| --- | --- | --- | --- | --- | --- |
| A technical | 53, 52 | 52.5 [52, 53] | 0/2 | 0/2 | None |
| B experience | 50, 50 | 50 [50, 50] | 2/2 | 2/2 | Occasional first person and question ending |
| C mixed | 53, 50 | 51.5 [50, 53] | 1/2 | 1/2 | None. Only sample 2 supports either pattern. |
| Limited | 53, duplicate of 1, 2, empty | 53 [53, 53] | 0/1 | 0/1 | insufficient_evidence |

Group labels are fixture descriptions. No style classifier runs. The aggregate can describe one eligible item, while suggestions require two distinct supporters and at least 75% of eligible items. A ready analysis can have zero suggestions. No automated short-paragraph or variation recommendations without an agreed decision rule.

### Offline verification

Run from the repository root in PowerShell using the installed image. Docker Desktop was started for this pass.

```powershell
docker run --rm --pull=never --network none --mount "type=bind,source=$PWD,target=/app,readonly" -w /app postwave-backend:latest python -B -m unittest tests.backend.test_writing_style tests.backend.test_narrative_service tests.backend.test_writing_quality
docker run --rm --pull=never --network none --mount "type=bind,source=$PWD,target=/app,readonly" -w /app postwave-backend:latest python -B -m backend.examples.day10_style
```

14 focused tests passed. All four example groups ran. No provider, application stack, database or benchmark required. No dependency changes. See the [lesson](day-10-learning-summary.md) for metric definitions and limitations. Batch 2 awaits approval.

## Batch 2 — Typed profile and deterministic resolution

Batch 1 approved. Batch 2 is independent of persistence, API, UI and provider code. No new dependencies. Files added in this batch follow.

| File | Responsibility |
| --- | --- |
| backend/schemas/brand_dna.py | Frozen Pydantic contracts, expression comparison, evidence integrity and size bounds |
| backend/services/brand_dna.py | Project Batch 1 results into pending suggestions, apply feedback and resolve fields |
| backend/examples/day10_preferences.py | Synthetic demonstration of manual and suggestion-driven choices |
| tests/backend/test_brand_dna.py | Ten focused tests of feedback, conflict handling, boundaries and serialization |
| Both Day 10 documents | Implementation record and [walkthrough](day-10-learning-summary.md) |

### Contract and privacy

BrandProfile contains a UUID, positive bigint-compatible version, schema_version 1, required trimmed name (1–80), strict enabled flag (off until enabled), optional Onboarding, explicit Preferences, approved suggestions and numeric evidence for modified suggestions. New in-memory identities start at version 1. Edits prepare the same version for a future conditional save. Only a successful storage operation should advance it in Batch 3. Disable keeps the profile. Reset means passing None. A subsequent new profile gets a new UUID.

All 13 preference fields are optional. None contributes nothing. Preferred and avoided expressions each allow five trimmed entries of 1–40 characters. Empty lists override a lower layer's list. Supplied lists replace the corresponding field as a unit. Onboarding holds role, industry, audience, up to five goals and five pillars, each 1–120 characters. Compact JSON limits are 1,200 characters per Preferences object and 4,096 UTF-8 bytes per profile. Unknown keys fail validation. Treat all strings as data. Bounds do not establish trust. The service has no logging. Never log validation payloads, serialized profiles or evidence. The demo prints synthetic data only.

Transient Review contains at most two pending suggestions. Only first_person and closing_question evidence from the analyzer is projected, with counts and one-based positions. No raw quotes, sample texts, analyzer explanations or unrestricted payloads enter the profile. Positions refer to that analysis only. Acceptance keeps one exact inference and its evidence. Modification stores a validated explicit replacement and its evidence, removing prior approval for that field. Rejection removes only a pending item. remove_approval removes only an accepted inference. Manual settings remain independent. Reanalysis starts a new pending set. No feedback history or automatic learning.

### Conflict policy

| Case | Result |
| --- | --- |
| Background includes role or employer | No contribution to effective preferences or factual evidence |
| Explicit detailed explanation versus saved short post | Remove lower-layer short and overview constraints. Use explanation unless the request supplies its own narrative. No invented word count |
| Explicit reflective ending versus approved question | Reflective wins. A deliberate request ending can override either |
| Same expression preferred and avoided | Reject within a layer after Unicode compatibility normalization, case folding and whitespace cleanup. Across layers keep higher-priority occurrences and unrelated phrases |
| Source cannot support a story | Caller sets allow_story=False. Remove story and anecdote even if requested. Suppress affirmative first-person settings separately with allow_first_person=False |
| Contradictory source accounts | No factual reconciliation. The resolver receives no source text. Existing grounding must remain authoritative |
| Missing, empty, pending-only, disabled or reset | Preserve supplied defaults and current choices. No personalized snapshot |

These are structured gates, not a natural-language conflict detector. The caller must supply grounding constraints. Defaults and request settings remain outside AppliedStyle. Only applicable saved and approved fields enter it. A profile version points to a state but does not contain historical values. Store the snapshot with the comparison in Batch 4 to avoid substituting newer settings.

### Proposed Batch 4 handoff

Keep the current PostRequest unchanged here. Track an explicit selection marker in Studio separately from each rendered value. Submit a generation-only choices object containing only deliberate fields. Selecting Practical intentionally must be distinguishable from leaving an initially displayed Practical untouched, including when no change event fires. Offer an explicit use-default/override control. Map the untouched style to the defaults layer and the deliberate selection to request choices. Keep audience and source constraints intact. Final prompt construction must reconcile the displayed style with the resolved fields so a default does not reappear as a conflicting instruction. Legacy clients without intent metadata retain the legacy path. No Studio or prompt edits in Batch 2.

### Verification and gate

Run in PowerShell from the repository with the installed backend image.

```powershell
docker run --rm --pull=never --network none --mount "type=bind,source=$PWD,target=/app,readonly" -w /app postwave-backend:latest python -B -m unittest tests.backend.test_brand_dna tests.backend.test_writing_style
docker run --rm --pull=never --network none --mount "type=bind,source=$PWD,target=/app,readonly" -w /app postwave-backend:latest python -B -m backend.examples.day10_preferences
```

18 focused checks passed. The example accepted profile serialized to 313 bytes. The lesson reproduces the observed outputs. No live writing quality, database or browser claims. Stop before Batch 3 for approval.

## Batch 3 — Local PostgreSQL persistence and profile APIs

Batch 2 approved. Batch 3 implemented for review. The persistent PostWave database has **not** been migrated. Run the normal migration job before serving these routes on a persistent installation. No generation or refinement integration yet.

### Implementation inventory

| File | Responsibility |
| --- | --- |
| backend/models/brand_dna.py | Shared declarative Base, singleton table and constraints |
| backend/migrations/env.py and backend/migrations/versions/0002_brand_dna.py | Register metadata and add only brand_dna after 0001 |
| backend/schemas/brand_dna.py | Separate validated BrandSettings from relational fields and reject embedded NUL in stored strings |
| backend/schemas/brand_api.py | Closed request contracts, bounded samples and typed analysis results |
| backend/repositories/brand_dna.py | Select, conflict-safe insert, conditional update and delete |
| backend/services/brand_dna.py | Share the Batch 2 projection of evidence without constructing a profile during analysis |
| backend/services/brand_profiles.py | Temporary analysis, feedback, JSONB validation, transactions and safe errors |
| backend/routes/brand_dna.py and backend/main.py | Synchronous local endpoints, no-store responses and sanitized validation failures |
| tests/backend/test_brand_storage.py | Explicit disposable migration, API, restart and downgrade stages |
| Both Day 10 documents | API contract, evidence and [implementation lesson](day-10-learning-summary.md) |

The table follows the Batch 0 SQL above. All columns are required. Slot and version default to 1, enabled defaults to false. The UUID comes from the service. PostgreSQL checks nonblank names, slot 1, positive versions and object-shaped JSONB. Each update increments the version and refreshes the timezone-aware timestamp. The settings object contains schema_version, optional background, explicit, approved and edited_evidence. The API returns the flat BrandProfile. It never exposes the internal slot. A future authenticated version must replace the singleton with server-derived ownership and tenant-scoped authorization.

### HTTP contract

Use the existing trusted local origin and POSTWAVE_LOCAL_DRAFTS=1. No caller-supplied owner. Send JSON bodies, including for DELETE. These examples use the synthetic fixture from the Docker run. Substitute returned identifiers and current versions.

**GET /brand-dna** returns 200 with null when absent or the current flat profile.

**POST /brand-dna/analyze** accepts permission=true and samples. The example Python call uses the actual Batch 1 fixtures.

```python
from backend.examples.day10_style import STORIES
response = client.post("/brand-dna/analyze", json={"permission": True, "samples": STORIES})
analysis = response.json()
first, ending = analysis["suggestions"]
```

Both samples qualified. The first contained 50 words. Both ended in a question. The returned ending suggestion was:

```json
{"field":"ending","value":"question","evidence":{"metric":"closing_question","support":2,"eligible":2,"samples":[1,2]}}
```

The response includes status, optional reason, individual metrics and spans, eligible_count, aggregate, suggestions, explanations and limitations. Transient spans can contain private text. No session is requested. Permission must be explicitly confirmed. Maximum five samples, 5,000 characters each and 15,000 combined. A short sample returns insufficient_evidence with HTTP 200.

**PUT /brand-dna** creates with no id and expected_version 0. A successful creation returns 201 and a server UUID at version 1. For example:

```json
{"name":"Notes","enabled":true,"expected_version":0,"settings":{"explicit":{"tone":"direct","preferred":["private phrase"]},"background":{"role":"private role"}}}
```

A full replacement returns 200. Round-trip **all** desired settings. Omitting optional fields inside settings restores their empty defaults. To remove an approval, remove its entry from approved. To reject a pending suggestion simply discard it. Send at most two distinct feedback decisions. Here is the update used for the concurrent save scenario, expressed as a single request.

```python
from backend.schemas.brand_dna import BrandSettings
profile = client.get("/brand-dna").json()
settings = {k: profile[k] for k in BrandSettings.model_fields if k in profile}
settings["explicit"]["tone"] = "formal"
saved = client.put("/brand-dna", json={
    "id": profile["id"], "expected_version": profile["version"],
    "name": profile["name"], "enabled": True, "settings": settings,
    "feedback": [{"action": "accept", "suggestion": ending},
                 {"action": "modify", "suggestion": first, "value": "frequent"}]
}).json()
```

Version 2 contained formal tone, explicit frequent first person and the approved question ending. Evidence is client-returned and structurally validated. It cannot prove provenance without retaining samples. Never treat it as source material or authorization.

**Toggle-only PUT** sends just id, expected_version and enabled. It preserves all stored settings. **DELETE /brand-dna** requires id and expected_version and returns 204. After successful reset GET returns null. Historical applied snapshots may remain with saved drafts once Batch 4 introduces them.

```python
off = client.put("/brand-dna", json={"id": saved["id"], "expected_version": 2, "enabled": False}).json()
client.request("DELETE", "/brand-dna", json={"id": off["id"], "expected_version": off["version"]})
```

Stale or absent write targets and duplicate creates return 409. Reload before reconciling. Invalid bodies return sanitized 422. Storage or stored-schema failures return 503. The local guard returns 403 for disallowed origins and 404 when disabled. Responses use the existing request ID. Keep private payloads out of logs, traces, URLs and analytics. No new external instrumentation.

### Docker evidence and reproduction

Reviewed 0002 before application. Only one create_table and its matching drop_table. A fresh isolated PostgreSQL 16 container had no host ports or persistent PostWave mounts. The backend shared its loopback network only. The fixture used an ephemeral trust-only database in that isolated namespace. Never enable trust on a shared network.

PowerShell reproduction from the repository root with the existing images and a fresh unique container name:

```powershell
$lab = "pw10-lab-" + [guid]::NewGuid().ToString("N")
docker run -d --rm --pull=never --network none --name $lab -e POSTGRES_HOST_AUTH_METHOD=trust -e POSTGRES_DB=postwave_day10_lab -e POSTGRES_USER=postwave postgres:16-alpine
$runner = @("run","--rm","--pull=never","--network","container:$lab","--mount","type=bind,source=$PWD\backend,target=/work/backend,readonly","--mount","type=bind,source=$PWD\tests,target=/work/tests,readonly","-w","/work","-e","BRAND_DISPOSABLE=yes","-e","POSTGRES_HOST=127.0.0.1","-e","POSTGRES_USER=postwave","-e","POSTGRES_PASSWORD=unused","-e","POSTGRES_DB=postwave_day10_lab","-e","POSTWAVE_LOCAL_DRAFTS=1","postwave-backend:latest","python","-B","-m")
# Once pg_isready succeeds in the lab
docker exec $lab pg_isready -U postwave -d postwave_day10_lab
docker @runner alembic -c backend/alembic.ini upgrade 0001
docker @runner unittest tests.backend.test_brand_storage.BrandStorage.test_1_upgrade tests.backend.test_brand_storage.BrandStorage.test_2_api
docker restart $lab
# Wait for the same readiness check again before the restart and downgrade stages
docker @runner unittest tests.backend.test_brand_storage.BrandStorage.test_3_restart tests.backend.test_brand_storage.BrandStorage.test_4_downgrade tests.backend.test_brand_dna tests.backend.test_writing_style
docker stop $lab
```

The migration stages use Alembic command.upgrade(CONFIG, "0002"), command.check(CONFIG) and, only in this disposable lab, command.downgrade(CONFIG, "0001"). Stop if any stage fails. The restart stage deliberately corrupts a disposable settings row after verifying persistence to exercise sanitized 503 handling.

**22 checks passed** across two invocations. Four storage stages plus 18 analyzer and profile checks. Alembic reported “No new upgrade operations detected.” All four draft tables were compared before and after migration, profile operations and downgrade, including a seeded draft and revision. Competing creates returned 201/409 and concurrent updates 200/409. Commit failure rolled back. Old UUIDs failed both update and delete after recreation at version 1. The profile, approved question ending and original draft survived PostgreSQL restart. Analysis ran with session acquisition forbidden. Writer and Judge entry points recorded zero calls. The disposable container was stopped. No real user data was accessed. Batch 4 awaits approval.

## Batch 4 — Personalized generation and refinement

Batch 3 approved. The persistent migration is now complete. This supersedes the pre-migration note in Batch 3. No UI management page or Batch 5 closure work is included.

### Persistent migration record

The existing postwave project and postwave_postgres_data volume were present. Only the stopped database was started. Checked alembic_version and row counts plus aggregate row digests for drafts, draft_candidates, draft_revisions and draft_reviews before and after migration. All four tables had zero rows at both checks. No populated persistent records were available to compare. Revision advanced from 0001 to 0002. Alembic check returned “No new upgrade operations detected.” No downgrade, volume removal or replacement of the persistent database. The database was returned to its original stopped state. Compose reported an existing orphan fixture, left untouched.

```powershell
docker compose start db
docker compose run --rm --no-deps --pull never migrate
docker compose run --rm --no-deps --pull never migrate python -m alembic -c backend/alembic.ini check
docker compose stop db
```

### What changed

| Files | Responsibility |
| --- | --- |
| backend/routes/posts.py, backend/schemas/post_request.py | Generation-only options, local access check, asynchronous handoff of one short synchronous profile read, pre-stream errors and historical eligibility |
| backend/services/writing_context.py | Resolve deliberate choices, filter by current evidence and editing objective, declare trusted voice guidance |
| backend/services/comparison_service.py, backend/services/prompt_service.py | Preserve source analysis and existing pair interface, select once and render shared guidance before directions split |
| backend/workflows/generation/graph.py, state.py, nodes.py | Carry a frozen candidate snapshot into preparation and the filtered result into the terminal comparison |
| backend/schemas/brand_dna.py, score_response.py, backend/services/drafts.py | Compact optional applied_style, omit when absent, JSON-safe UUID in existing comparison_meta |
| backend/schemas/refinement.py, backend/workflows/refinement.py, backend/services/refinement_prompt.py | Historical style in existing bounded request and prompt |
| frontend/src/App.jsx, components/RefineDraft.jsx, lib/api.js, lib/drafts.js | Automatic versus deliberate selection, opt-out, refinement metadata and storage failure handling. Explicit .js import permits direct client checks |
| backend/examples/day10_prompts.py, tests/backend/test_brand_writing.py, tests/frontend/brand-writing.test.js | Synthetic message capture, SDK-boundary and PostgreSQL checks, Studio client round trips and failure handling |
| Both Day 10 documents | Migration evidence, decisions, actual messages and learning walkthrough |

### Transport and policy

Both POST /generate-post and POST /generate-post/stream accept the original PostRequest plus two strict optional booleans. Existing clients omit both and receive the previous behavior. Studio sends the following for its automatic option with personalization allowed.

```json
{"learning_text":"I tried moving the network request outside the PostgreSQL transaction. The lock waits dropped in staging, but we haven't measured production yet.","audience":"Backend engineers","style":"Practical","style_explicit":false,"personalize":true}
```

Studio's checkbox applies to subsequent requests until changed. An explicit selection sets style_explicit=true even for Practical. Explicit Conversational takes priority over saved tone. Explicit Practical, Storytelling and Thought leadership take priority over saved narrative. Automatic removes the style requirement only when applicable guidance survives. Original audience, source, evidence and optional directions are preserved. No new onboarding fields enter prompts. The existing Judge receives the original brief and candidates, with no new preference payload or scoring changes.

Off skips storage. No current profile, disabled, empty or entirely filtered preferences yield the original prompt path. A failed or invalid profile read returns a sanitized 503 with X-Brand-DNA unavailable before any provider or SSE event. No automatic retry. The user can uncheck the option. Cross-site requests remain subject to the local guard. A change after the read affects future requests only.

A personalized comparison carries applied_style containing schema_version, profile_id, version, style_explicit and selected preferences. The intent bit preserves how to treat the original style during editing. No settings or metadata enter progress events. Absent metadata stays absent, preserving Day 9 legacy payload digests. Existing Day 9 immutable comparison metadata belongs to the generation, shared by subsequent edits and restored revisions. No revision schema migration needed. Legacy forms without intent metadata retain their saved style when reopened. For a new generation the user can choose Automatic again.

POST /refine accepts optional applied_style and optional personalize (default true when a snapshot is provided). A current enabled matching UUID with a version at least as new permits the original values only. Missing, disabled, deleted, replaced, future-version or opted-out drafts receive no historical guidance. A missing snapshot never triggers a profile read. Refinement storage failure returns 503 before writing. The editor remains intact. Historical metadata is validated client-returned data, not an authenticated assertion. Private expressions in saved snapshots can outlive reset.

### Offline evidence

Used PostgreSQL 16 in a fresh network-none Docker namespace, read-only backend and test mounts, loopback database postwave_day10_lab, POSTWAVE_LOCAL_DRAFTS=1 and BRAND_WRITING_LAB=yes. Used the Batch 3 disposable runner with the writing flag replacing BRAND_DISPOSABLE and upgraded that lab to head. No destructive storage stages ran. Synthetic HTTP responses exercised the existing SDK serialization. No live writer, Judge or trace requests.

```powershell
docker @runner alembic -c backend/alembic.ini upgrade head
docker @runner backend.examples.day10_prompts
docker @runner unittest tests.backend.test_brand_dna tests.backend.test_day06_preparation tests.backend.test_day06_generation tests.backend.test_day06_writers tests.backend.test_day07_refinement tests.backend.test_day07_refine_api tests.backend.test_day08_events tests.backend.test_day08_stream_http tests.backend.test_brand_writing
```

34 backend tests passed. 12 frontend tests and npm run build passed in the network-disabled frontend image using the checkout's source and existing dependencies. The build reported an outdated Browserslist dataset. No dependency updates made. The disposable container was stopped.

The dedicated scenarios checked off-loop lookup count, zero checked-out database connections at synthetic writer/Judge dispatch, profile mutation during preparation, exact SDK message content, one failed writer, no retries, optional terminal metadata, historical isolation through edits and restoration, legacy retry compatibility, editor preservation and stale profile identity. Normal generation used one attempt per writer and one Judge. Refinement used only the selected writer and no Judge. The [lesson](day-10-learning-summary.md) contains the actual three-way prompt comparison.

Limitations include heuristic English evidence filtering, no general natural-language conflict detector, no authenticated ownership and no demonstration of writing quality. No browser visual review or full product verification in this batch. Batch 5 awaits approval.

## Batch 5 — Closure review

Day 10 is implemented locally on feature/day-06-langgraph-integration. Batch 4 was approved. Commit and Day 11 approval remain pending. The architecture below summarizes the delivered behavior. Earlier batch entries record decisions at the time.

### Delivered experience

- **Manage a profile.** The active /brand-dna workspace replaces the placeholder across the shell, palette, mobile navigation and Honeycomb. BrandWorkspace owns an editable form, acknowledged state and identity/version. All 13 preferences support an unset state. Optional professional details stay out of prompts. No sample is required.
- **Review evidence.** BrandSamples holds at most five user-supplied examples in tab memory. A permission check and explicit analysis request precede measurement. The client and server enforce 5,000 characters per sample and 15,000 total before analysis. Oversized text can be corrected without truncation. A changed collection aborts and invalidates previous analysis. Failures leave the input intact. No scans of saved or generated drafts.
- **Decide and save.** Accept keeps a suggested value with numerical evidence. Modify creates an explicit choice. Reject dismisses that pending proposal. Remove drops the approval. These are local changes until Save profile sends a validated replacement. A pending save cannot start a second save. The client validates the returned identity, expected next version and normalized settings. Newer edits stay unsaved. A 409 preserves local edits and requires confirmation before discarding them. Ordinary navigation retains the workspace. Reload or closing the tab can lose unsaved work after the browser warning.
- **Use in Studio.** BrandStatus checks availability on entry, focus, profile changes and explicit retry. A status check is independent of the single authoritative lookup per opted-in generation. It never calls a writer. Studio distinguishes a saved profile available for a future request from the snapshot on an existing comparison. Per-request opt-out, disabled profiles and legacy drafts remain supported.
- **Control privacy.** Profile settings persist in the local PostgreSQL singleton added in migration 0002. Samples and evidence quotations do not. Explicit expressions may reach the writers. The active profile can be disabled without deletion. Confirmed reset clears the profile and local samples. Previously saved drafts and their historical applied preferences survive. All local users share this workspace. Authentication, ownership and least privilege remain prerequisites for sharing.

### Architecture and design decisions

React form → validated API client → guarded FastAPI routes → Pydantic settings → existing service-owned SQLAlchemy transactions → PostgreSQL. Separately, supplied writing → deterministic measures → per-post aggregation → optional suggestions → author decision. Only the resolved, compatible settings enter the existing LangGraph preparation and LangChain writer messages. The native Judge and deterministic ranking stay unchanged. JSON and terminal SSE comparisons → immutable Day 9 comparison metadata → Library, editor, revision restore and bounded refinement.

Used the existing Geist controls, modal, materials, Brand DNA geometry, dock and theme tokens. The samples collapse into a reviewable result after sufficient evidence. In narrow layouts a jump link reaches samples. Native controls and reduced motion preserve keyboard operation. Consulted local Unslop, Impeccable craft guidance, Emil design engineering, Watermelon [form](https://ui.watermelon.sh/components/form) and [profile](https://ui.watermelon.sh/animated-components/edit-profile) references, and the [Motion Primitives dialog](https://github.com/ibelick/motion-primitives/blob/main/components/core/dialog.tsx). The isolated Impeccable launcher could not download its engine. Used its installed guidance and rendered Chromium views. No dependencies installed.

### Consolidated verification

The disposable PostgreSQL 16 lab ran with network none. Backend, Vite and Chromium shared only its loopback namespace. Mounted source and tests read-only. The browser wrote screenshots to a separate directory. No live provider requests or public ports. Earlier Batch 3 storage checks and Batch 4 migration checks remain the evidence for rollback, restart, downgrade and the persistent database. The persistent volume was not used for Batch 5.

- 42 backend checks passed, covering the Batch 4 command plus tests.backend.test_writing_style. Tests included actual SDK request serialization with synthetic responses.
- 14 frontend tests passed and the production Vite build succeeded. Browserslist reported outdated data. No packages changed.
- Chromium lifecycle passed with a real disposable database, Vite proxy and FastAPI. Start tests.browser.day10_fixture in the isolated backend instead of the production provider server, then run `node tests/browser/day10-brand.mjs` in the existing browser image with /shots writable and PLAYWRIGHT_MODULE set. Use a dedicated lab with no saved profile. The fixture refuses other database names or non-loopback database hosts.
- Observed profile creation without samples, delayed save with a newer edit, refresh, real conflict, cancel and confirmed reload, disabled and enabled states, insufficient evidence, failed analysis recovery, edit invalidation, rejection, modification, approval, removal, clearing, reset cancellation and confirmed reset. Historical settings remained after reopen, accepted refinement, restore and reset. Ranking selected draft-a with synthetic scores. Both themes rendered at 1440 × 980 and 390 × 844 without horizontal overflow. Mobile review included reduced motion.
- Two SSE generations (personalized and opted out) plus one selected-writer refinement produced three Gemini writer attempts, two Groq writer attempts and two Judge calls. Normal generation permits one attempt per writer and at most one Judge. Refinement permits one selected writer, zero fallback and zero automatic Judge. Analysis and profile operations use none.
- Eight local viewport and full-page PNGs are in docs/development/day-10-screenshots. They are review artifacts excluded from the proposed commit. Disposable containers were stopped.

### Limits and next milestone

Functional integration does not establish superior writing quality, successful imitation of a person's natural voice, authorship or originality. English segmentation and suggestion cutoffs remain heuristic. Complex emoji measurement is deferred. Only first-person usage and question endings currently generate suggestions. Untrusted phrases are bounded and separated from trusted instructions, but model compliance cannot be guaranteed. No cross-browser or physical-device claim. Saved settings are shared locally. No automatic saving, learning from drafts or history of rejected suggestions.

Day 11 remains unstarted. The roadmap calls for authorized PDF/TXT knowledge and writing-sample ingestion, validation, parsing, cleaning, chunking, embeddings, metadata, vector storage, similarity search and delete/reindex operations. Use synthetic data until access controls are ready. Day 10 temporary samples do not become an ingestion collection.

**Proposed commit**

```text
feat: add editable Brand DNA profiles and personalize Studio generation and refinement
```

### Proposed Day 10 file inventory

56 source, documentation and verification files relative to the repository root. Exclude screenshots, temporary artifacts, private configuration and pre-existing app.css, editorial.css and shell.css edits.

```text
backend/examples/day10_preferences.py
backend/examples/day10_prompts.py
backend/examples/day10_style.py
backend/main.py
backend/migrations/env.py
backend/migrations/versions/0002_brand_dna.py
backend/models/brand_dna.py
backend/repositories/brand_dna.py
backend/routes/brand_dna.py
backend/routes/posts.py
backend/schemas/brand_api.py
backend/schemas/brand_dna.py
backend/schemas/post_request.py
backend/schemas/refinement.py
backend/schemas/score_response.py
backend/services/brand_dna.py
backend/services/brand_profiles.py
backend/services/comparison_service.py
backend/services/drafts.py
backend/services/nlp_service.py
backend/services/prompt_service.py
backend/services/refinement_prompt.py
backend/services/writing_context.py
backend/services/writing_style.py
backend/workflows/generation/graph.py
backend/workflows/generation/nodes.py
backend/workflows/generation/state.py
backend/workflows/refinement.py
docs/ARCHITECTURE.md
docs/DESIGN.md
docs/development/day-10.md
docs/development/day-10-learning-summary.md
docs/PostWave_AI_Master_Roadmap.md
frontend/src/App.jsx
frontend/src/components/brand.css
frontend/src/components/BrandSamples.jsx
frontend/src/components/BrandWorkspace.jsx
frontend/src/components/layout/AppLayout.jsx
frontend/src/components/layout/CommandPalette.jsx
frontend/src/components/layout/MobileNavigation.jsx
frontend/src/components/layout/navigation.js
frontend/src/components/overview/Honeycomb.jsx
frontend/src/components/RefineDraft.jsx
frontend/src/components/studio/BrandStatus.jsx
frontend/src/lib/api.js
frontend/src/lib/brand.js
frontend/src/lib/drafts.js
README.md
tests/backend/test_brand_dna.py
tests/backend/test_brand_storage.py
tests/backend/test_brand_writing.py
tests/backend/test_writing_style.py
tests/browser/day10_fixture.py
tests/browser/day10-brand.mjs
tests/frontend/brand-profile.test.js
tests/frontend/brand-writing.test.js
```
