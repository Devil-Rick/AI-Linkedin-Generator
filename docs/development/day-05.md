# Day 5 — Batch 1 implementation record

December 7, 2026. Implemented locally; awaiting collaborative review. No commit, push or merge. Batch 2 has not begun.

## Approved scope and architecture

The approved investigation supersedes the historical Day 5 LangGraph schedule. This batch corrects deterministic evidence and its safety consumers only. No new NLP model, dependency, model artifact, provider request, async migration, automatic refinement or UI change.

Accepted source → existing single token/sentence pass → qualified clause signals → validated profile → existing narrative strategies → existing prompt structure → existing concurrent LCEL writers → retained local draft diagnostics → native Judge and unchanged scoring/API.

The checkout remains `feature/day-04-langchain-integration`, based on `4be541dd78147763ce12598ed23a152d50946b69`. Existing changes in `frontend/src/styles/app.css`, `editorial.css` and `shell.css` are unrelated and were preserved. No staging occurred.

## Corrections and decisions

- Conversational fragments retain effort and discovery. A missing first-person subject remains unknown, not automatically “I.” A discovery is not proof of a fix.
- Negative completion predicates are analyzed rather than discarded by a blanket negation guard. Outcomes distinguish `failed`, `unresolved`, `successful`, and `uncertain`. No outcome signal means missing recognized information, not failure.
- Explicit `before`/`after` connectors are preserved with backward event references. Their reference describes discourse association, not verified causation or coreference. Explicit present results take precedence over later mentions of historical failure.
- Emotional signals retain the full clause and source-backed actor, target and temporal cue. Third-party, reported, negated and hypothetical emotions remain inspectable but cannot become author-tone hints. Added the explicit adjectives optimistic and worried; no contextual model or invented emotion inference.
- Quote-aware clause splitting retains quoted objects. Reported markers qualify following matches rather than deleting every match in a clause containing “said.” A leading conditional qualifies its consequent conservatively.
- The planner consumes qualified signals and outcome states. Its existing strategy names, priorities and broad opening/ending design remain intact.
- Minimal prompt-consumer filtering is necessary because storing previously omitted third-party or hypothetical signals without filtering would leak them into author guidance. SYSTEM, requirements, JSON structure and prompt-building architecture are unchanged. Richer event context remains Batch 2.
- Profile-integrity failures have a distinct safe exception and event. Invalid context falls back to the original validated source. Arbitrary ValueError and other unexpected source-analysis errors emit a safe defect event and propagate to the existing sanitized HTTP boundary.
- Optional draft diagnostics remain enabled. Evidence defects and unexpected diagnostic defects get distinct safe events, then judging continues with valid drafts. This intentional optional-boundary recovery is separate from unexpected source-analysis propagation.

There is no external operational NLP dependency in this batch, so no artificial model-unavailable exception or recovery mechanism was introduced. Unsupported patterns and sparse input are ordinary empty signals/insufficient context, not exceptions.

## Updated internal profile

Existing Signal gains optional source spans `actor`, `target`, `temporal`, `connector`; `certainty` (asserted/possible/hypothetical/reported/negated); `temporal_scope` (past/present/future/unspecified); optional `outcome_state`; and optional backward `related_event` index. Emotion keeps its explicit/inferred basis and grammatical tense. `author_emotion()` centralizes affirmative, unreported first-person eligibility. No new public response schema.

All nested spans must match source slices. Actor/target/time spans must lie within their signal evidence. Connectors must match the source. Event references must point backward. These checks also run after narrative enrichment. Structural Pydantic failures and evidence-integrity errors are classified as internal invalid-analysis defects; neither exception payload is logged.

## Actual before/after outputs

Captured with the same script before edits and after the final source changes. Full evidence, qualifiers and offsets are in [before JSON](day-05-batch-1-before.json) and [after JSON](day-05-batch-1-after.json).

| Source | Before | After |
|---|---|---|
| 1. Spent three hours debugging FastAPI and Redis. Turns out localhost was the problem. | events: none; emotions: none; direction: general | events: effort, discovery; emotions: none; direction: technical_insight |
| 2. I tried connecting Redis to FastAPI, but it never connected. | events: action; emotions: none; direction: general | events: action, outcome:unresolved; emotions: none; direction: unresolved_problem |
| 3. The connection failed twice before it finally worked. | events: none; emotions: none; direction: general | events: outcome:failed, outcome:successful; emotions: none; direction: experience |
| 4. I'm proud of my teammate for completing the project. | events: none; emotions: pride; direction: general | events: none; emotions: pride (I); direction: general |
| 5. My teammate was excited, but I wasn't convinced. | events: none; emotions: none; direction: general | events: none; emotions: excitement (My teammate); direction: general |
| 6. I was frustrated yesterday, but today I'm optimistic. | events: none; emotions: frustration; direction: general | events: none; emotions: frustration (I), optimism (I); direction: experience |
| 7. I spent hours debugging. When it finally worked, I just sat there smiling. | events: effort; emotions: none; direction: general | events: effort, outcome:successful, reaction; emotions: none; direction: experience |
| 8. I might try Redis next week. | events: none; emotions: none; direction: general | events: action [possible], future_intention [possible]; emotions: none; direction: general |
| 9. FastAPI supports asynchronous endpoints. | events: none; emotions: none; direction: general | events: none; emotions: none; direction: educational_explanation |
| 10. Docker. | events: none; emotions: none; direction: general | events: none; emotions: none; direction: general |
| 11. My colleague said she was excited, but I was worried. | events: none; emotions: none; direction: general | events: none; emotions: excitement (she), concern (I); direction: general |
| 12. I couldn't resolve the issue. | events: none; emotions: none; direction: general | events: outcome:failed; emotions: none; direction: unresolved_problem |
| 13. I haven't figured it out yet. | events: none; emotions: none; direction: general | events: outcome:unresolved; emotions: none; direction: unresolved_problem |
| 14. The approach didn't work. | events: none; emotions: none; direction: general | events: outcome:failed; emotions: none; direction: unresolved_problem |
| 15. The problem remains unresolved. | events: none; emotions: none; direction: general | events: outcome:unresolved; emotions: none; direction: unresolved_problem |
| 16. I tried the documented "service name", but the connection still fails. | events: none; emotions: none; direction: general | events: action, outcome:unresolved; emotions: none; direction: unresolved_problem |

