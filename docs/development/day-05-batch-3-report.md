# Day 5 Batch 3 — measured performance and parity

December 15, 2026. Batch 2 approved; Batch 3 implemented locally for review. No live generation, commit, push, merge or Batch 4 work.

The [before](day-05-batch-3-before.json) and [after](day-05-batch-3-after.json) files contain raw observations, complete profiles/prompts, cProfile rows, instrumented source-line timings, allocations, direct process memory, cold starts and thread-burst measurements. Inputs are synthetic, not generated posts. The corpus is versioned at `tests/benchmarks/day05_batch3_corpus.json`.

Corpus SHA-256: `e793c131366142a04112c470c9c22be7078849e007b9a5a1e486c41e3be5f445`. Image `sha256:9025b4043ed13e31d329ebe6b69d2c676755a8088d4149df4aba0f015b9eff19`; Python 3.13.18. Identical 2-CPU quota, 512 MiB memory, network none, tracing disabled, read-only backend/tests and existing tests socket/HTTP guard. Every principal warm case has 5 warmups and 100 observations; p95 is observation 95 in sorted order. No GC setting changes or provider calls. Cold measurements use five fresh processes each and report median/range rather than a reliable tail estimate.

## Warm latency and throughput

Change is `(after / before - 1) * 100`; negative latency change means less time. Throughput is completed sequential observations divided by measured wall time, including the small observation-loop cost. CPU ratios are process CPU seconds / wall seconds, not host-wide utilization. Stage times overlap and must not be summed.

