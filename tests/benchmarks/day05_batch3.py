"""Reproducible synthetic Batch 3 profiling. Module execution enables tests' network guard."""
import argparse
import cProfile
import gc
import hashlib
import json
import linecache
import platform
import pstats
import resource
import subprocess
import sys
import tracemalloc
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import median
from time import perf_counter, process_time

CORPUS = Path(__file__).with_name("day05_batch3_corpus.json")


def process_memory():
    values = {}
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith(("VmRSS:", "VmHWM:")):
            key, value, _ = line.split()
            values[key.rstrip(":")] = int(value)
    return values


def make_corpus():
    from tests.benchmarks.day05_prompts import CASES
    base = "I was frustrated by Docker networking. After using the service name, I finally understood why the frontend connected. "
    varied = " ".join(f"term{i:04d}" for i in range(1000))[:5000]
    cases = [dict(name=name, source=source) for name, source in CASES]
    cases += [dict(name="short14", source="Docker Compose"),
              *[dict(name=f"repeated{n}", source=(base * 50)[:n]) for n in (550, 3000, 5000)],
              dict(name="varied5000", source=varied),
              dict(name="unicode", source="🚀 I’m proud of my teammate today. Café café C++ C# Node.js Python 3.13.\n\nIt failed initially, but it finally worked."),
              dict(name="empty", source=""),
              dict(name="punctuation", source="... ! ? 😀"),
              dict(name="ties", source="Alpha beta. Gamma delta. Alpha beta. Gamma delta. Docker Compose Python 3.13 Redis."),
              dict(name="conditional", source="If I tried Redis, it worked. I am not proud of this result.")]
    drafts = [("I configured FastAPI with Docker Compose. Redis stores cached values. " * 200)[:12000],
              ("I tried Redis yesterday. The connection still fails. I have no measured result. " * 200)[:12000]]
    CORPUS.write_text(json.dumps(dict(description="Synthetic fixed corpus; not generated posts; original historical corpus unavailable here",
                                    cases=cases, drafts=drafts), ensure_ascii=False, indent=2), encoding="utf-8")


def load_services():
    global analyze_text, surface, PromptService, select_context, analyze_candidates
    from backend.services.nlp_service import analyze_text, surface
    from backend.services.prompt_service import PromptService, select_context
    from backend.services.writing_quality import analyze_candidates


def prompts(source, profile):
    return PromptService.build_prompts(source, "Practical", "Engineers", profile)