“I'm proud of my teammate” retains `actor=I`, `target=of my teammate for completing the project.`; it does not produce an achievement intent. In the reported-colleague example, `she` remains the literal actor: no unverified pronoun resolution to a named person is attempted. Smiling remains a reaction event with no emotion label.

## Performance evidence

Existing image `sha256:f2e417faf90aa3fb2df0ae4b781445946954b86e961275fb59cfbc99c7c0bdac`, Python 3.13.18. Both captures use `--cpus 2 --memory 512m --network none`, identical repeated technical source strings and 100 warm runs per input. The script imports the existing network guard through the tests package. p95 is sorted observation 95 of 100. Timings cover `analyze_text` including evidence validation and planning, excluding generation and diagnostics.

| Characters | Before median ms | After median ms | Before p95 ms | After p95 ms |
|---|---:|---:|---:|---:|
| 14 | 0.089 | 0.100 | 0.112 | 0.207 |
| 550 | 1.024 | 1.379 | 1.253 | 2.077 |
| 3000 | 5.142 | 7.026 | 5.767 | 8.029 |
| 5000 | 8.587 | 11.796 | 9.754 | 13.998 |

At 5,000 characters the median increased by 3.209 ms (37.4%). This is measured overhead for richer extraction/validation, not a performance improvement. The maximum-source p95 remains below 17 ms in this synthetic single-process capture. Extra pattern passes are bounded over the existing source/clauses; no additional tokenization or sentence segmentation was introduced. Major allocation optimization is deferred to Batch 3.

Peak process RSS was 40996 KiB before and 42056 KiB after. These are independent process high-water marks, not a precise retained-allocation delta or full server memory. No fresh image was built. Dependency/image-layer growth from added packages is zero; a rebuilt source-layer delta was not measured. Cold startup and production throughput were not rebenchmarked in this correction batch.

## Verification

- Backend discovery: 104 checks passed (the prior 87 check methods retained, plus 17 new regression methods). Three old assertions/fixtures were updated for the approved internal contract: retained qualified emotions, typed evidence defects, and arbitrary ValueError no longer being ordinary fallback.
- Frontend: all 7 existing contract checks passed in the network-disabled existing image. No frontend source changed in this batch. No new browser/UI claim.
- Dependency integrity: exactly all 51 runtime distributions match Docker constraints, with no extras excluding pip; `pip check` passed. No package changes.
- Existing backend checks exercise API validation, request IDs, one analysis per request, alternate prompts, response contracts, provider budgets, concurrent execution, partial recovery, native Judge validation and tracing isolation. New cases cover nested Unicode spans, conversational fragments, chronology, uncertainty, emotion attribution/targets, quoted objects, reported speech, fallback and sanitized defect events.
- All provider-related verification used synthetic responses, Docker external-network isolation and the existing Python network guard. No live generation, Judge calls or writing-quality benchmark occurred.

Reproduce from repository root in PowerShell:

```powershell
docker run --rm --pull=never --network none --cpus 2 --memory 512m `
  --mount "type=bind,source=${PWD}\backend,target=/app/backend,readonly" `
  --mount "type=bind,source=${PWD}\tests,target=/app/tests,readonly" `
  -w /app postwave-backend python -m tests.benchmarks.day05_analysis

docker run --rm --pull=never --network none `
  --mount "type=bind,source=${PWD}\backend,target=/app/backend,readonly" `
  --mount "type=bind,source=${PWD}\tests,target=/app/tests,readonly" `
  -w /app postwave-backend python -m unittest discover -s tests -t .

docker run --rm --pull=never --network none `
  --mount "type=bind,source=${PWD}\tests,target=/workspace/tests,readonly" `
  -w /workspace/frontend postwave-frontend npm test
```

The benchmark now captures current output only. To reproduce the before state, use the parent source at the recorded HEAD with the same benchmark script and limits; do not revert the working checkout. Captured baseline inputs and results are retained here.

## File responsibilities and Git scope