| Source | Operation | Median ms before | After | Change | p95 ms before | After | Operations/s before | After |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| short14 | Source analysis | 0.0918 | 0.0923 | +0.5% | 0.1110 | 0.1075 | 10425.6 | 10342.0 |
| short14 | Tokenization + segmentation + entities | 0.0067 | 0.0073 | +7.5% | 0.0071 | 0.0078 | 145122.5 | 134757.3 |
| short14 | Contextual analysis | 0.0137 | 0.0140 | +2.1% | 0.0147 | 0.0160 | 71856.9 | 67973.0 |
| short14 | Standalone full linguistic measurements | 0.0191 | 0.0185 | -2.9% | 0.0303 | 0.0215 | 49077.3 | 51517.5 |
| short14 | Narrative planning | 0.0038 | 0.0036 | -3.6% | 0.0042 | 0.0040 | 249282.1 | 266567.1 |
| short14 | One explicit integrity pass | 0.0019 | 0.0017 | -10.2% | 0.0021 | 0.0019 | 489399.6 | 540409.1 |
| short14 | Prompt context selection | 0.0008 | 0.0008 | +6.3% | 0.0010 | 0.0010 | 1162736.6 | 1116270.8 |
| short14 | One human JSON serialization | 0.0021 | 0.0021 | -4.2% | 0.0023 | 0.0024 | 444458.3 | 438421.5 |
| short14 | Both prompts on reused profile | 0.0037 | 0.0037 | +1.0% | 0.0039 | 0.0046 | 263275.7 | 238569.0 |
| short14 | One analysis + both prompts | 0.1023 | 0.1029 | +0.6% | 0.1744 | 0.1982 | 8690.6 | 8522.0 |
| repeated550 | Source analysis | 1.3572 | 1.3019 | -4.1% | 1.4825 | 1.5171 | 725.9 | 744.8 |
| repeated550 | Tokenization + segmentation + entities | 0.1958 | 0.1904 | -2.8% | 0.2153 | 0.2165 | 5020.4 | 5032.9 |
| repeated550 | Contextual analysis | 0.7105 | 0.6867 | -3.4% | 1.2450 | 0.8786 | 1256.9 | 1391.3 |
| repeated550 | Standalone full linguistic measurements | 0.0951 | 0.1534 | +61.3% | 0.1117 | 0.2055 | 10287.1 | 6498.3 |
| repeated550 | Narrative planning | 0.0095 | 0.0102 | +6.9% | 0.0106 | 0.0109 | 100426.5 | 96649.3 |
| repeated550 | One explicit integrity pass | 0.0355 | 0.0385 | +8.5% | 0.0387 | 0.0685 | 27794.4 | 21705.0 |
| repeated550 | Prompt context selection | 0.0346 | 0.0329 | -4.7% | 0.0401 | 0.0402 | 28230.3 | 29415.7 |
| repeated550 | One human JSON serialization | 0.0191 | 0.0198 | +3.9% | 0.0202 | 0.0213 | 51578.1 | 49154.4 |
| repeated550 | Both prompts on reused profile | 0.0754 | 0.0788 | +4.5% | 0.0834 | 0.0907 | 13015.0 | 12414.7 |
| repeated550 | One analysis + both prompts | 1.4530 | 1.4177 | -2.4% | 1.9432 | 1.5335 | 655.4 | 693.7 |
| repeated3000 | Source analysis | 6.7809 | 6.9380 | +2.3% | 8.0032 | 7.7384 | 142.6 | 140.7 |
| repeated3000 | Tokenization + segmentation + entities | 1.0385 | 1.0456 | +0.7% | 1.1711 | 1.2708 | 947.8 | 931.0 |
| repeated3000 | Contextual analysis | 3.7484 | 3.7812 | +0.9% | 4.2980 | 4.2754 | 259.3 | 258.5 |
| repeated3000 | Standalone full linguistic measurements | 0.3820 | 0.4010 | +5.0% | 0.4271 | 0.4862 | 2573.4 | 2435.2 |
| repeated3000 | Narrative planning | 0.0211 | 0.0210 | -0.1% | 0.0228 | 0.0227 | 46441.5 | 46425.3 |
| repeated3000 | One explicit integrity pass | 0.1821 | 0.1819 | -0.2% | 0.2022 | 0.2054 | 5414.5 | 5417.2 |
| repeated3000 | Prompt context selection | 0.1917 | 0.1933 | +0.8% | 0.2089 | 0.2382 | 5120.2 | 4940.9 |
| repeated3000 | One human JSON serialization | 0.0971 | 0.0976 | +0.5% | 0.1056 | 0.1112 | 10185.7 | 9966.8 |
| repeated3000 | Both prompts on reused profile | 0.3939 | 0.3973 | +0.9% | 0.4947 | 0.4653 | 2437.2 | 2453.9 |
| repeated3000 | One analysis + both prompts | 7.3291 | 7.0568 | -3.7% | 8.1917 | 7.7196 | 133.3 | 137.8 |
| repeated5000 | Source analysis | 11.1513 | 11.0433 | -1.0% | 12.1965 | 15.8174 | 87.6 | 85.5 |
| repeated5000 | Tokenization + segmentation + entities | 1.8006 | 1.7959 | -0.3% | 2.2523 | 2.1026 | 514.0 | 522.1 |
| repeated5000 | Contextual analysis | 6.4645 | 6.5336 | +1.1% | 7.2561 | 7.6641 | 150.7 | 147.8 |
| repeated5000 | Standalone full linguistic measurements | 0.7082 | 0.6682 | -5.6% | 1.0733 | 0.7770 | 1268.4 | 1469.8 |
| repeated5000 | Narrative planning | 0.0326 | 0.0302 | -7.4% | 0.0554 | 0.0363 | 25662.1 | 31867.5 |
| repeated5000 | One explicit integrity pass | 0.3467 | 0.3200 | -7.7% | 0.5203 | 0.3530 | 2668.6 | 3069.2 |
| repeated5000 | Prompt context selection | 0.3374 | 0.3213 | -4.8% | 0.5505 | 0.3748 | 2705.8 | 3017.5 |
| repeated5000 | One human JSON serialization | 0.1686 | 0.1672 | -0.8% | 0.1827 | 0.1855 | 5872.3 | 5895.9 |
| repeated5000 | Both prompts on reused profile | 0.6619 | 0.6798 | +2.7% | 0.7423 | 0.7752 | 1490.1 | 1437.8 |
| repeated5000 | One analysis + both prompts | 12.0391 | 11.8822 | -1.3% | 14.6518 | 13.4239 | 80.7 | 81.9 |
| varied5000 | Source analysis | 10.6361 | 6.8605 | -35.5% | 15.9379 | 7.4470 | 89.2 | 142.7 |
| varied5000 | Tokenization + segmentation + entities | 0.9927 | 0.9885 | -0.4% | 1.1234 | 1.1639 | 985.6 | 992.5 |
| varied5000 | Contextual analysis | 3.1982 | 3.2249 | +0.8% | 3.3478 | 4.3975 | 310.5 | 295.9 |
| varied5000 | Standalone full linguistic measurements | 0.4025 | 0.4313 | +7.2% | 0.4546 | 0.4713 | 2427.0 | 2290.1 |
| varied5000 | Narrative planning | 0.0037 | 0.0038 | +3.6% | 0.0040 | 0.0042 | 259398.7 | 249377.2 |
| varied5000 | One explicit integrity pass | 0.0601 | 0.0616 | +2.4% | 0.0675 | 0.1341 | 16445.0 | 11922.1 |
| varied5000 | Prompt context selection | 0.0008 | 0.0009 | +8.8% | 0.0010 | 0.0011 | 1113883.4 | 1063886.4 |
| varied5000 | One human JSON serialization | 0.0101 | 0.0202 | +100.3% | 0.0108 | 0.0229 | 96635.1 | 51906.9 |
| varied5000 | Both prompts on reused profile | 0.0118 | 0.0119 | +0.7% | 0.0142 | 0.0142 | 80372.4 | 80013.1 |
| varied5000 | One analysis + both prompts | 10.6545 | 6.8779 | -35.4% | 16.9472 | 7.8664 | 89.8 | 139.0 |
| max source + two max drafts | Explicit two-draft diagnostics | 26.9850 | 27.5015 | +1.9% | 35.3993 | 36.6233 | 35.5 | 34.8 |
| max source + two max drafts | Default local generation path | 41.7625 | 12.7965 | -69.4% | 92.1809 | 14.6818 | 19.8 | 72.0 |


