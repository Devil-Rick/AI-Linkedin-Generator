"""Bounded English clause cues, not a parser. Every detail cites unchanged source."""
import re

from backend.schemas.writing_intelligence import Emotion, Signal, Span

WORDS = dict(excited="excitement", curious="curiosity", happy="joy", delighted="joy",
             satisfied="satisfaction", proud="pride", relieved="relief", frustrated="frustration",
             confused="confusion", surprised="surprise", impressed="admiration",
             determined="determination", disappointed="disappointment", grateful="gratitude",
             optimistic="optimism", worried="concern")
SUBJECT = r"(?:I|we|he|she|they|my (?:teammate|colleague|manager)|the team)"
DIRECT = re.compile(
    rf"\b(?P<actor>{SUBJECT})(?P<verb>['’](?:m|re)|\s+(?:(?:never\s+)?(?:am|is|are|was|were|feel|felt)|(?:was|were|is|are)n['’]t))\s+"
    rf"(?P<negative>not\s+)?(?:(?:genuinely|really|initially|very|so)\s+)*"
    rf"(?P<first>{'|'.join(WORDS)})\b(?:\s+and\s+(?P<second>{'|'.join(WORDS)})\b)?", re.I)
INFERRED = re.compile(r"\b(?P<actor>I) couldn['’]t wait to (?:try|build|explore|experiment)\b", re.I)
FRUSTRATING = re.compile(r"\b(?:the frustrating part was|the documentation was frustrating)\b", re.I)
QUOTES = re.compile(r'''"[^"]*(?:"|$)|“[^”]*(?:”|$)|‘[^’]*(?:’|$)|(?<!\w)'[^'\n]*(?:'(?!\w)|$)''')
# Segment independent propositions; retain the actual connector rather than inventing causality.
BOUNDARY = re.compile(r"[,;!?。！？…]|\b(?:but|whereas|although|before|and then|and (?=I\b))\b|(?<=\S)\s+after\b", re.I)
MODAL = re.compile(r"\b(?:might|may|could|would|perhaps|possibly|not sure|uncertain|whether)\b", re.I)
HYPOTHETICAL = re.compile(r"\b(?:if|hypothetically|suppose|pretend)\b", re.I)
REPORTED = re.compile(r"\b(?:said|says|wrote|thought that|expected to)\b", re.I)
TEMPORAL = re.compile(r"\b(?:yesterday|today|now|initially|eventually|finally|still|yet|next week|tomorrow)\b", re.I)
ACTOR = re.compile(rf"\b{SUBJECT}\b", re.I)
NEGATIVE = re.compile(r"\b(?:not|never|no longer|\w+n['’]t)\b", re.I)
EVENTS = {
    "effort": re.compile(r"\b(?:I\s+)?spent\b.+\b(?:debugging|trying|working|learning)\b", re.I),
    "challenge": re.compile(r"\b(?:struggl(?:ed|ing)|debugging .+ issue|frustrating part|was frustrating)\b", re.I),
    "action": re.compile(r"\b(?:I|we|he|she|they)\s+(?:(?:might|may|will|would|could)\s+)?(?:tried|try|built|changed|implemented|configured|fixed|tested|replaced)\b|^\s*(?:tried|built|changed|implemented|configured|tested|replaced)\b", re.I),
    "approach": re.compile(r"\b(?:after|by) (?:implementing|running|using|changing)\b|\bto use the service name\b", re.I),
    "discovery": re.compile(r"\b(?:I (?:finally )?(?:understood|discovered|realized)|it finally (?:clicked|made sense)|turns? out)\b", re.I),
    "learning": re.compile(r"\b(?:I learned|I learnt|I finally understood)\b", re.I),
    "reflection": re.compile(r"\b(?:looking back|in retrospect)\b", re.I),
    "future_intention": re.compile(r"\bI (?:(?:plan|intend) to|(?:might|may|will) try)\b", re.I),
    "reaction": re.compile(r"\b(?:I|we|he|she|they)\s+(?:just\s+)?(?:sat there smiling|smiled|laughed|sighed)\b", re.I),
}
INTENTS = {
    "ask_question": re.compile(r"^\s*(?:how|why|what|when|can|should|does|is)\b", re.I),
    "professional_opinion": re.compile(r"\bI (?:think|believe|argue)\b", re.I),
    "explain_concept": re.compile(r"\b(?:works by|supports\b|means that)\b", re.I),
    "practical_solution": re.compile(r"\b(?:I fixed|the solution was)\b", re.I),
    "project_showcase": re.compile(r"\bI (?:built|launched) (?:a|an|my|our)\b", re.I),
    "achievement": re.compile(r"\bI (?:won|earned|graduated|completed my first)\b", re.I),
    "learning_experience": EVENTS["learning"],
    "reflection": EVENTS["reflection"],
    "discuss_challenge": EVENTS["challenge"],
}
# Predicates, not technology-specific success stories. Negation is scoped to the predicate.
OUTCOME = re.compile(
    r"\b(?P<negative>(?:never|not|no longer|can['’]t|(?:did|does|do|could|has|have|had|was|is)n['’]t)\s+)?"
    r"(?:(?:finally|eventually|still|initially|kept)\s+)*"
    r"(?P<predicate>connect(?:ed|s)?|work(?:ed|s)?|succeed(?:ed|s)?|fail(?:ed|s|ing)?|"
    r"survived|cracked|resolve(?:d)?|figured\s+(?:it|the issue)\s+out|remains?\s+unresolved)\b", re.I)