Production: `backend/schemas/writing_intelligence.py` (qualifiers and integrity), `backend/services/context_analysis.py` (clause extraction), `narrative_service.py` (safe state consumption), `comparison_service.py` (failure boundaries), `prompt_service.py` (qualification filter only), `writing_quality.py` (typed evidence defect). `nlp_service.py` is unchanged; its shared surface analysis is preserved.

Verification: `tests/backend/test_day05_evidence.py`, updated existing context/dynamic-prompt/profile/diagnostic tests, `tests/benchmarks/day05_analysis.py`. Documentation: this record, review register, learning summary, two evidence JSON captures and narrow updates to master roadmap/Decisions/Flow. User CSS is outside this scope. The Batch 1 diff contains 20 paths: 13 modified tracked files and 7 new files (6 production, 6 verification and 8 documentation/evidence files). The three existing CSS modifications are additional unrelated paths and are not included in that count. No index changes or Git commits were made.

## Limits and readiness

These are bounded English patterns, not comprehensive parsing. Sarcasm, arbitrary actor names, nested quotations, pronoun resolution, multiple unrelated outcomes and complex temporal embeddings remain uncertain. Event references do not establish that separate outcomes describe the same object. Unsupported input remains available verbatim to the writer. The planner conservatively avoids implying resolution after an unsuccessful attempt, without asserting that failure necessarily continues today.

A classifier is still needed for evaluation of broader implicit emotion coverage. No claim that generated writing improved is supported by these extraction results. Batch 1 is ready for review; Batch 2 may improve compact context and editorial flexibility only after approval.

---

## December 15, 2026: Batch 2 completed locally for review

The Batch 1 sections above retain their historical checkpoint wording. The user explicitly approved Batch 2 in the attached “Intelligent Context Selection and Authentic Prompt Construction” request. Batch 2 is now implemented; no commit, push, merge or Batch 3 work occurred. Branch remains `feature/day-04-langchain-integration`, HEAD `4be541dd78147763ce12598ed23a152d50946b69`. All existing Batch 1 work and three unrelated frontend CSS modifications were preserved.

### 1. Baseline verification and source inspection

Before changing production code, actual network-disabled Docker checks passed: 104 backend tests in 3.346 seconds and 7 frontend contract tests. The existing source was inspected in `prompt_service`, `writing_intelligence`, `nlp_service`, `context_analysis`, `narrative_service`, `comparison_service`, LCEL message conversion, benchmark preparation/captures and Day 5 documentation. The current Batch 1 builder was copied to `tests/benchmarks/frozen/day05_batch1_prompt.py` before editing and actual before prompts were captured. Its copy supports repeatable baseline timings without reverting the working tree.

Verification image this run: `sha256:9025b4043ed13e31d329ebe6b69d2c676755a8088d4149df4aba0f015b9eff19`, Python 3.13.18. This is the currently available image, not the historical Batch 1 image ID. All 51 runtime pins match the unchanged constraints; `pip check` reports no broken requirements. No dependencies or Docker configuration were changed.

### 2. Confirmed weaknesses and information flow

Previously selected fields: primary topic (truncated), technology entities, intent labels, qualified experience labels, style signal labels, filtered/truncated emotion cues and planner missing-context labels. The renderer separately serialized narrative strategy plus opening/ending. Keywords, secondary topics, numeric entities and linguistic measurements were not directly sent. Batch 1 actor, target, time, certainty, outcome and relationship details largely disappeared; most were only available indirectly in the original source. Full evidence still reached the model as original source, so this was loss from derived guidance, not deletion of user input.

Experience labels could not communicate three hours of effort or what localhost meant. Repeating topic and technology lists added little to short sources; current-input style measurements could overrule desired style by implication. Emotion snippets could lose targets after 100 characters. Fixed learning/opening/ending categories risked formulaic structure even though the system said suggestions were optional. Source-order emotion wording could obscure chronology when time order differs from mention order. The full profile, rank scores, raw tokens and statistical features have no necessary writing purpose here and remain internal.

### 3. Implementation and context architecture

Only `backend/services/prompt_service.py` changed in production for Batch 2. `select_context` consumes the existing validated profile once, selecting recognized experiences, explicit emotions, attributed inferred emotions and professional opinions. Actorless inferred task-tone hints, generic explanatory intent, keyword/topic ranks and input-style labels are omitted. Exact clauses are grouped by source span, with qualified signal annotations; identical annotations are deduplicated. No new analysis, summarization, model, package or schema is introduced.

Annotations retain literal actor/target/time wording when present, nondefault certainty, known temporal scope, recognized outcomes and emotion basis. Missing actors stay absent. Relationships remap original event references to selected clause IDs and carry the actual connector; same-clause/missing-endpoint links are omitted. A selected preceding ID denotes mention order, not chronological order or cause. Different repeated source mentions are not collapsed into one event. Qualified/reported/negated emotions are retained as evidence, not labeled as affirmative author-tone guidance.

### 4. Prompt architecture and narrative flexibility

System: preserve task, factual grounding, preferences, source-as-data treatment, inferred-emotion restrictions, neutral writing and plain-text-only output. Add explicit attribution, uncertainty and chronology safeguards and clarify that discourse links do not prove cause. Optional angles prescribe no opening, progression or ending. The system changes are functional safeguards for newly transmitted evidence; no universal phrase blacklist or authenticity score is added.