`Standalone measurements` uses the unchanged explicit `measure(profile)` behavior. Production reuses its request-local normalized keys; its actual cost is visible in source-only cProfile. `Default local generation` invokes the real ComparisonService with constant offline writer results and a constant review boundary. It includes candidate construction, existing two-writer thread-pool overhead and (before only) discarded diagnostics. It excludes actual provider/Judge computation, network latency and FastAPI HTTP overhead. Explicit diagnostics receive exactly two 12,000-character drafts; default generation retains its existing whitespace normalization.

The main gains are varied-term candidate allocation/ranking and removal of discarded request-time diagnostics. Short/repeated-text changes are small/noisy; some measurements regress. No general source-analysis speedup, cold-start improvement or writing-quality improvement is claimed. Historical Batch 0 values are reference points only: the exact old varied-term corpus was not available and is not used to calculate changes.

## Profiling evidence

cProfile is instrumented and slower than warm observations. Source-only profiles isolate analysis/prompt work; combined profiles also include explicit diagnostics. Line tracing covers actual preprocessing/guards, normalization, token construction, sentence/entity loop, phrase generation and ranking, but nested/caller timings overlap and include instrumentation. The raw source text and line numbers are stored so before/after lines need not be guessed after code movement.

| Source | Function | Calls before/after | Instrumented cumulative ms before/after |
|---|---|---:|---:|
| repeated5000 | flush | 510/510 | 3.3795/1.2131 |
| repeated5000 | key | 2585/933 | 1.9656/0.6519 |
| repeated5000 | measure | 1/1 | 3.3681/2.8144 |
| repeated5000 | __init__ | 2396/2353 | 3.3484/2.9667 |
| repeated5000 | check_evidence | 2/2 | 1.8972/1.7695 |
| varied5000 | flush | 1/1 | 10.1125/2.8289 |
| varied5000 | key | 4440/556 | 3.6405/0.3752 |
| varied5000 | measure | 1/1 | 2.2761/1.6310 |
| varied5000 | __init__ | 3891/585 | 3.3227/0.6008 |
| varied5000 | check_evidence | 2/2 | 0.3495/0.3272 |


