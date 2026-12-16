"""Offline deterministic prompt captures. Run as a module to enable tests' network guard."""
import argparse
import json
import platform
from statistics import median
from time import perf_counter

from backend.services.nlp_service import analyze_text
from backend.services.prompt_service import PromptService, select_context

CASES = [
    ("technical_discovery", "Spent three hours debugging FastAPI and Redis. Turns out localhost was the problem."),
    ("unresolved", "I tried connecting Redis to FastAPI, but it never connected."),
    ("emotion_progression", "I was frustrated yesterday, but today I'm optimistic."),
    ("third_party", "I'm proud of my teammate for completing the project."),
    ("reaction", "I spent hours debugging. When it finally worked, I just sat there smiling."),
    ("neutral", "FastAPI supports asynchronous endpoints."),
    ("opinion", "I think developers rely too much on frameworks before understanding the underlying concepts."),
    ("sparse", "Docker."),
    ("preferences", "FastAPI supports asynchronous endpoints. Write a concise technical post without hashtags or a closing question."),
    ("hypothetical", "I might experiment with Redis next week."),
    ("reported", "My colleague said she was excited, but I was worried."),
    ("negated", "I am not proud of this result."),
    ("chronology", "It works now, but it failed yesterday."),
    ("after", "It worked after it failed."),
    ("uncertain", "The connection never failed."),
    ("future_recognized", "I might try Redis next week."),
    ("quoted_object", 'I tried the documented "service name", but the connection still fails.'),
]


def sizes(prompt):
    payload = json.loads(prompt.user)
    return dict(system=len(prompt.system), human=len(prompt.user),
                total=len(prompt.system) + len(prompt.user),
                context=len(json.dumps(payload.get("context", {}), ensure_ascii=False))
                if "context" in payload else 0)


def capture():
    result = {"python": platform.python_version(), "runs": 100, "context_model_enabled": False,
              "scope": "2 CPUs; 512 MiB; network none; tests socket/HTTP guard; tracing disabled; no generation",
              "units": "Unicode characters, not provider tokens; warm latency in milliseconds",
              "cases": []}
    for name, source in CASES:
        style = "Practical"
        profile = analyze_text(source)
        prompts = PromptService.build_prompts(source, style, "Engineers", profile)
        prompt_times, combined_times = [], []
        for _ in range(100):
            start = perf_counter()
            PromptService.build_prompts(source, style, "Engineers", profile)
            prompt_times.append((perf_counter() - start) * 1000)
            start = perf_counter()
            PromptService.build_prompts(source, style, "Engineers", analyze_text(source))
            combined_times.append((perf_counter() - start) * 1000)
        result["cases"].append(dict(name=name, source=source, style=style,
            profile=profile.model_dump(exclude_none=True), context=select_context(profile),
            prompts=[vars(p) for p in prompts], sizes=[sizes(p) for p in prompts],
            timing={label: {"median_ms": median(values), "p95_ms": sorted(values)[94]}
                    for label, values in [("prompt", prompt_times), ("nlp_and_prompt", combined_times)]}))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    if args.baseline:
        from tests.benchmarks.frozen.day05_batch1_prompt import PromptService, select_context
    from pathlib import Path
    Path(args.output).write_text(json.dumps(capture(), ensure_ascii=False, indent=2), encoding="utf-8")