Human: original source plus unchanged style/audience requirements; selected context only when useful; one optional supported angle per candidate. Fixed `suggested_direction` opening/ending dictionaries, generic `approach`/`leave_unstated` instructions and current-input style lists are removed. Neutral/sparse/unrecognized contexts omit context entirely. Fine-grained source preferences such as no hashtags remain in the original source; the public style enum is unchanged.

The internal narrative planner stays unchanged so Batch 1 chronology/failure safeguards remain intact. Its source-supported mapped strategies can offer learning, technical, opinion, showcase, reflection or milestone perspectives. Generic, unresolved and emotional-progression templates do not become mandatory writer directions. Both writers receive identical source, essential evidence, requirements and system safeguards; alternatives differ only when an existing supported strategy supplies a useful optional angle. Identical prompt pairs are allowed.

### 5. Request lifecycle and preserved boundaries

Validated request -> one `analyze_text` call -> existing span validation/enrichment -> selected evidence -> unchanged `DraftPrompt(system,user)` -> exact `SystemMessage`/`HumanMessage` conversion through existing LCEL -> two concurrent providers -> existing optional draft diagnostics -> native Gemini Judge -> unchanged response/partial-provider recovery.

Typed evidence/Pydantic analysis defects still log a safe category and use source-only prompts. Unexpected source-analysis bugs still log sanitized categories and propagate. Missing plans or insufficient context omit guidance; no context is invented to fill the gap. Conflicting evidence retains qualification and source wording rather than declaring a new factual outcome. No broad catch, diagnostic removal, native async migration, Judge change, additional provider call or frontend feature was introduced. Network/tracing isolation remains intact. Message separation and source-as-data instructions do not guarantee protection from prompt injection.

### 6. Actual prompt captures and frozen historical arms

The [complete comparison](day-05-batch-2-prompts.md) includes 17 cases: all ten requested cases plus reported emotion, negated emotion, chronology inversion, after-clause chronology, uncertain negated failure, recognized possible future intent and a quoted object. Each includes actual existing extraction, previous/updated selected context, complete previous/updated system and human messages for both candidates, changes, reasons, ambiguity and character differences. Full raw profiles, per-candidate sizes and timings are in [before JSON](day-05-batch-2-before.json) and [after JSON](day-05-batch-2-after.json). No generated posts are presented.

The literal `experiment` hypothetical case reveals an existing extractor limitation: no event is recognized. The writer still receives the unmodified possible/future source. “Docker.” is a six-character selector probe, not a valid public API request (minimum ten characters). Technical details, duration, emotional targets, temporal contrasts and explicit unresolved/uncertain outcomes survive where extracted. Smiling remains a reaction, not inferred relief. Emotion connectors such as but and the When reaction connection are not newly extracted; the original source preserves them.

Day 3 A/B/C previously called the production prompt builder dynamically. To prevent later changes from overwriting the historical arms, exact outputs were frozen using the original `edc02dd3fdd269f53788460612bbccc92d9a37ba` schema/NLP/context/narrative/prompt source in an isolated offline process. `frozen/day03_arms.json` preserves all ten original prompt triples. Character totals independently match the existing historical record: A 5,480; B 10,430; C 13,680. `day03_prepare.py` now reads these immutable snapshots instead of current production. Existing historical Markdown captures were not modified. The new Batch 2 JSON is separate and records `context_model_enabled: false`; no hybrid model exists yet. A future hybrid must retain this deterministic model-disabled path and compare enabled/disabled context on identical validated sources and provider settings.

### 7. Performance and prompt sizes

Identical 17 inputs and requirements, 100 warm runs each, sequential Docker containers with `--network none --cpus 2 --memory 512m`, existing test socket/HTTP safeguards and all tracing flags disabled. Prompt timing includes selection plus construction of both candidates using a reused profile. Combined timing includes one analysis plus both prompt constructions. No provider calls, tokens, end-to-end writing latency or server RSS are measured.

System size: 892 -> 1,022 Unicode characters (+130 for evidence/chronology/preference safeguards). Mean primary total: 1,296.5 -> 1,378.5 characters (+82.0). Technical discovery: 1,342 -> 1,589; unresolved: 1,377 -> 1,478; third-party pride: 1,434 -> 1,388; neutral: 1,229 -> 1,141; explicit preferences: 1,346 -> 1,212. Rich evidence costs characters in some cases; unnecessary context/structure removal saves characters in others. No arbitrary target or truncation was imposed. Character counts are not token counts.

Mean of per-case prompt medians: 0.009968 -> 0.010842 ms; mean of per-case combined medians: 0.217235 -> 0.210977 ms. After prompt medians range 0.003850–0.018044 ms, maximum per-case p95 0.026668 ms; after combined medians range 0.075964–0.326844 ms, maximum per-case p95 0.631262 ms. These small local differences include runtime noise and do not establish a general speedup. Per-case median/p95 and all character fields are available in JSON. Larger allocation/repetition optimization remains deferred to Batch 3; this run does not claim maximum-size performance improvements.

### 8. Verification results