`__init__` here is Pydantic BaseModel construction across the source pipeline. Temporary phrase Span and Keyword constructions are eliminated; selected objects still use validated constructors. No `model_construct` or evidence-validation bypass is used. Source tokenization/segmentation was already shared; duplicate tokenization is not a diagnosed source-path defect. Repeated normalization inside phrase windows and measurement was the confirmed repeated work.

## Process memory and traced allocations

Each row uses a fresh child, imports before tracing, runs GC, and holds one returned profile plus both prompts. Tracemalloc peak is captured before taking its snapshot; live-block count and retained bytes describe that snapshot, not total allocation events or leaks. Process VmRSS/VmHWM include interpreter, tracing/snapshot overhead and native allocations. They are not production server memory. Raw ru_maxrss disagreed with post-exec process values in these workers, so comparisons use `/proc/self/status` VmRSS and VmHWM.

| Source | Traced peak bytes before/after | Change | Traced retained bytes before/after | Live traced blocks before/after | VmHWM KiB before/after | VmRSS KiB before/after |
|---|---:|---:|---:|---:|---:|---:|
| repeated5000 | 1885670/1943437 | +3.1% | 1643509/1676552 | 15687/16277 | 44904/45192 | 44904/45192 |
| varied5000 | 3516018/2068589 | -41.2% | 568091/761501 | 6745/9802 | 46484/43724 | 45092/43724 |


Varied-term transient peak falls while retained traced blocks/bytes increase; the coordinate representation is not a reduction in every memory metric. Repeated-text peak/retained usage rises slightly. These trade-offs are retained because the varied-term latency reduction and eliminated default diagnostics are meaningful without changing output. Peak process memory is measured directly, not inferred by adding allocation sizes.

## Concurrent synthetic analysis and prompt construction

Each level is a fresh process and a fixed burst of 100 submitted jobs after five warmups. Service time runs from worker entry through analysis/prompt completion and includes GIL/scheduling delay. Queue time runs from submission timestamp to worker entry, including submission overhead. This is a deliberately backlogged burst, not steady-state HTTP latency or a production executor proposal. The only additional pools are in this benchmark.

| Source | Threads | Service median ms before/after | Service p95 ms before/after | Queue median ms before/after | Queue p95 ms before/after | Requests/s before/after | Throughput change | CPU quota % before/after | VmHWM KiB before/after |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| repeated5000 | 1 | 11.87/11.62 | 13.21/13.70 | 601.76/603.16 | 1158.03/1138.83 | 80.89/82.20 | +1.6% | 49.9/49.9 | 44384/43456 |
| repeated5000 | 2 | 22.81/22.63 | 33.67/36.22 | 610.25/585.57 | 1168.43/1157.68 | 78.91/79.76 | +1.1% | 50.2/50.2 | 45656/45212 |
| repeated5000 | 4 | 44.07/38.89 | 102.31/107.79 | 602.87/568.43 | 1198.14/1130.21 | 73.62/79.15 | +7.5% | 50.4/50.4 | 49000/48784 |
| repeated5000 | 8 | 71.47/71.59 | 211.50/215.61 | 359.65/418.85 | 941.76/988.71 | 75.53/76.63 | +1.5% | 50.6/50.7 | 53976/54240 |
| varied5000 | 1 | 10.60/7.11 | 13.99/8.28 | 547.31/354.40 | 1032.97/688.75 | 90.64/134.13 | +48.0% | 49.9/49.9 | 45284/43240 |
| varied5000 | 2 | 21.69/12.85 | 31.85/23.41 | 549.09/351.62 | 1053.34/705.08 | 87.66/130.32 | +48.7% | 50.1/50.2 | 48648/44312 |
| varied5000 | 4 | 41.73/24.51 | 80.16/49.56 | 494.35/286.63 | 1023.23/621.82 | 85.18/133.51 | +56.7% | 50.3/50.3 | 53960/46484 |
| varied5000 | 8 | 79.84/39.52 | 179.89/123.35 | 338.02/188.21 | 890.44/541.84 | 80.96/130.25 | +60.9% | 50.6/50.6 | 62888/51160 |


