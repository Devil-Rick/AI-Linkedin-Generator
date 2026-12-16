# Day 5 review register

Updated December 15, 2026. Batch 2 approved and its baseline revalidated (113 backend/7 frontend; 51 pins). Batch 3 implemented locally for review (121 backend). No commit/push/merge. Batch 4 has not started.

| Item | Decision | Evidence / next boundary |
|---|---|---|
| Fragment effort and discovery | Corrected in Batch 1 | Captures 1; no fabricated fix |
| Negative and unresolved outcomes | Corrected in Batch 1 | Captures 2–3, 12–16; chronology regressions |
| Actor, emotion target and time | Corrected in Batch 1 | Captures 4–6, 11; literal attribution retained |
| Broad quoted/reported filtering | Corrected in Batch 1 | Quoted object retained; reported matches qualified |
| Source fallback vs defects | Corrected in Batch 1 | Typed evidence fallback; sanitized unexpected error propagation |
| Qualified-signal prompt filtering | Necessary Batch 1 safeguard | Prevents newly retained signals becoming author hints; no prompt redesign |
| Full compact event context and flexible prompts | Implemented in approved Batch 2 | Exact qualified clauses, local discourse links and optional angles; no prescribed opening/ending |
| Remove discarded draft diagnostics | Implemented in approved Batch 3 | Default generation goes directly to Judge; explicit analyzer retained |
| Allocation and shared-key optimization | Implemented in approved Batch 3 | Exact output parity; varied-term median -35.5%; small/noisy repeated-text changes |
| Contextual classifier / dependencies / weights | Not implemented | Separate approval and local resource/quality experiment |
| Native async migration | Not implemented | Separate lifecycle and response-parity investigation |
| Live four-way benchmark | Prepared methodology only | No calls authorized or executed |
| LangGraph and refinement | Postponed | Current user scope overrides historical roadmap schedule |

See [implementation and measured evidence](day-05.md), [learning summary](day-05-learning-summary.md), [before](day-05-batch-1-before.json) and [after](day-05-batch-1-after.json). All 51 dependency pins and the existing provider/Judge/API architecture are preserved. The three pre-existing frontend CSS changes remain unrelated work.

Batch 2: [complete before/after prompts](day-05-batch-2-prompts.md), [learning and actual production code](day-05-batch-2-learning.md), [before measurements](day-05-batch-2-before.json), [after measurements](day-05-batch-2-after.json). Historical A/B/C arms are frozen separately from original committed source; their 5,480/10,430/13,680 character totals match the historical record. New snapshot is deterministic and model-disabled. All 51 runtime pins match; pip and whitespace checks pass. No live provider calls or writing-quality claims. Review Batch 2 before authorizing Batch 3.

Batch 3 now supersedes the previous approval checkpoint: [measured report](day-05-batch-3-report.md), [actual production code and explanations](day-05-batch-3-learning.md), [before](day-05-batch-3-before.json), [after](day-05-batch-3-after.json). Default local processing median 41.763 -> 12.797 ms; varied-term traced peak -41.2%, repeated-source traced peak +3.1%. More NLP threads did not raise throughput. All 27 profiles and complete prompt pairs, all 17 existing captures and explicit diagnostic output match exactly. Review Batch 3 before independently approving the Batch 4 model/resource experiment. No local model interface or weights were introduced.

## Day 5 Batch 4 acquisition checkpoint

Batch 3 approved. Fresh offline checks passed 121 backend tests, seven frontend tests and 51 runtime pins on Python 3.13.18. Existing performance numbers are archived paired measurements. The candidate is SamLowe/roberta-base-go_emotions-onnx at 90ee0c1c4796d370e68968687b8ba51fc11224f4. See day-05-batch-4-manifest.json for repository metadata and day-05-batch-4-resolution.json for all 14 exact additional wheels and hashes. The acquisition whitelist is onnx/model_quantized.onnx, onnx/tokenizer.json, onnx/config.json, onnx/tokenizer_config.json, onnx/special_tokens_map.json and onnx/ort_config_quantized.json. Other repository files in the metadata inventory are excluded. Verify the weight SHA-256, byte sizes and ordinary Git blob IDs before loading local assets. Use an ignored test-results/day05-batch4-assets revision directory mounted read-only. The model card declares MIT. Retain the license and copyright notices for distribution. A 2 CPU, 512 MiB isolated experiment will measure whether the model fits. Published weights occupy 119.6 MiB alone. The proposed 128 MiB incremental RSS budget is tight. Wheel downloads total 49,990,693 bytes. Allow roughly 150–250 MB additional unpacked image space as a planning estimate. Assets are mounted separately. Explicit acquisition approval is pending.

The pinned export config describes dynamic 8-bit integer quantization and 28 RoBERTa emotion labels. Its subword tokenizer supplies model vocabulary IDs. The encoder assigns scores to a sequence. Scores alone cannot establish who experienced a feeling. Graph shape, numerical outputs, memory, latency and professional-writing utility require the approved offline experiment.

Batch 4 acquisition was approved and the isolated experiment completed. Decision D retains deterministic NLP. See [actual results, code walkthrough and resource measurements](day-05-batch-4-report.md). Batch 5 awaits separate approval.

Batch 4 decision D is approved: retain deterministic NLP. On the synthetic evaluation, the classifier recovered two similar smiling cues among seven opportunities, missed five and abstained on all 23 briefs needing no extra cue. Its negation guard missed positive reactions. Loaded RSS rose 179 MiB against a provisional 128 MiB allowance. Generated-writing gains remain unmeasured. Batch 5 prepared 144 frozen writer requests, including a matched NLP ablation and blind worksheet. See [benchmark protocol](batch5/README.md). Batch 6 awaits separate approval.