Final network-disabled Docker run: **113 backend tests passed in 3.118 seconds; 7 frontend tests passed**. Eight new context-selection methods and one frozen-baseline method extend the 104-test baseline. Existing evidence/dynamic-prompt assertions were updated for the intended context contract while preserving uncertainty, attribution, exception and API checks. Verification covers exact clauses/local references, third-party emotion targets, temporal emotion contrast, negation, unknown actors, source preservation, preferences, no forced reaction emotion/structure, neutral/sparse cases, no second analysis, identical essential writer grounding, missing plans/profiles, untruncated evidence, exact LangChain message content and frozen benchmark isolation. Existing suites retain HTTP/provider serialization, partial failure, Judge and sanitized error behavior.

All 51 pinned runtime versions match, `pip check` passes, and `git diff --check` passes. Tests use synthetic offline responses and the existing network guard; no live writer/Judge call or actual writing-quality comparison occurred. Prompt improvement is inspectable evidence transfer, not proven superior generated writing. Backend log is local ignored `test-results/day05-batch2-backend.log`.

### 9. Reproduction

Use the existing network-disabled backend/frontend commands in the Batch 1 section for full checks. To capture prompts, add a writable bind mount for `docs/development` at `/captures` to the backend command, retaining read-only backend/tests mounts and 2 CPU/512 MiB limits. Explicitly set `LANGSMITH_TRACING`, `LANGCHAIN_TRACING_V2`, `LANGCHAIN_TRACING` and `LANGCHAIN_HANDLER` to `false`. Run these module commands inside that isolated container:

```text
python -m tests.benchmarks.day05_prompts --baseline --output /captures/day-05-batch-2-before.json
python -m tests.benchmarks.day05_prompts --output /captures/day-05-batch-2-after.json
python -m tests.benchmarks.day05_environment
python -m pip check
```

Run timing captures sequentially without concurrent tests. To render the Markdown comparison and refresh the actual-code excerpt, run `python -m tests.benchmarks.day05_prompt_report` in a container with the repository mounted writable at `/app` (network disabled). This renderer only reads synthetic captures and production source; it does not invoke providers. The existing test command remains `python -m unittest discover -s tests -t .`.

### 10. Files changed and Git scope

Batch 2 owns 21 paths, layered on existing uncommitted Batch 1/user work:

- Production: `backend/services/prompt_service.py`.
- Verification: updated `tests/backend/test_dynamic_prompts.py`, `test_day05_evidence.py`; new `test_day05_prompt_selection.py`, `test_frozen_benchmark.py`.
- Benchmarks: updated `tests/benchmarks/day03_prepare.py`; new `day05_prompts.py`, `day05_prompt_report.py`, `day05_environment.py`, `frozen/day05_batch1_prompt.py`, `frozen/day03_arms.json`.
- Documentation/evidence: new `docs/development/day-05-batch-2-{before,after}.json`, `day-05-batch-2-prompts.md`, `day-05-batch-2-learning.md`; updated `day-05.md`, `day-05-review-register.md`, `day-05-learning-summary.md`, `docs/Decisions.md`, `docs/Flow.md`, `docs/PostWave_AI_Master_Roadmap.md`.

