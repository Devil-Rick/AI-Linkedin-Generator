"""English clause-level cues. All evidence coordinates refer to the unchanged brief."""
import re

from backend.schemas.writing_intelligence import Emotion, Signal, Span

WORDS = dict(excited="excitement", curious="curiosity", happy="joy", delighted="joy",
             satisfied="satisfaction", proud="pride", relieved="relief", frustrated="frustration",
             confused="confusion", surprised="surprise", impressed="admiration",
             determined="determination", disappointed="disappointment", grateful="gratitude")
ADJECTIVE = "|".join(WORDS)
DIRECT = re.compile(r"\bI(?:['’]m| (?P<verb>am|was|feel|felt))\s+"
                    rf"(?:(?:genuinely|really|initially|very|so)\s+)*(?P<first>{ADJECTIVE})\b"
                    rf"(?:\s+and\s+(?P<second>{ADJECTIVE})\b)?", re.I)
INFERRED = re.compile(r"\bI couldn['’]t wait to (?:try|build|explore|experiment)\b", re.I)
FRUSTRATING = re.compile(r"\b(?:the frustrating part was|the documentation was frustrating)\b", re.I)
# Ignore reported speech, conditional clauses and predictions conservatively.
QUOTES = re.compile(r'''"[^"]*(?:"|$)|“[^”]*(?:”|$)|‘[^’]*(?:’|$)|(?<!\w)'[^'\n]*(?:'(?!\w)|$)''')
HOLD = re.compile(r"\b(?:if|hypothetically|suppose|expected to|might|would|pretend|said|wrote|thought that)\b", re.I)
CLAUSE = re.compile(r"[^,;!?。！？…]+")
CONTRAST = re.compile(r"\b(?:but|whereas|although|and then|and (?=I\b))\b", re.I)

# Label, anchor. Experience evidence is the whole matched clause so objects survive.
EVENTS = {
    "effort": r"\bI spent\b.+\b(?:debugging|trying|working|learning)\b",
    "challenge": r"\b(?:struggl(?:ed|ing)|kept failing|debugging .+ issue|attempt cracked|frustrating part|was frustrating)\b",
    "action": r"\bI (?:tried|built|changed|implemented|configured|fixed|tested|replaced)\b",
    "approach": r"\b(?:after|by) (?:implementing|running|using|changing)\b|\bto use the service name\b",
    "discovery": r"\b(?:I (?:finally )?(?:understood|discovered|realized)|it finally (?:clicked|made sense))\b",
    "outcome": r"\b(?:finally connected|second one survived|it worked|now it works|attempt cracked|kept failing)\b",
    "learning": r"\b(?:I learned|I learnt|I finally understood)\b",
    "reflection": r"\b(?:looking back|in retrospect)\b",
    "future_intention": r"\bI (?:plan|intend) to\b",
}
INTENTS = {
    "ask_question": r"^\s*(?:how|why|what|when|can|should|does|is)\b",
    "professional_opinion": r"\bI (?:think|believe|argue)\b",
    "explain_concept": r"\b(?:works by|supports .+ using|means that)\b",
    "practical_solution": r"\b(?:I fixed|the solution was)\b",
    "project_showcase": r"\bI (?:built|launched) (?:a|an|my|our)\b",
    "achievement": r"\bI (?:won|earned|graduated|completed my first)\b",
    "learning_experience": EVENTS["learning"],
    "reflection": EVENTS["reflection"],
    "discuss_challenge": EVENTS["challenge"],
}


def analyze_context(source, sentences):
    emotions, experiences, intents = [], [], []
    quotes = [m.span() for m in QUOTES.finditer(source)]
    for index, sentence in enumerate(sentences):
        for piece in CLAUSE.finditer(sentence.text):
            start = piece.start()
            for divider in [*CONTRAST.finditer(piece.group()), None]:
                stop = piece.start() + divider.start() if divider else piece.end()
                raw = sentence.text[start:stop]
                offset = sentence.start + start + len(raw) - len(raw.lstrip())
                clause = raw.strip()
                if divider:
                    start = piece.start() + divider.end()
                if not clause or HOLD.search(clause) or any(a < offset+len(clause) and offset < b for a,b in quotes):
                    continue

                def fields(label, rule, left=0, right=None):
                    a = offset + left
                    b = offset + (len(clause) if right is None else right)
                    return dict(label=label, rule=rule, sentence_index=index,
                                evidence=Span(start=a, end=b, text=source[a:b]))

                for match in DIRECT.finditer(clause):
                    tense = "past" if (match["verb"] or "").lower() in {"was","felt"} else "present"
                    for word in (match["first"], match["second"]):
                        if word:
                            emotions.append(Emotion(**fields(WORDS[word.lower()], "self_adjective", *match.span()), basis="explicit", tense=tense))
                for pattern, label, rule in [(INFERRED,"excitement","anticipation"),(FRUSTRATING,"frustration","difficulty_description")]:
                    for match in pattern.finditer(clause):
                        emotions.append(Emotion(**fields(label, rule, *match.span()), basis="inferred", tense="unspecified"))
                if re.search(r"\b(?:not|never|\w+n['’]t)\b", clause, re.I):
                    continue
                for label, pattern in EVENTS.items():
                    if re.search(pattern, clause, re.I):
                        experiences.append(Signal(**fields(label, "event."+label)))
                for label, pattern in INTENTS.items():
                    if label == "ask_question" and not sentence.text.endswith("?"):
                        continue
                    if re.search(pattern, clause, re.I) and all(i.label != label for i in intents):
                        intents.append(Signal(**fields(label, "intent."+label)))
    emotions.sort(key=lambda signal: signal.evidence.start)
    return dict(emotions=emotions, intents=intents, experiences=experiences)
