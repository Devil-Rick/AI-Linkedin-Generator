"""Request-local draft diagnostics. All evidence offsets index the draft in code points."""
import re
from collections import defaultdict
from types import SimpleNamespace

from pydantic import BaseModel

from backend.schemas.writing_intelligence import EvidenceIntegrityError, Span, LinguisticFeatures
from backend.services.nlp_service import key, surface, STOP
from backend.services.narrative_service import measure

FORMULA = re.compile(r"\b(?:i['’]m thrilled to announce|excited to share my latest learning journey|"
                     r"in today['’]s rapidly evolving world|game[-‑– ]changer|the biggest takeaway|"
                     r"here['’]s the thing|let['’]s dive in|never stop learning)\b", re.I)
NUMBER = re.compile(r"(?<!\w)\d+(?:[.,]\d+)*(?:\s?%)?(?!\w)")


class Finding(BaseModel):
    kind: str
    count: int
    draft_evidence: list[Span]


class DraftReport(BaseModel):
    measurements: LinguisticFeatures
    characters: int
    hashtags: int
    findings: list[Finding]
    retained_terms: list[str]
    absent_terms: list[str]
    limited_sample: bool


class ComparisonDiagnostics(BaseModel):
    reports: list[DraftReport]
    bigram_jaccard: float | None


def analyze_candidates(source: str, drafts: list[str], *, source_entities=None) -> ComparisonDiagnostics:
    if len(source) > 5000 or len(drafts) > 2 or any(len(d) > 12000 for d in drafts):
        raise ValueError("Input exceeds generation limits")
    if source_entities is None:
        source_entities = surface(source)[2]
    terms = {key(e.evidence.text) for e in source_entities if e.kind == "technology"}
    numbers = {m.group() for m in NUMBER.finditer(source)}
    cache = {}
    for draft in dict.fromkeys(drafts):
        tokens, sentences, entities = surface(draft)
        features, _ = measure(SimpleNamespace(source=draft,tokens=tokens,sentences=sentences,entities=entities))
        groups = defaultdict(list)
        pairs = set()
        def add(kind, label, start, end):
            groups[kind,label].append(Span(start=start,end=end,text=draft[start:end]))
        for match in FORMULA.finditer(draft):
            add("possible_formula",key(match.group()),*match.span())
        for match in NUMBER.finditer(draft):
            if match.group() not in numbers:
                add("new_number",match.group(),*match.span())
        seen = set()
        for e in entities:
            if e.kind == "technology":
                term = key(e.evidence.text)
                seen.add(term)
                if term not in terms:
                    add("draft_only_term",term,e.evidence.start,e.evidence.end)
        cursor = 0
        for sentence in sentences:
            words = []
            while cursor < len(tokens) and tokens[cursor].start < sentence.end:
                t = tokens[cursor]
                cursor += 1
                if any(c.isalnum() for c in t.text):
                    words.append(t)
            keys = [key(t.text) for t in words]
            pairs.update(zip(keys,keys[1:]))
            if len(keys) >= 2:
                add("duplicate_sentence",tuple(keys),sentence.start,sentence.end)
            if len(keys) >= 3:
                add("opening",tuple(keys[:2]),words[0].start,words[1].end)
            for i in range(len(keys)-2):
                gram = keys[i:i+3]
                if any(w not in STOP for w in gram):
                    add("phrase",tuple(gram),words[i].start,words[i+2].end)
            for word,t in zip(keys,words):
                if len(word)>3 and word not in STOP and word not in seen:
                    add("term",word,t.start,t.end)
        findings = []
        minimum = {"opening":3,"term":4,"phrase":2,"duplicate_sentence":2}
        for (kind,_), spans in groups.items():
            if len(spans) < minimum.get(kind,1):
                continue
            if kind in {"term","phrase","opening"} and features.word_count < 9:
                continue
            findings.append(Finding(kind=kind,count=len(spans),draft_evidence=spans[:5]))
        report = DraftReport(measurements=features,characters=len(draft),
            hashtags=len(re.findall(r"(?<!\w)#\w+",draft)),findings=findings,
            retained_terms=sorted(terms & seen),absent_terms=sorted(terms-seen),
            limited_sample=features.word_count<9)
        if any(draft[s.start:s.end] != s.text for f in findings for s in f.draft_evidence):
            raise EvidenceIntegrityError("Draft evidence mismatch")
        cache[draft] = report,pairs
    similarity = None
    if len(drafts)==2:
        a,b = (cache[d][1] for d in drafts)
        if a and b:
            similarity = len(a & b)/len(a | b)
    return ComparisonDiagnostics(reports=[cache[d][0] for d in drafts],bigram_jaccard=similarity)