FAILURE = re.compile(r"^(?:fail|cracked|remain)", re.I)
PERSISTENT = re.compile(r"\b(?:still|never|yet|remains?|kept)\b", re.I)
HISTORICAL = re.compile(r"\b(?:initially|yesterday|previously|last week)\b", re.I)
PRESENT = re.compile(r"\b(?:today|now|still|yet|remains?)\b", re.I)
FUTURE = re.compile(r"\b(?:next week|tomorrow|will|plan to|intend to)\b", re.I)


def clauses(sentence, quotes):
    """Split independent clauses outside quotes without losing quoted objects."""
    cuts = {0, len(sentence.text)}
    connectors = {}
    for match in BOUNDARY.finditer(sentence.text):
        # Punctuation inside quoted speech is handled by its own segment.
        if any(a <= sentence.start + match.start() < b for a, b in quotes):
            continue
        cuts.update(match.span())
        connectors[match.end()] = match
    points = sorted(cuts)
    connector = None
    for left, right in zip(points, points[1:]):
        raw = sentence.text[left:right]
        if left in connectors:
            connector = connectors[left]
        if BOUNDARY.fullmatch(raw) or raw.strip().lower() == "after":
            continue
        text = raw.strip()
        if text:
            offset = sentence.start + left + len(raw) - len(raw.lstrip())
            yield text, offset, connector
            connector = None


