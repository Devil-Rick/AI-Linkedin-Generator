"""Offline source-analysis captures and timings; no generation transport."""
import json
import platform
import resource
from statistics import median
from time import perf_counter

from backend.services.nlp_service import analyze_text

CASES = [
    "Spent three hours debugging FastAPI and Redis. Turns out localhost was the problem.",
    "I tried connecting Redis to FastAPI, but it never connected.",
    "The connection failed twice before it finally worked.",
    "I'm proud of my teammate for completing the project.",
    "My teammate was excited, but I wasn't convinced.",
    "I was frustrated yesterday, but today I'm optimistic.",
    "I spent hours debugging. When it finally worked, I just sat there smiling.",
    "I might try Redis next week.",
    "FastAPI supports asynchronous endpoints.",
    "Docker.",
    "My colleague said she was excited, but I was worried.",
    "I couldn't resolve the issue.",
    "I haven't figured it out yet.",
    "The approach didn't work.",
    "The problem remains unresolved.",
    'I tried the documented "service name", but the connection still fails.',
]
BASE = "I was frustrated by Docker networking. After using the service name, I finally understood why the frontend connected. "


def run():
    results = {"python": platform.python_version(), "runs": 100,
               "scope": "analyze_text only; warm; network disabled; 2 CPU quota; 512 MiB limit",
               "timings": [], "cases": []}
    for size, source in [(14, "Docker Compose"), *[(n, (BASE * 50)[:n]) for n in (550, 3000, 5000)]]:
        analyze_text(source)
        times = []
        for _ in range(100):
            started = perf_counter()
            analyze_text(source)
            times.append((perf_counter() - started) * 1000)
        results["timings"].append({"chars": size, "median_ms": median(times), "p95_ms": sorted(times)[94]})
    for source in CASES:
        p = analyze_text(source)
        results["cases"].append({"source": source, "status": p.status,
            "experiences": [s.model_dump(exclude_none=True) for s in p.experiences],
            "emotions": [s.model_dump(exclude_none=True) for s in p.emotions],
            "narrative_plan": p.narrative_plan.model_dump()})
    results["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    run()