The aggregate Git diff also contains the six Batch 1 production paths and earlier tests/docs plus three unrelated CSS files. A HEAD diff cannot isolate Batch 2 because Batch 1 is uncommitted; the frozen Batch 1 builder and this inventory identify the boundary. `prompt_service.py` changes from 71 baseline lines to 104 current lines (67 added/29 removed relative to HEAD includes Batch 1's earlier filter). At final inspection, tracked-only `git diff --stat` reports 17 files, 406 insertions and 132 deletions; it excludes all untracked evidence, new tests/scripts and learning records. The 21-path Batch 2 inventory above includes those files. No index changes, commit, push or merge occurred. No dependency/provider/API/UI file was changed for Batch 2.

### 11. Learning, limitations and readiness for Batch 3

The [Batch 2 learning material](day-05-batch-2-learning.md) includes actual production code, line-by-line explanation, request lifecycle, previous/updated behavior, complete prompt references, alternatives, failure cases and revision questions. It does not teach testing/mocking procedures.

Rules still cannot resolve arbitrary actors/coreference, sarcasm, complex temporal embeddings, multi-issue causality or every implicit feeling. Event relations can connect adjacent mentions without proving they concern the same object. Selection is deterministic and bounded by the existing source limit, not semantic understanding. Long evidence can increase prompt size; repeated separate mentions remain separate. The writer's response to optional guidance and overall authenticity remain unmeasured. No new model-dependent claims are made.

Batch 2 is ready for review. Batch 3 is not started. Allocation/shared-key work and removal of discarded draft diagnostics remain deferred; they need their own approval. Contextual-model experiments, native async migration, refinement and LangGraph remain outside this batch. No live generation is authorized by this work.

---

## December 15, 2026: Batch 3 completed locally for review

The previous sections retain historical Batch 1/2 checkpoint wording. The user approved Batch 2 and explicitly authorized Batch 3 only in “NLP Performance Optimization and Elimination of Unnecessary Computation.” Batch 3 is now implemented. No commit, push, merge or Batch 4 work occurred. Current branch remains `feature/day-04-langchain-integration`, HEAD `4be541dd78147763ce12598ed23a152d50946b69`.

### Baseline verification and profiling

Before production changes: **113 backend tests passed in 3.199 seconds, 7 frontend tests passed, all 51 runtime pins matched**. The 17 Batch 2 complete prompt comparisons and frozen historical A/B/C arms were inspected and preserved. The before backend was copied to an isolated ignored directory, with the three subsequently changed production modules also frozen under `tests/benchmarks/frozen/day05_batch2/`. Thirteen hashes protected prompt/context/schema/analyzer/dependency/Compose files, unrelated CSS, historical A/B/C and the two Batch 2 capture JSON files; all still match after the batch.

Production profiling covers `nlp_service`, `context_analysis`, `narrative_service`, `writing_intelligence`, `prompt_service`, `comparison_service`, `writing_quality` and their consumers/configuration. Source tokenization/sentence segmentation was already shared; no duplicate source tokenization defect was assumed. Actual repeated normalization, temporary phrase models and discarded diagnostics were confirmed.

The [complete measured report](day-05-batch-3-report.md), [before JSON](day-05-batch-3-before.json) and [after JSON](day-05-batch-3-after.json) contain all principal/stage medians, p95, throughputs, raw observations, CPU ratios, cProfile rows, source-line timings, memory/allocations, cold starts, concurrent bursts, full profiles and complete prompts. The exact 27-source synthetic corpus and two 12,000-character drafts are persisted; SHA-256 `e793c131366142a04112c470c9c22be7078849e007b9a5a1e486c41e3be5f445` matches both captures.

The same existing image `sha256:9025b4043ed13e31d329ebe6b69d2c676755a8088d4149df4aba0f015b9eff19`, Python 3.13.18, 2-CPU quota, 512 MiB, network none, read-only source/tests, existing HTTP/socket guards and tracing-disabled flags were used sequentially. Each principal warm case has five warmups and 100 observations. Cold measurements use five fresh processes. Historical Batch 0 figures are references only; the new corpus/current Batch 2 baseline defines all percentages.

Input preprocessing consists of existing type/length guards over the unchanged source. Line tracing records those lines and the surface token construction/segmentation loop, phrase generation/ranking and evidence construction; these are instrumented, overlapping attribution measurements, not additive warm phases. Key normalization is separately visible in cProfile. Isolated warm observations also cover surface extraction, contextual analysis, measurements, planning, explicit integrity checking, context selection and JSON serialization. No token-count or writing-quality inference is made.

### Confirmed bottlenecks and implementation

1. **Temporary candidate models:** every candidate occurrence previously created a validated Span and every eligible distinct phrase a validated Keyword, although only twelve keywords survived. Candidate occurrences now use integer coordinate tuples; ranked candidates use lightweight tuples. Only selected keywords and all their retained occurrences become validated public models. Score formula, stable tie-breaks, ordering, original source text, Unicode offsets and selected results are unchanged.
2. **Repeated normalization:** `_surface` builds local normalized token keys once. Keyword scanning/window construction and source measurement reuse them. Public `surface(source)` still returns exactly three values; explicit `measure(profile)` still computes complete measurements when no keys are supplied. No cache, new profile field or new schema is introduced.
3. **Discarded automatic diagnostics:** `ComparisonService.generate` computed `analyze_candidates` reports and never consumed their return value. It now proceeds directly from valid candidates/partial recovery to native judging. The unchanged `writing_quality.py` implementation remains callable explicitly offline; no new API/UI/configuration mechanism was added. Automatic `draft_analysis_*` events are removed with that automatic work. Source-analysis typed evidence/schema fallback and unexpected-defect propagation/logging remain intact.

The current path is validated source/preferences -> one surface/key pass -> lightweight phrase candidates -> original ranking -> validated retained keywords and qualified context -> complete measurements and unchanged narrative plan -> final integrity check -> unchanged Batch 2 prompts -> existing concurrent LCEL writers -> native Gemini Judge -> unchanged response. Manual review still enters native review directly.

Source-only cProfile on varied terms records Pydantic constructions **3,891 -> 585**, key calls **4,440 -> 556**, and instrumented phrase-flush cumulative time **10.1125 -> 2.8289 ms**. These are profiler observations; they are not uninstrumented latency figures or a separate ablation for each change.

### Measurements and trade-offs

| Operation | New Batch 2 median ms | Batch 3 median ms | Change |
|---|---:|---:|---:|
| 14-character source analysis | 0.0918 | 0.0923 | +0.5% |
| 550-character repeated source analysis | 1.3572 | 1.3019 | -4.1% |
| 3,000-character repeated source analysis | 6.781 | 6.938 | +2.3% |
| 5,000-character repeated source analysis | 11.151 | 11.043 | -1.0% |
| 5,000-character varied-term source analysis | 10.636 | 6.860 | -35.5% |
| Two maximum-length explicit draft diagnostics | 26.985 | 27.502 | +1.9% |
| Default generation-path local processing | 41.763 | 12.797 | -69.4% |

Default local processing measures the real ComparisonService with constant offline writers/review boundary, including candidate construction and its existing worker-pool overhead. It excludes live network/provider/Judge computation and HTTP overhead. The observed request reduction combines the candidate/key changes with removal of discarded diagnostics; it is not a claim about end-to-end live generation latency. Short/repeated-text changes are small/noisy; the medium analysis regression and explicit-diagnostic regression are retained in the evidence.

Varied-term traced peak: **3,516,018 -> 2,068,589 bytes (-41.2%)**. Repeated-text traced peak: **1,885,670 -> 1,943,437 bytes (+3.1%)**. Retained traced bytes/blocks increase in both cases, so not every allocation metric improves. Tracemalloc snapshot blocks are live tracked blocks, not total allocation events or leaks. Direct process VmHWM in allocation workers: varied **46,484 -> 43,724 KiB**, repeated **44,904 -> 45,192 KiB**, including tracing overhead. Ambiguous raw ru_maxrss is retained but not used for process comparisons; the report uses direct `/proc` VmRSS/VmHWM.

Thread-burst levels 1/2/4/8 each process 100 fixed synthetic requests in fresh workers. Raw median/p95 service/queue times, throughput, CPU quota percentages and peak process memory are reported. Varied-term throughput improves from roughly 81–91 to 130–134 requests/s across levels because of the algorithm change; adding more threads within either version does not improve throughput. CPU use stays about one busy core (half the two-core quota), with service tails/memory increasing at higher concurrency. No additional production thread pool, multiprocessing or async NLP execution was introduced.

Cold import and first-execution timings are separate, noisy five-sample measurements. Direct ComparisonService import medians **928.04 -> 929.41 ms**; maximum direct cold-import VmHWM **103,880 -> 103,632 KiB**. No startup improvement is claimed. These are isolated import workers, not a running authenticated API/provider session or full live-server memory profile.

### Linguistic measurements, validation and rejected alternatives

The report classifies every existing linguistic field. `technical_mentions` affects narrative decisions; `word_count` also gates style-signal/diagnostic sample handling. Other numeric statistics and style signals remain inspectable profile/explicit-diagnostic fields even though Batch 2 does not serialize them directly. Contextual extraction does not require the statistics object, and source integrity validates spans/references rather than those statistics.

Skipping measurement fields was rejected because it would change profile semantics/full parity or require a new uncomputed-field contract. Neither zero nor empty values represent skipped work. Both integrity passes remain: the first validates base evidence and the second validates newly enriched style/plan data. No model_construct or validation-bypassing API is used. Request-local reuse was chosen over content caches or lazy machinery. Additional NLP threads were rejected by measured throughput. Regex/dataclass/extra abstraction changes were not implemented without isolated benefit; they were not claimed to be benchmarked alternatives.

### Parity and final verification

**121 backend tests passed in 3.454 seconds; all 7 frontend tests passed.** All 51 runtime distributions still match unchanged constraints, `pip check` reports no broken requirements, and whitespace checks pass. Existing API/manual-review, native Judge/scoring, provider serialization, partial recovery and error-handling checks remain active. No live provider calls occurred.

- All **27 full frozen profiles and both complete system/user prompt pairs** exactly match before/after.
- All **17 existing Batch 2 capture profiles and prompts** match the optimized output; Batch 2 prompt source is byte-for-byte unchanged.
- The complete explicit two-max-draft diagnostic report is exactly equal before/after; the analyzer source is unchanged.
- Forty fixed-seed additional Unicode, phrase-tie and boundary inputs match the frozen old algorithm.
- Complete response/candidate ordering, writer prompts/call count, Judge inputs/scores/recommendation match the old generation function for full success, partial-provider recovery and Judge unavailability.
- The default path regression confirms automatic diagnostics are absent; normal explicit diagnostic checks still pass.
- Prompt/context/schema/diagnostic implementation/dependencies/Compose/historical captures and unrelated CSS pass the pre-change hash checks.

### Files changed and Git boundary

Batch 3 owns **23 paths**, layered on uncommitted Batch 1/2 work:

- Production (3): `backend/services/nlp_service.py`, `narrative_service.py`, `comparison_service.py`.
- Verification (2): new `tests/backend/test_day05_batch3.py`; updated `tests/backend/test_writing_quality.py`.
- Benchmark tooling/corpus (3): new `tests/benchmarks/day05_batch3.py`, `day05_batch3_corpus.json`, `day05_batch3_report.py`.
- Frozen pre-optimization evidence (4): new `tests/benchmarks/frozen/day05_batch2/{nlp_service,narrative_service,comparison_service}.py` and `frozen/day05_batch2_profiles.json`.
- New report/learning/raw evidence (4): `docs/development/day-05-batch-3-{before,after}.json`, `day-05-batch-3-report.md`, `day-05-batch-3-learning.md`.
- Current documentation (7): `README.md`, `docs/Decisions.md`, `docs/Flow.md`, `docs/PostWave_AI_Master_Roadmap.md`, `docs/development/day-05.md`, `day-05-review-register.md`, `day-05-learning-summary.md`.

No user CSS, dependency, Compose, API, provider, Judge, scoring, prompt, evidence schema, context rule or diagnostic implementation changed for Batch 3. The full HEAD diff also includes earlier uncommitted milestone files; untracked new artifacts are absent from ordinary `git diff --stat`. Frozen pre-change modules and the path inventory distinguish Batch 3. Nothing was staged, committed, pushed or merged.

Final tracked-only `git diff --stat`: **19 files, 461 insertions, 162 deletions**, an aggregate including earlier milestone/user work and excluding new untracked artifacts. Relative to the frozen Batch 2 modules, the three production changes are `nlp_service.py` +25/-12, `narrative_service.py` +5/-5, `comparison_service.py` +0/-15: **30 additions and 32 removals**. The index diff is empty.

### Reproduction, learning and Batch 4 readiness

Use the network-disabled Docker commands from earlier sections, retaining the 2-CPU/512-MiB limits and tracing-disabled flags. Run `python -m tests.benchmarks.day05_batch3 --output /captures/<distinct-name>.json` with read-only backend/tests mounts and a writable capture mount. The report describes reconstructing a before backend in an isolated directory from the three frozen modules; never revert the active working tree. Corpus generation is a one-time preparation, not part of timing. Source and optimized full captures ran sequentially; cold comparison-import subsets were then refreshed consistently on both versions to avoid optional-diagnostic preloading in the harness. The report renderer asserts full parity and refreshes actual-code learning excerpts.

The [Batch 3 lesson](day-05-batch-3-learning.md) provides actual production code, line-by-line changes, previous/updated computation, allocation/Pydantic costs, complexity, local reuse, profiling, CPU/GIL/concurrency, median/p95, measurements, alternatives and failure scenarios. It excludes testing theory/mocking procedures.

The Batch 4 experiment has a reproducible deterministic baseline and model-disabled output oracle. Proposed envelope: retain **2 CPUs/512 MiB**, initially evaluate at most **128 MiB incremental RSS for one local model/session per process**, leaving room for API/provider/concurrent/native overhead. This is a provisional experiment budget, not a measured model fit or latency/quality promise. Direct deterministic analysis/import measurements do not establish live-server headroom. The report documents available source/tokens/sentences and a potential invocation point after shared source extraction and before final enrichment/prompt selection, without adding a model interface.

Limitations remain: rule-based contextual understanding, inherited ambiguity/coreference/causality limits, long repeated evidence and prompt sizes, larger retained allocation counts, no steady-state HTTP load test, no live provider/Judge validation, noisy cold starts, no model/runtime/weights evaluated. Performance gains do not prove writing-quality gains. Batch 3 is ready for review; **Batch 4 has not started** and requires independent approval.

## Day 5 Batch 4 acquisition checkpoint

Batch 3 approved. Fresh offline checks passed 121 backend tests, seven frontend tests and 51 runtime pins on Python 3.13.18. Existing performance numbers are archived paired measurements. The candidate is SamLowe/roberta-base-go_emotions-onnx at 90ee0c1c4796d370e68968687b8ba51fc11224f4. See day-05-batch-4-manifest.json for repository metadata and day-05-batch-4-resolution.json for all 14 exact additional wheels and hashes. The acquisition whitelist is onnx/model_quantized.onnx, onnx/tokenizer.json, onnx/config.json, onnx/tokenizer_config.json, onnx/special_tokens_map.json and onnx/ort_config_quantized.json. Other repository files in the metadata inventory are excluded. Verify the weight SHA-256, byte sizes and ordinary Git blob IDs before loading local assets. Use an ignored test-results/day05-batch4-assets revision directory mounted read-only. The model card declares MIT. Retain the license and copyright notices for distribution. A 2 CPU, 512 MiB isolated experiment will measure whether the model fits. Published weights occupy 119.6 MiB alone. The proposed 128 MiB incremental RSS budget is tight. Wheel downloads total 49,990,693 bytes. Allow roughly 150–250 MB additional unpacked image space as a planning estimate. Assets are mounted separately. Explicit acquisition approval is pending.

The pinned export config describes dynamic 8-bit integer quantization and 28 RoBERTa emotion labels. Its subword tokenizer supplies model vocabulary IDs. The encoder assigns scores to a sequence. Scores alone cannot establish who experienced a feeling. Graph shape, numerical outputs, memory, latency and professional-writing utility require the approved offline experiment.

Batch 4 acquisition was approved and the isolated experiment completed. Decision D retains deterministic NLP. See [actual results, code walkthrough and resource measurements](day-05-batch-4-report.md). Batch 5 awaits separate approval.

Batch 4 decision D is approved: retain deterministic NLP. On the synthetic evaluation, the classifier recovered two similar smiling cues among seven opportunities, missed five and abstained on all 23 briefs needing no extra cue. Its negation guard missed positive reactions. Loaded RSS rose 179 MiB against a provisional 128 MiB allowance. Generated-writing gains remain unmeasured. Batch 5 prepared 144 frozen writer requests, including a matched NLP ablation and blind worksheet. See [benchmark protocol](batch5/README.md). Batch 6 awaits separate approval.

Batch 6 live pilot completed on gemini-2.5-flash. Eighteen distinct writer attempts yielded sixteen accepted drafts and two HTTP 503 responses. Zero retries or Judge calls. Manual review is pending in docs/development/batch6/blind-review.md. Preserve blinding until preferences are locked. Day 5 closure remains pending.

## December 16 decision

Day 5 is closed for product development and ready for commit-scope approval. Retain deterministic NLP, evidence validation, qualified prompt context and the approved request-local optimizations. Keep the ONNX classifier experimental and inactive. The limited live pilot is inconclusive for writing quality. Further benchmarking and completion of the blind worksheet are outside this milestone. The historical checkpoints below or above describe decisions at the time.