def summarize(times):
    ordered = sorted(times)
    return dict(n=len(times), median_ms=median(times), p95_ms=ordered[max(0, (95 * len(times) + 99) // 100 - 1)])


def observe(fn, runs=100):
    for _ in range(5):
        fn()
    times = []
    start_wall, start_cpu = perf_counter(), process_time()
    for _ in range(runs):
        start = perf_counter()
        fn()
        times.append((perf_counter() - start) * 1000)
    elapsed = perf_counter() - start_wall
    return dict(**summarize(times), throughput_per_s=runs / elapsed,
                cpu_core_equivalents=(process_time() - start_cpu) / elapsed,
                observations_ms=times)


def worker(mode, source, drafts, workers):
    if mode == "cold_generation":
        start = perf_counter()
        from backend.services.comparison_service import ComparisonService
        return dict(orchestration_import_ms=(perf_counter() - start) * 1000,
                    peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, proc_memory_kib=process_memory())
    start = perf_counter()
    load_services()
    imported = (perf_counter() - start) * 1000
    if mode == "cold":
        start = perf_counter()
        p = analyze_text(source)
        prompts(source, p)
        return dict(import_ms=imported, first_analysis_prompt_ms=(perf_counter() - start) * 1000,
                    peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, proc_memory_kib=process_memory())
    if mode == "memory":
        gc.collect()
        rss_before = process_memory()
        tracemalloc.start()
        p = analyze_text(source)
        pair = prompts(source, p)
        current, peak = tracemalloc.get_traced_memory()
        snapshot = tracemalloc.take_snapshot()
        live_count = sum(s.count for s in snapshot.statistics("filename"))
        tracemalloc.stop()
        return dict(traced_retained_bytes=current, traced_peak_bytes=peak, live_traced_blocks=live_count,
                    imported_memory_kib=rss_before, proc_memory_kib=process_memory(),
                    peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    prompt_chars=sum(len(p.system) + len(p.user) for p in pair))
    if mode == "concurrent":
        def task(submitted):
            start = perf_counter()
            p = analyze_text(source)
            prompts(source, p)
            return (perf_counter() - start) * 1000, (start - submitted) * 1000
        # Fixed-size bursts make backlog queueing explicit; 100 requests per level.
        for _ in range(5):
            task(perf_counter())
        services, queues = [], []
        cpu, start = process_time(), perf_counter()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(task, perf_counter()) for _ in range(100)]
            for future in futures:
                service, queue = future.result()
                services.append(service)
                queues.append(queue)
        elapsed = perf_counter() - start
        return dict(workers=workers, requests=100, service=summarize(services), queue=summarize(queues),
                    elapsed_s=elapsed, throughput_per_s=100 / elapsed,
                    cpu_core_equivalents=(process_time() - cpu) / elapsed,
                    cpu_quota_percent=(process_time() - cpu) / elapsed / 2 * 100,
                    peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, proc_memory_kib=process_memory())


def child(mode, name, workers=1):
    start = perf_counter()
    output = subprocess.check_output([sys.executable, "-m", "tests.benchmarks.day05_batch3",
                                      "--worker", mode, "--case", name, "--workers", str(workers)], text=True)
    result = json.loads(output)
    result["fresh_process_wall_ms"] = (perf_counter() - start) * 1000
    return result


def profile_cost(source, drafts=None):
    profiler = cProfile.Profile()
    profiler.enable()
    p = analyze_text(source)
    prompts(source, p)
    if drafts is not None:
        analyze_candidates(source, drafts, source_entities=p.entities)
    profiler.disable()
    rows = []
    for (file, line, name), (primitive, calls, own, total, _) in pstats.Stats(profiler).stats.items():
        rows.append(dict(file=file, line=line, function=name, calls=calls, self_ms=own * 1000, cumulative_ms=total * 1000))
    rows.sort(key=lambda r: -r["cumulative_ms"])
    return rows[:65]


def trace_lines(source):
    # Instrumentation is intentionally separate from warm latency observations.
    totals, counts, last = defaultdict(float), defaultdict(int), {}
    def trace(frame, event, arg):
        file = frame.f_code.co_filename
        if not file.endswith("services/nlp_service.py"):
            return None
        now = perf_counter()
        previous = last.pop(id(frame), None)
        if previous:
            totals[previous[0]] += now - previous[1]
        if event == "line":
            key = (file, frame.f_lineno)
            counts[key] += 1
            last[id(frame)] = (key, now)
        return trace
    sys.settrace(trace)
    try:
        analyze_text(source)
    finally:
        sys.settrace(None)
    return [dict(line=line, source=linecache.getline(file, line).strip(), hits=counts[(file, line)],
                 instrumented_ms=totals[(file, line)] * 1000)
            for file, line in sorted(totals)]


def generation_setup(source, drafts):
    from unittest.mock import patch
    from backend.schemas.post_request import PostRequest
    from backend.services.comparison_service import ComparisonService
    request = PostRequest(learning_text=source, audience="Engineers")
    # Measure the actual production call path with constant offline writer results
    # and a constant review boundary. This includes its existing writer thread pool.
    patches = [patch("backend.services.comparison_service.LLMService.generate_gemini", return_value=drafts[0]),
               patch("backend.services.comparison_service.LLMService.generate_groq", return_value=drafts[1]),
               patch("backend.services.comparison_service.review_candidates", return_value=None),
               patch("backend.services.comparison_service.event"),
               patch("backend.services.comparison_service.operation")]
    from contextlib import ExitStack
    with ExitStack() as stack:
        for p in patches:
            stack.enter_context(p)
        return observe(lambda: ComparisonService.generate(request))


def capture():
    load_services()
    corpus = json.loads(CORPUS.read_text(encoding="utf-8"))
    sources = {c["name"]: c["source"] for c in corpus["cases"]}
    drafts = corpus["drafts"]
    result = dict(python=platform.python_version(), corpus_sha256=hashlib.sha256(CORPUS.read_bytes()).hexdigest(),
                  method="100 warm observations after 5 warmups; 2 CPU quota; 512 MiB; network none; tracing off; tests network guard",
                  image="sha256:9025b4043ed13e31d329ebe6b69d2c676755a8088d4149df4aba0f015b9eff19",
                  latency={}, snapshots=[], profiles={}, source_profiles={}, line_profiles={}, memory={}, concurrent={}, cold={})
    for case in corpus["cases"]:
        source = case["source"]
        p = analyze_text(source)
        result["snapshots"].append(dict(**case, profile=p.model_dump(), prompts=[vars(p) for p in prompts(source, p)]))
    principal = ["short14", "repeated550", "repeated3000", "repeated5000", "varied5000"]
    for name in principal:
        source = sources[name]
        p = analyze_text(source)
        from backend.services.context_analysis import analyze_context
        from backend.services.narrative_service import measure, plan
        payload = json.loads(prompts(source, p)[0].user)
        result["latency"][name] = dict(
            source_chars=len(source), analysis=observe(lambda: analyze_text(source)),
            surface=observe(lambda: surface(source)), context_selection=observe(lambda: select_context(p)),
            contextual_analysis=observe(lambda: analyze_context(source, p.sentences)),
            measurements=observe(lambda: measure(p)), narrative_plan=observe(lambda: plan(p, p.linguistic_features)),
            integrity=observe(p.check_evidence), serialization=observe(lambda: json.dumps(payload, ensure_ascii=False)),
            prompt=observe(lambda: prompts(source, p)),
            analysis_prompt=observe(lambda: prompts(source, analyze_text(source))))
    source = sources["repeated5000"]
    p = analyze_text(source)
    result["latency"]["two_diagnostics"] = observe(lambda: analyze_candidates(source, drafts, source_entities=p.entities))
    result["diagnostic_snapshot"] = analyze_candidates(source, drafts, source_entities=p.entities).model_dump()
    result["latency"]["default_generation_local"] = generation_setup(source, drafts)
    for name in ("repeated5000", "varied5000"):
        result["profiles"][name] = profile_cost(sources[name], drafts)
        result["source_profiles"][name] = profile_cost(sources[name])
        result["line_profiles"][name] = trace_lines(sources[name])
        result["memory"][name] = child("memory", name)
        result["concurrent"][name] = [child("concurrent", name, n) for n in (1, 2, 4, 8)]
    result["cold"]["analysis_prompt"] = [child("cold", "repeated5000") for _ in range(5)]
    result["cold"]["generation_import"] = [child("cold_generation", "repeated5000") for _ in range(5)]
    result["peak_parent_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--make-corpus", action="store_true")
    parser.add_argument("--output")
    parser.add_argument("--worker")
    parser.add_argument("--refresh-cold", action="store_true")
    parser.add_argument("--case", default="repeated5000")
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    if args.make_corpus:
        make_corpus()
    elif args.refresh_cold:
        path = Path(args.output)
        result = json.loads(path.read_text(encoding="utf-8"))
        result["cold"]["generation_import"] = [child("cold_generation", "repeated5000") for _ in range(5)]
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    elif args.worker:
        corpus = json.loads(CORPUS.read_text(encoding="utf-8"))
        source = next(c["source"] for c in corpus["cases"] if c["name"] == args.case)
        print(json.dumps(worker(args.worker, source, corpus["drafts"], args.workers)))
    else:
        Path(args.output).write_text(json.dumps(capture(), ensure_ascii=False, indent=2), encoding="utf-8")