More NLP threads do not increase throughput in these measurements; service/queue tails and memory can rise. Roughly 50% of the two-core quota corresponds to about one busy core. Async provider I/O is a separate issue and is not changed. No production NLP pool, multiprocessing or async analysis is introduced.

## Cold initialization

Measurements begin after the shared test guard and harness imports unless labeled fresh-process wall time; that wall value includes interpreter/guard/harness startup and subprocess overhead. Direct comparison-service import does not preload the optional diagnostic module. NLP cold workers import the analysis/prompt/explicit-diagnostic modules, then perform their first maximum-source operation. No model weights exist. Five observations expose local variance but do not establish cold p95.

| Measurement | Before median ms (min–max) | After median ms (min–max) | Median change |
|---|---:|---:|---:|
| Analysis/prompt/diagnostic module import | 276.77 (129.95–419.79) | 129.36 (125.50–355.18) | -53.3% |
| First max analysis + prompt | 35.16 (22.37–80.36) | 23.69 (21.48–31.60) | -32.6% |
| Analysis-worker full process wall | 778.85 (518.03–1084.80) | 589.02 (518.05–771.24) | -24.4% |
| Direct ComparisonService import | 928.04 (908.74–1468.02) | 929.41 (883.78–1266.42) | +0.1% |
| Comparison-import full process wall | 1522.06 (1473.35–2070.42) | 1526.77 (1409.59–1941.73) | +0.3% |


Maximum direct VmHWM for analysis_prompt cold workers: 43,972 -> 43,952 KiB.


Maximum direct VmHWM for generation_import cold workers: 103,880 -> 103,632 KiB.


Cold measurements have sizable host/filesystem variance; no startup speedup is claimed. The cold comparison import is not a running FastAPI server or authenticated provider session.

## Parity and verification

All 27 frozen full profiles and both complete system/user prompt pairs are exactly equal before/after. All 17 existing Batch 2 capture profiles/prompts also match. Keyword ordering, ties, offsets, attribution, target, time, uncertainty, negation, relationships and unresolved outcomes are included in full profile equality. The two-max-draft diagnostic report is exactly equal. The renderer asserts this parity rather than reporting it from memory.

Baseline: 113 backend tests and 7 frontend tests passed; 51 pins match. Final: 121 backend tests passed. Added checks compare all frozen outputs, 40 fixed-seed Unicode/tie/boundary cases against the old algorithm, retained keyword model construction, normalized-key reuse and complete candidate/Judge/response behavior in full, partial-provider and unavailable-Judge cases. Existing API, manual-review and error-classification suites remain active. The separate default-path check ensures no automatic diagnostics are invoked; explicit analyzer checks still run. Final frontend/dependency/whitespace results are recorded in the Day 5 implementation record.

## Linguistic measurement decisions

| Measurement | Current consumer | Batch 3 decision |
|---|---|---|
| technical_mentions | Narrative technical-insight decision; diagnostic report | Compute and preserve |
| word_count | Style-signal minimum sample; diagnostic report/thresholds | Compute and preserve |
| sentence_lengths and sentence_count | Mean/dispersion; full profile and diagnostics | Preserve exact contract |
| average_sentence_length, sentence_length_sd | Full profile and explicit diagnostics; no direct prompt consumer | Retain; skipping changes profile semantics |
| paragraphs, first/second/third-person, contractions, questions, exclamations, lexical_diversity | Full profile and explicit diagnostics; some token checks also produce internal style signals | Retain; no fabricated zero or empty value |
| style_signals | Profile integrity and diagnostics/history; Batch 2 prompt omits them | Retain full parity; reuse normalized keys |