def analyze_context(source, sentences):
    emotions, experiences, intents = [], [], []
    quotes = [m.span() for m in QUOTES.finditer(source)]
    for index, sentence in enumerate(sentences):
        # A leading if-clause also qualifies its following consequent in this sentence.
        conditional = bool(re.match(r"\s*(?:if|suppose|hypothetically)\b", sentence.text, re.I))
        for clause, offset, connector in clauses(sentence, quotes):
            quoted = any(a <= offset < b for a, b in quotes)
            certainty = ("reported" if quoted else
                         "hypothetical" if conditional or HYPOTHETICAL.search(clause) else
                         "possible" if MODAL.search(clause) else "asserted")

            def span(left, right):
                return Span(start=offset + left, end=offset + right, text=source[offset + left:offset + right])

            temporal = TEMPORAL.search(clause)
            scope = ("future" if FUTURE.search(clause) else "present" if PRESENT.search(clause)
                     else "past" if HISTORICAL.search(clause) else "unspecified")
            actor = ACTOR.search(clause)

            def fields(label, rule, *, subject=actor, qualified=certainty):
                return dict(label=label, rule=rule, sentence_index=index,
                    evidence=span(0, len(clause)), actor=span(*subject.span()) if subject else None,
                    temporal=span(*temporal.span()) if temporal else None,
                    temporal_scope=scope, certainty=qualified)

            def certainty_for(match):
                if any(a <= offset + match.start() < b for a, b in quotes):
                    return "reported"
                if REPORTED.search(clause[:match.start()]):
                    return "reported"
                return certainty

            for match in DIRECT.finditer(clause):
                # The regex exposes the experiencer; never resolve pronouns by guessing.
                details = fields("", "emotion.adjective", subject=None)
                details["actor"] = span(*match.span("actor"))
                details["certainty"] = "negated" if match["negative"] or NEGATIVE.search(match["verb"]) else certainty_for(match)
                verb = match["verb"].strip().lower()
                tense = "past" if re.search(r"\b(?:was|were|felt)", verb) else "present"
                if scope == "unspecified":
                    details["temporal_scope"] = tense
                target = re.search(r"\b(?:of|about|by|for|that|because)\b.+", clause[match.end():], re.I)
                if target:
                    details["target"] = span(match.end() + target.start(), match.end() + target.end())
                for word in (match["first"], match["second"]):
                    if word:
                        emotions.append(Emotion(**{**details, "label": WORDS[word.lower()]}, basis="explicit", tense=tense))
            for pattern, label, rule in [(INFERRED, "excitement", "anticipation"), (FRUSTRATING, "frustration", "difficulty_description")]:
                match = pattern.search(clause)
                if match:
                    details = fields(label, rule)
                    details["certainty"] = certainty_for(match)
                    # Task wording is not evidence that a particular person felt frustration.
                    if pattern is FRUSTRATING:
                        details["actor"] = None
                    emotions.append(Emotion(**details, basis="inferred", tense="unspecified"))
            for label, pattern in EVENTS.items():
                match = pattern.search(clause)
                if not match:
                    continue
                details = fields(label, "event." + label)
                details["certainty"] = certainty_for(match)
                if NEGATIVE.search(clause[:match.end()]) and label != "future_intention":
                    details["certainty"] = "negated"
                tail = clause[match.end():].strip(" .")
                if tail:
                    left = match.end() + len(clause[match.end():]) - len(clause[match.end():].lstrip())
                    details["target"] = span(left, left + len(tail))
                if connector and experiences:
                    details["related_event"] = len(experiences) - 1
                    details["connector"] = Span(start=sentence.start + connector.start(), end=sentence.start + connector.end(), text=connector.group())
                elif label == "discovery" and experiences and re.match(r"turns? out\b", match.group(), re.I):
                    # An explicit discovery marker links discourse, not an invented cause or fix.
                    details["related_event"] = len(experiences) - 1
                    details["connector"] = span(*match.span())
                experiences.append(Signal(**details))
            for match in OUTCOME.finditer(clause):
                prefix = clause[:match.start()]
                predicate = match["predicate"].lower()
                # Do not turn infinitives, ongoing work or educational definitions into outcomes.
                if re.search(r"\b(?:to|trying to|supports|by)\s*$", prefix, re.I):
                    continue
                if predicate.startswith(("work", "connect")):
                    if re.search(r"\b(?:I|we|he|she|they)\b", prefix, re.I) and not re.search(
                            r"\b(?:it|connection|approach|attempt|one|think|believe)\b", prefix, re.I):
                        continue
                    if re.match(r"\s+(?:by|as|like)\b", clause[match.end():], re.I):
                        continue
                if not (re.search(r"\b(?:it|connection|approach|attempt|problem|issue|one|I|we|they|he|she)\b", prefix, re.I)
                        or re.match(r"\s*(?:(?:finally|eventually|initially|still)\s+)*(?:failed|worked|connected)\b", clause, re.I)):
                    continue
                negative = bool(match["negative"])
                # Negated failure does not prove successful operation.
                failed = bool(FAILURE.match(match["predicate"]))
                if failed and negative:
                    state = "uncertain"
                elif negative or failed:
                    state = "unresolved" if PERSISTENT.search(clause) or PRESENT.search(clause) else "failed"
                else:
                    state = "successful"
                details = fields("outcome", "event.outcome")
                outcome_certainty = certainty_for(match)
                if re.search(r"\b(?:think|believe|seems?|probably)\b", prefix, re.I):
                    outcome_certainty = "possible"
                if outcome_certainty != "asserted" or scope == "future":
                    state = "uncertain"
                if HISTORICAL.search(clause) and state == "unresolved":
                    state = "failed"
                details["outcome_state"] = state
                details["certainty"] = outcome_certainty
                if scope == "unspecified":
                    details["temporal_scope"] = "past" if (re.search(r"(?:ed|survived|cracked)$", match["predicate"], re.I)
                        or re.search(r"\bkept\b", match.group(), re.I)) else "present"
                if connector and experiences:
                    details["related_event"] = len(experiences) - 1
                    details["connector"] = Span(start=sentence.start + connector.start(), end=sentence.start + connector.end(), text=connector.group())
                experiences.append(Signal(**details))
            # Only affirmative, unreported intents may drive a narrative strategy.
            if certainty == "asserted" and not NEGATIVE.search(clause):
                for label, pattern in INTENTS.items():
                    if label == "ask_question" and not sentence.text.endswith("?"):
                        continue
                    match = pattern.search(clause)
                    if match and certainty_for(match) == "asserted" and all(i.label != label for i in intents):
                        intents.append(Signal(**fields(label, "intent." + label)))
    emotions.sort(key=lambda signal: signal.evidence.start)
    return dict(emotions=emotions, intents=intents, experiences=experiences)
