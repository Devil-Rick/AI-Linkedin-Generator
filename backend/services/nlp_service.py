"""Offline English extraction for source briefs and shared surface analysis."""
import re
import unicodedata
from collections import defaultdict

from backend.schemas.writing_intelligence import Entity, Keyword, Span, WritingIntelligenceProfile

# Alternatives with internal punctuation come before the single-symbol fallback.
TOKEN = re.compile(r"(?:e\.g\.|i\.e\.|(?:[A-Z]\.){2,}|(?:Dr|Mr|Mrs|Ms|Prof|vs)\.)|\w+(?:[.’'-]\w+)*(?:\+\+|#)?|[^\s]", re.I)
TECH = {"docker", "fastapi", "postgresql", "redis", "python", "c++", "c#", "node.js", "react"}
STOP = set(("a an the and or but of to for by with in on at as from is are was were be been "
            "i we he she they it this that my our your his her their me us them you "
            "not no never didn't doesn't don't can't couldn't did do does had have has "
            "used using tried learned built about then after before finally").split())


def key(text):
    return unicodedata.normalize("NFC", text).casefold().replace("’", "'")


def surface(source):
    def span(start, end):
        return Span(start=start, end=end, text=source[start:end])

    tokens = [span(*match.span()) for match in TOKEN.finditer(source)]
    sentences, entities = [], []


    sentence_start = 0


    i = 0
    while i < len(tokens):
        token = tokens[i]
        term = key(token.text)
        next_token = tokens[i+1] if i+1 < len(tokens) else None
        if i and "\n" in source[tokens[i-1].end:token.start]:

            if sentence_start < i:
                sentences.append(span(tokens[sentence_start].start, tokens[i-1].end))
            sentence_start = i
        if term in TECH:
            evidence = token
            if next_token and source[token.end:next_token.start].strip(" \t") == "":
                if ((term == "docker" and key(next_token.text) == "compose") or
                        (term == "python" and re.fullmatch(r"\d+(?:\.\d+)*", next_token.text))):
                    evidence = span(token.start, next_token.end)
            entities.append(Entity(kind="technology", evidence=evidence))

        if re.fullmatch(r"\d+(?:\.\d+)*", term):
            entities.append(Entity(kind="number", evidence=token))
        if token.text in ".!?。！？…" and (not next_token or next_token.text not in ".!?。！？…"):
            sentences.append(span(tokens[sentence_start].start, token.end))
            sentence_start = i+1
        i += 1
    if sentence_start < len(tokens):
        sentences.append(span(tokens[sentence_start].start, tokens[-1].end))

    return tokens, sentences, entities


def analyze_text(source: str) -> WritingIntelligenceProfile:
    if not isinstance(source, str):
        raise TypeError("source must be a string")
    if len(source) > 5000:
        raise ValueError("source exceeds the 5000-character brief limit")

    tokens, sentences, entities = surface(source)
    known = {" ".join(key(e.evidence.text).split()) for e in entities if e.kind == "technology"}
    occurrences = defaultdict(list)
    run = []

    def span(start, end):
        return Span(start=start, end=end, text=source[start:end])

    def flush():
        # Keep adjacent content words as phrases, and the component words as candidates.
        for end in range(1, len(run) + 1):
            for size in range(1, min(3, end) + 1):
                evidence = span(run[end-size].start, run[end-1].end)
                occurrences[" ".join(key(t.text) for t in run[end-size:end])].append(evidence)
        run.clear()

    for i, token in enumerate(tokens):
        term = key(token.text)
        if i and "\n" in source[tokens[i-1].end:token.start]:
            flush()
        if token.text[0].isalnum() and term not in STOP and not term.endswith("n't"):
            run.append(token)
        else:
            flush()
    flush()
    ranked = []
    for phrase, evidence in occurrences.items():
        if not any(c.isalpha() for c in phrase) or len(phrase) < 2:
            continue
        score = 4 * len(evidence) + 3 * (phrase in known) + min(2, phrase.count(" "))
        ranked.append(Keyword(text=evidence[0].text, rank_score=score, occurrences=evidence))
    ranked.sort(key=lambda item: (-item.rank_score, item.occurrences[0].start, item.text))
    keywords = ranked[:12]
    topics = []
    if sum(any(c.isalpha() for c in t.text) for t in tokens) >= 2:
        for item in keywords:
            candidate = item.occurrences[0]
            if not any(candidate.start < other.end and other.start < candidate.end for other in topics):
                topics.append(candidate)
            if len(topics) == 3:
                break
    from backend.services.context_analysis import analyze_context
    from backend.services.narrative_service import enrich_profile
    profile = WritingIntelligenceProfile(**analyze_context(source, sentences), source=source, tokens=tokens, sentences=sentences,
        entities=entities, keywords=keywords, primary_topic=topics[0] if topics else None,
        secondary_topics=topics[1:], status="analyzed" if topics else "insufficient_context")
    return enrich_profile(profile)
