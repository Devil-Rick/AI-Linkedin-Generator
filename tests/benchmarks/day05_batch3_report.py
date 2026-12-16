"""Render measured Batch 3 comparisons and actual-code learning excerpts."""
import hashlib
import json
import re
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs/development"


def delta(before, after):
    return (after / before - 1) * 100


def drop_none(value):
    if isinstance(value, dict):
        return {k: drop_none(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [drop_none(v) for v in value]
    return value


def render():
    b = json.loads((DOCS / "day-05-batch-3-before.json").read_text(encoding="utf-8"))
    a = json.loads((DOCS / "day-05-batch-3-after.json").read_text(encoding="utf-8"))
    assert b["corpus_sha256"] == a["corpus_sha256"]
    assert b["snapshots"] == a["snapshots"]
    assert b["diagnostic_snapshot"] == a["diagnostic_snapshot"]
    fixture = json.loads((ROOT / "tests/benchmarks/frozen/day05_batch2_profiles.json").read_text(encoding="utf-8"))
    assert fixture["snapshots"] == b["snapshots"]
    assert fixture["diagnostic_snapshot"] == b["diagnostic_snapshot"]
    historical = json.loads((DOCS / "day-05-batch-2-after.json").read_text(encoding="utf-8"))
    by_name = {row["name"]: row for row in a["snapshots"]}
    for row in historical["cases"]:
        assert by_name[row["name"]]["prompts"] == row["prompts"]
        assert drop_none(by_name[row["name"]]["profile"]) == row["profile"]
    lines = ["# Day 5 Batch 3 — measured performance and parity\n",
             "December 15, 2026. Batch 2 approved; Batch 3 implemented locally for review. No live generation, commit, push, merge or Batch 4 work.\n",
             "The [before](day-05-batch-3-before.json) and [after](day-05-batch-3-after.json) files contain raw observations, complete profiles/prompts, cProfile rows, instrumented source-line timings, allocations, direct process memory, cold starts and thread-burst measurements. Inputs are synthetic, not generated posts. The corpus is versioned at `tests/benchmarks/day05_batch3_corpus.json`.\n",
             f'Corpus SHA-256: `{a["corpus_sha256"]}`. Image `{a["image"]}`; Python {a["python"]}. Identical 2-CPU quota, 512 MiB memory, network none, tracing disabled, read-only backend/tests and existing tests socket/HTTP guard. Every principal warm case has 5 warmups and 100 observations; p95 is observation 95 in sorted order. No GC setting changes or provider calls. Cold measurements use five fresh processes each and report median/range rather than a reliable tail estimate.\n',
             "## Warm latency and throughput\n",
             "Change is `(after / before - 1) * 100`; negative latency change means less time. Throughput is completed sequential observations divided by measured wall time, including the small observation-loop cost. CPU ratios are process CPU seconds / wall seconds, not host-wide utilization. Stage times overlap and must not be summed.\n",
             "| Source | Operation | Median ms before | After | Change | p95 ms before | After | Operations/s before | After |\n|---|---|---:|---:|---:|---:|---:|---:|---:|\n"]
    labels = dict(analysis="Source analysis", surface="Tokenization + segmentation + entities", contextual_analysis="Contextual analysis",
                  measurements="Standalone full linguistic measurements", narrative_plan="Narrative planning", integrity="One explicit integrity pass",
                  context_selection="Prompt context selection", serialization="One human JSON serialization", prompt="Both prompts on reused profile",
                  analysis_prompt="One analysis + both prompts")
    for name in ("short14", "repeated550", "repeated3000", "repeated5000", "varied5000"):
        for key, label in labels.items():
            old, new = b["latency"][name][key], a["latency"][name][key]
            lines.append(f'| {name} | {label} | {old["median_ms"]:.4f} | {new["median_ms"]:.4f} | {delta(old["median_ms"],new["median_ms"]):+.1f}% | {old["p95_ms"]:.4f} | {new["p95_ms"]:.4f} | {old["throughput_per_s"]:.1f} | {new["throughput_per_s"]:.1f} |\n')
    for name, label in [("two_diagnostics", "Explicit two-draft diagnostics"), ("default_generation_local", "Default local generation path")]:
        old, new = b["latency"][name], a["latency"][name]
        lines.append(f'| max source + two max drafts | {label} | {old["median_ms"]:.4f} | {new["median_ms"]:.4f} | {delta(old["median_ms"],new["median_ms"]):+.1f}% | {old["p95_ms"]:.4f} | {new["p95_ms"]:.4f} | {old["throughput_per_s"]:.1f} | {new["throughput_per_s"]:.1f} |\n')
    lines += ["\n`Standalone measurements` uses the unchanged explicit `measure(profile)` behavior. Production reuses its request-local normalized keys; its actual cost is visible in source-only cProfile. `Default local generation` invokes the real ComparisonService with constant offline writer results and a constant review boundary. It includes candidate construction, existing two-writer thread-pool overhead and (before only) discarded diagnostics. It excludes actual provider/Judge computation, network latency and FastAPI HTTP overhead. Explicit diagnostics receive exactly two 12,000-character drafts; default generation retains its existing whitespace normalization.\n",
              "The main gains are varied-term candidate allocation/ranking and removal of discarded request-time diagnostics. Short/repeated-text changes are small/noisy; some measurements regress. No general source-analysis speedup, cold-start improvement or writing-quality improvement is claimed. Historical Batch 0 values are reference points only: the exact old varied-term corpus was not available and is not used to calculate changes.\n",
              "## Profiling evidence\n",
              "cProfile is instrumented and slower than warm observations. Source-only profiles isolate analysis/prompt work; combined profiles also include explicit diagnostics. Line tracing covers actual preprocessing/guards, normalization, token construction, sentence/entity loop, phrase generation and ranking, but nested/caller timings overlap and include instrumentation. The raw source text and line numbers are stored so before/after lines need not be guessed after code movement.\n",
              "| Source | Function | Calls before/after | Instrumented cumulative ms before/after |\n|---|---|---:|---:|\n"]
    for name in ("repeated5000", "varied5000"):
        for function in ("flush", "key", "measure", "__init__", "check_evidence"):
            old = next(row for row in b["source_profiles"][name] if row["function"] == function)
            new = next(row for row in a["source_profiles"][name] if row["function"] == function)
            lines.append(f'| {name} | {function} | {old["calls"]}/{new["calls"]} | {old["cumulative_ms"]:.4f}/{new["cumulative_ms"]:.4f} |\n')
    lines += ["\n`__init__` here is Pydantic BaseModel construction across the source pipeline. Temporary phrase Span and Keyword constructions are eliminated; selected objects still use validated constructors. No `model_construct` or evidence-validation bypass is used. Source tokenization/segmentation was already shared; duplicate tokenization is not a diagnosed source-path defect. Repeated normalization inside phrase windows and measurement was the confirmed repeated work.\n",
              "## Process memory and traced allocations\n",
              "Each row uses a fresh child, imports before tracing, runs GC, and holds one returned profile plus both prompts. Tracemalloc peak is captured before taking its snapshot; live-block count and retained bytes describe that snapshot, not total allocation events or leaks. Process VmRSS/VmHWM include interpreter, tracing/snapshot overhead and native allocations. They are not production server memory. Raw ru_maxrss disagreed with post-exec process values in these workers, so comparisons use `/proc/self/status` VmRSS and VmHWM.\n",
              "| Source | Traced peak bytes before/after | Change | Traced retained bytes before/after | Live traced blocks before/after | VmHWM KiB before/after | VmRSS KiB before/after |\n|---|---:|---:|---:|---:|---:|---:|\n"]
    for name in ("repeated5000", "varied5000"):
        old, new = b["memory"][name], a["memory"][name]
        lines.append(f'| {name} | {old["traced_peak_bytes"]}/{new["traced_peak_bytes"]} | {delta(old["traced_peak_bytes"],new["traced_peak_bytes"]):+.1f}% | {old["traced_retained_bytes"]}/{new["traced_retained_bytes"]} | {old["live_traced_blocks"]}/{new["live_traced_blocks"]} | {old["proc_memory_kib"]["VmHWM"]}/{new["proc_memory_kib"]["VmHWM"]} | {old["proc_memory_kib"]["VmRSS"]}/{new["proc_memory_kib"]["VmRSS"]} |\n')
    lines += ["\nVaried-term transient peak falls while retained traced blocks/bytes increase; the coordinate representation is not a reduction in every memory metric. Repeated-text peak/retained usage rises slightly. These trade-offs are retained because the varied-term latency reduction and eliminated default diagnostics are meaningful without changing output. Peak process memory is measured directly, not inferred by adding allocation sizes.\n",
              "## Concurrent synthetic analysis and prompt construction\n",
              "Each level is a fresh process and a fixed burst of 100 submitted jobs after five warmups. Service time runs from worker entry through analysis/prompt completion and includes GIL/scheduling delay. Queue time runs from submission timestamp to worker entry, including submission overhead. This is a deliberately backlogged burst, not steady-state HTTP latency or a production executor proposal. The only additional pools are in this benchmark.\n",
              "| Source | Threads | Service median ms before/after | Service p95 ms before/after | Queue median ms before/after | Queue p95 ms before/after | Requests/s before/after | Throughput change | CPU quota % before/after | VmHWM KiB before/after |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n"]
    for name in ("repeated5000", "varied5000"):
        for old, new in zip(b["concurrent"][name], a["concurrent"][name], strict=True):
            lines.append(f'| {name} | {new["workers"]} | {old["service"]["median_ms"]:.2f}/{new["service"]["median_ms"]:.2f} | {old["service"]["p95_ms"]:.2f}/{new["service"]["p95_ms"]:.2f} | {old["queue"]["median_ms"]:.2f}/{new["queue"]["median_ms"]:.2f} | {old["queue"]["p95_ms"]:.2f}/{new["queue"]["p95_ms"]:.2f} | {old["throughput_per_s"]:.2f}/{new["throughput_per_s"]:.2f} | {delta(old["throughput_per_s"],new["throughput_per_s"]):+.1f}% | {old["cpu_quota_percent"]:.1f}/{new["cpu_quota_percent"]:.1f} | {old["proc_memory_kib"]["VmHWM"]}/{new["proc_memory_kib"]["VmHWM"]} |\n')
    lines += ["\nMore NLP threads do not increase throughput in these measurements; service/queue tails and memory can rise. Roughly 50% of the two-core quota corresponds to about one busy core. Async provider I/O is a separate issue and is not changed. No production NLP pool, multiprocessing or async analysis is introduced.\n",
              "## Cold initialization\n",
              "Measurements begin after the shared test guard and harness imports unless labeled fresh-process wall time; that wall value includes interpreter/guard/harness startup and subprocess overhead. Direct comparison-service import does not preload the optional diagnostic module. NLP cold workers import the analysis/prompt/explicit-diagnostic modules, then perform their first maximum-source operation. No model weights exist. Five observations expose local variance but do not establish cold p95.\n",
              "| Measurement | Before median ms (min–max) | After median ms (min–max) | Median change |\n|---|---:|---:|---:|\n"]
    for group, key, label in [("analysis_prompt", "import_ms", "Analysis/prompt/diagnostic module import"),
                              ("analysis_prompt", "first_analysis_prompt_ms", "First max analysis + prompt"),
                              ("analysis_prompt", "fresh_process_wall_ms", "Analysis-worker full process wall"),
                              ("generation_import", "orchestration_import_ms", "Direct ComparisonService import"),
                              ("generation_import", "fresh_process_wall_ms", "Comparison-import full process wall")]:
        old, new = [r[key] for r in b["cold"][group]], [r[key] for r in a["cold"][group]]
        lines.append(f'| {label} | {median(old):.2f} ({min(old):.2f}–{max(old):.2f}) | {median(new):.2f} ({min(new):.2f}–{max(new):.2f}) | {delta(median(old),median(new)):+.1f}% |\n')
    for group in ("analysis_prompt", "generation_import"):
        old = max(r["proc_memory_kib"]["VmHWM"] for r in b["cold"][group])
        new = max(r["proc_memory_kib"]["VmHWM"] for r in a["cold"][group])
        lines.append(f'\nMaximum direct VmHWM for {group} cold workers: {old:,} -> {new:,} KiB.\n')
    lines += ["\nCold measurements have sizable host/filesystem variance; no startup speedup is claimed. The cold comparison import is not a running FastAPI server or authenticated provider session.\n",
              "## Parity and verification\n",
              f'All {len(a["snapshots"])} frozen full profiles and both complete system/user prompt pairs are exactly equal before/after. All 17 existing Batch 2 capture profiles/prompts also match. Keyword ordering, ties, offsets, attribution, target, time, uncertainty, negation, relationships and unresolved outcomes are included in full profile equality. The two-max-draft diagnostic report is exactly equal. The renderer asserts this parity rather than reporting it from memory.\n',
              "Baseline: 113 backend tests and 7 frontend tests passed; 51 pins match. Final: 121 backend tests passed. Added checks compare all frozen outputs, 40 fixed-seed Unicode/tie/boundary cases against the old algorithm, retained keyword model construction, normalized-key reuse and complete candidate/Judge/response behavior in full, partial-provider and unavailable-Judge cases. Existing API, manual-review and error-classification suites remain active. The separate default-path check ensures no automatic diagnostics are invoked; explicit analyzer checks still run. Final frontend/dependency/whitespace results are recorded in the Day 5 implementation record.\n",
              "## Linguistic measurement decisions\n",
              "| Measurement | Current consumer | Batch 3 decision |\n|---|---|---|\n",
              "| technical_mentions | Narrative technical-insight decision; diagnostic report | Compute and preserve |\n",
              "| word_count | Style-signal minimum sample; diagnostic report/thresholds | Compute and preserve |\n",
              "| sentence_lengths and sentence_count | Mean/dispersion; full profile and diagnostics | Preserve exact contract |\n",
              "| average_sentence_length, sentence_length_sd | Full profile and explicit diagnostics; no direct prompt consumer | Retain; skipping changes profile semantics |\n",
              "| paragraphs, first/second/third-person, contractions, questions, exclamations, lexical_diversity | Full profile and explicit diagnostics; some token checks also produce internal style signals | Retain; no fabricated zero or empty value |\n",
              "| style_signals | Profile integrity and diagnostics/history; Batch 2 prompt omits them | Retain full parity; reuse normalized keys |\n",
              "\nNo numeric linguistic measurements are serialized directly in Batch 2 prompts. Technical mentions affect optional narrative decisions indirectly. Contextual extraction does not need these measurement objects. Span/reference integrity checks consume evidence, not statistics. Some measurements are diagnostic-only on the current production decision path, but removing them would change an inspectable profile contract and invalidate exact parity; that design change was rejected.\n",
              "## Optimizations retained and rejected\n",
              "Retained: coordinate tuples until top-12 selection; exact original ranking/ties; request-local normalized keys reused by phrase windows and source measurements; removal of discarded default diagnostics. Public/selected profile objects remain validated. The explicit diagnostic analyzer is unchanged.\n",
              "Rejected/deferred after review: skipping measurement fields (contract change); skipping either integrity pass (initial and newly enriched evidence are different validation states); global user-content cache (outside scope); more production NLP threads (measured no throughput benefit); extra regex/dataclass/lazy layers (no separately demonstrated benefit). No claim is made that unimplemented alternatives were benchmarked. Tokenization was already shared and remains so.\n",
              "## Batch 4 resource proposal and invocation boundary\n",
              "Keep the existing 2-CPU/512-MiB experimental container envelope. Deterministic single-request compute is predominantly one core; additional threads are not spare throughput. Direct cold comparison-import RSS is about 100 MiB in this run; small analysis-only workers are about 43 MiB, with tracing/concurrency overhead reported above. These are process measurements, not a live-server memory budget.\n",
              "For an independently approved model experiment, use a provisional incremental RSS allowance of at most 128 MiB for one local model/session per process, leaving room under 512 MiB for the API, providers, concurrent requests and native allocator variance. This is a proposed experiment envelope, not a measured model fit or a promised quality/latency target. Measure actual peak RSS and latency before accepting any weights/runtime; no dependency or model has been selected.\n",
              "The future invocation belongs after shared source/sentence extraction and before final enrichment/prompt selection, with source spans and existing sentences available for evidence alignment. Preserve original-source fallback and existing typed evidence-defect boundaries; independently specify how model unavailability should fall back to deterministic evidence. Keep a model-disabled ablation using these exact profiles/prompts. No interface, model session/cache, model exception policy, weights or runtime was implemented. Batch 4 remains unstarted.\n",
              "## Reproduction and scope\n",
              "Run `python -m tests.benchmarks.day05_batch3 --output /captures/day-05-batch-3-after.json` in the existing backend image with the mounts/flags recorded above. The corpus is already persisted; do not regenerate it to change a comparison. To reproduce before, copy current backend into an isolated workspace directory and overwrite only nlp_service.py, narrative_service.py and comparison_service.py from `tests/benchmarks/frozen/day05_batch2/`; mount that backend read-only at /app/backend with the same tests and image, then write to a distinct capture path. Never revert the active checkout.\n",
              "The full baseline and optimized captures run sequentially with no concurrent tests. Cold comparison imports were refreshed separately on both versions after removing a harness-only diagnostic preload; warm observations were not changed. `--refresh-cold --output <capture>` repeats only that documented cold subset. Render this report and refresh learning excerpts with `python -m tests.benchmarks.day05_batch3_report` from a repository-mounted offline container. Full checks remain `python -m unittest discover -s tests -t .`, frontend `npm test`, `python -m tests.benchmarks.day05_environment`, `python -m pip check`, and `git diff --check`.\n",
              "See [Day 5 implementation record](day-05.md) for the complete file inventory/Git boundary, [learning](day-05-batch-3-learning.md) for actual code and line-by-line explanation, and [review register](day-05-review-register.md) for approval status. No writing-quality conclusion follows from these performance results.\n"]
    rendered = re.sub(r"\|\n\n(?=\|)", "|\n", "\n".join(lines))
    (DOCS / "day-05-batch-3-report.md").write_text(rendered, encoding="utf-8")
    learning = DOCS / "day-05-batch-3-learning.md"
    if learning.exists():
        text = learning.read_text(encoding="utf-8")
        for name in ("nlp_service", "narrative_service", "comparison_service"):
            code = (ROOT / f"backend/services/{name}.py").read_text(encoding="utf-8").rstrip()
            start, end = f"<!-- {name}_START -->", f"<!-- {name}_END -->"
            replacement = f"{start}\n\n```python\n{code}\n```\n\n{end}"
            text = re.sub(re.escape(start) + r".*?" + re.escape(end), lambda _: replacement, text, flags=re.S)
        learning.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    render()
