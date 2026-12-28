"""Request-local, descriptive English writing measurements. Never log the result."""
import re
from collections import defaultdict
from statistics import median, pstdev
from types import SimpleNamespace
from unicodedata import normalize

from backend.services.narrative_service import measure
from backend.services.nlp_service import style_surface

BREAK = re.compile(r"\n(?:[^\S\n]*\n)+")
TAG = re.compile(r"(?<![\w#])#\w+")
ITEM = re.compile(r"^[ \t]*(?:[-*+•]|\d+[.)])[ \t]+\S", re.M)
RATES = ("first_person", "contractions", "questions", "exclamations",
         "technical_mentions", "hashtags")


def _sample(text: str) -> dict | None:
    tokens, sentences, technologies, keys = style_surface(text)
    data = SimpleNamespace(source=text, tokens=tokens, sentences=sentences, entities=technologies)
    features, _ = measure(data, token_keys=keys)
    if not features.word_count:
        return None

    # Match writing_quality's opening definition without normalizing tokens again.
    starts = defaultdict(list)
    cursor = 0
    boundaries = iter(BREAK.finditer(text))
    boundary = next(boundaries, None)
    lengths = [0]
    for sentence, size in zip(sentences, features.sentence_lengths):
        opening = []
        while cursor < len(tokens) and tokens[cursor].start < sentence.end:
            token = tokens[cursor]
            if any(c.isalnum() for c in token.text):
                while boundary and token.start >= boundary.end():
                    if lengths[-1]:
                        lengths.append(0)
                    boundary = next(boundaries, None)
                lengths[-1] += 1
                if len(opening) < 2:
                    opening.append(cursor)
            cursor += 1
        if size >= 3:
            a, b = opening
            start, end = tokens[a].start, tokens[b].end
            starts[keys[a], keys[b]].append(
                {"start": start, "end": end, "text": text[start:end]})

    first_sentence = next(span for span, n in zip(sentences, features.sentence_lengths) if n)
    metrics = features.model_dump()
    metrics.update(
        paragraph_words=lengths, paragraph_word_sd=pstdev(lengths),
        hashtags=len(TAG.findall(text)), list_lines=len(ITEM.findall(text)),
        nonblank_lines=sum(bool(line.strip()) for line in text.splitlines()),
        opening_question=first_sentence.text.endswith(("?", "？")),
        closing_question=text.rstrip().endswith(("?", "？")),
        technical_terms=[item.evidence.model_dump() for item in technologies],
        repeated_openings=[hits for hits in starts.values() if len(hits) >= 2],
    )
    metrics["per_100_words"] = {
        name: 100 * metrics[name] / features.word_count for name in RATES
    }
    return metrics


def _aggregate(eligible: dict[int, dict]) -> tuple[dict, list]:
    numeric = {}
    names = ("word_count", "sentence_count", "paragraphs", "average_sentence_length",
             "sentence_length_sd", "paragraph_word_sd", "hashtags", "list_lines")
    columns = {name: [m[name] for m in eligible.values()] for name in names}
    for field in RATES:
        columns[f"{field}_per_100"] = [m["per_100_words"][field] for m in eligible.values()]
    for name, values in columns.items():
        numeric[name] = {"median": median(values), "min": min(values), "max": max(values),
                         "spread": max(values) - min(values), "count": len(values)}

    patterns = {}
    suggestions = []
    rules = {
        "first_person": ("first_person", "occasional", "used first-person words"),
        "closing_question": ("ending", "question", "ended with a question mark"),
    }
    for name in ("first_person", "closing_question", "opening_question", "list_lines",
                 "hashtags", "repeated_openings"):
        refs = [index for index, metrics in eligible.items() if metrics[name]]
        count, total = len(refs), len(eligible)
        patterns[name] = {"support": count, "eligible": total, "samples": refs,
                          "mixed": 0 < count < total}
        if name in rules and count >= 2 and count / total >= 0.75:
            field, value, description = rules[name]
            suggestions.append({
                "field": field, "value": value, "observation": name,
                "samples": refs, "support": count, "eligible": total,
                "explanation": f"{count} of {total} eligible samples {description}.",
                "limitation": "The topic may explain this pattern. Confirm your preference.",
            })
    return {"numeric": numeric, "patterns": patterns}, suggestions


def analyze_samples(samples: list[str]) -> dict:
    """Use one-based input positions for evidence. Offsets are Python [start, end)."""
    if not isinstance(samples, list) or len(samples) > 5:
        raise ValueError("Provide a list of at most five samples.")
    if any(not isinstance(s, str) or len(s) > 5000 for s in samples):
        raise ValueError("Each sample must be text of at most 5,000 characters.")
    if sum(map(len, samples)) > 15000:
        raise ValueError("Combined samples exceed 15,000 characters.")

    seen = {}
    rows = []
    eligible = {}
    for index, text in enumerate(samples, 1):
        row = {"sample": index}
        rows.append(row)
        identity = normalize("NFC", text.replace("\r\n", "\n").strip())
        if not identity:
            row["status"] = "empty"
            continue
        if identity in seen:
            row.update(status="duplicate", duplicate_of=seen[identity])
            continue
        seen[identity] = index
        metrics = _sample(text)
        if metrics is None:
            row["status"] = "no_words"
            continue
        row["metrics"] = metrics
        # Formatting-only lines and isolated punctuation cannot qualify a sample.
        if metrics["word_count"] < 50 or sum(n > 0 for n in metrics["sentence_lengths"]) < 3:
            row["status"] = "too_short"
            continue
        row["status"] = "eligible"
        eligible[index] = metrics

    aggregate, suggestions = _aggregate(eligible) if eligible else ({}, [])
    enough = len(eligible) >= 2
    return {"status": "ready" if enough else "insufficient_evidence",
            "reason": None if enough else "Need two distinct samples with 50 words and three word-bearing sentences each.",
            "samples": rows, "eligible_count": len(eligible),
            "aggregate": aggregate, "suggestions": suggestions}