No numeric linguistic measurements are serialized directly in Batch 2 prompts. Technical mentions affect optional narrative decisions indirectly. Contextual extraction does not need these measurement objects. Span/reference integrity checks consume evidence, not statistics. Some measurements are diagnostic-only on the current production decision path, but removing them would change an inspectable profile contract and invalidate exact parity; that design change was rejected.

## Optimizations retained and rejected

Retained: coordinate tuples until top-12 selection; exact original ranking/ties; request-local normalized keys reused by phrase windows and source measurements; removal of discarded default diagnostics. Public/selected profile objects remain validated. The explicit diagnostic analyzer is unchanged.

Rejected/deferred after review: skipping measurement fields (contract change); skipping either integrity pass (initial and newly enriched evidence are different validation states); global user-content cache (outside scope); more production NLP threads (measured no throughput benefit); extra regex/dataclass/lazy layers (no separately demonstrated benefit). No claim is made that unimplemented alternatives were benchmarked. Tokenization was already shared and remains so.

## Batch 4 resource proposal and invocation boundary

Keep the existing 2-CPU/512-MiB experimental container envelope. Deterministic single-request compute is predominantly one core; additional threads are not spare throughput. Direct cold comparison-import RSS is about 100 MiB in this run; small analysis-only workers are about 43 MiB, with tracing/concurrency overhead reported above. These are process measurements, not a live-server memory budget.

For an independently approved model experiment, use a provisional incremental RSS allowance of at most 128 MiB for one local model/session per process, leaving room under 512 MiB for the API, providers, concurrent requests and native allocator variance. This is a proposed experiment envelope, not a measured model fit or a promised quality/latency target. Measure actual peak RSS and latency before accepting any weights/runtime; no dependency or model has been selected.

The future invocation belongs after shared source/sentence extraction and before final enrichment/prompt selection, with source spans and existing sentences available for evidence alignment. Preserve original-source fallback and existing typed evidence-defect boundaries; independently specify how model unavailability should fall back to deterministic evidence. Keep a model-disabled ablation using these exact profiles/prompts. No interface, model session/cache, model exception policy, weights or runtime was implemented. Batch 4 remains unstarted.

## Reproduction and scope

Run `python -m tests.benchmarks.day05_batch3 --output /captures/day-05-batch-3-after.json` in the existing backend image with the mounts/flags recorded above. The corpus is already persisted; do not regenerate it to change a comparison. To reproduce before, copy current backend into an isolated workspace directory and overwrite only nlp_service.py, narrative_service.py and comparison_service.py from `tests/benchmarks/frozen/day05_batch2/`; mount that backend read-only at /app/backend with the same tests and image, then write to a distinct capture path. Never revert the active checkout.

The full baseline and optimized captures run sequentially with no concurrent tests. Cold comparison imports were refreshed separately on both versions after removing a harness-only diagnostic preload; warm observations were not changed. `--refresh-cold --output <capture>` repeats only that documented cold subset. Render this report and refresh learning excerpts with `python -m tests.benchmarks.day05_batch3_report` from a repository-mounted offline container. Full checks remain `python -m unittest discover -s tests -t .`, frontend `npm test`, `python -m tests.benchmarks.day05_environment`, `python -m pip check`, and `git diff --check`.

See [Day 5 implementation record](day-05.md) for the complete file inventory/Git boundary, [learning](day-05-batch-3-learning.md) for actual code and line-by-line explanation, and [review register](day-05-review-register.md) for approval status. No writing-quality conclusion follows from these performance results.
