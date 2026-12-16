"""Measurements describe this brief. Guidance is an inference from cited sentences."""
import re
from statistics import mean, pstdev
from unicodedata import normalize

from backend.schemas.writing_intelligence import Direction, LinguisticFeatures, NarrativePlan, Signal

FIRST = frozenset("i me my mine myself we us our ours ourselves".split())
SECOND = frozenset("you your yours yourself yourselves".split())
THIRD = frozenset("he she they him her them his hers their theirs himself herself themselves".split())
CONTRACTION = re.compile(r"(?:n't|'(?:m|re|ve|ll|d)|^(?:it|he|she|that|who|there)'s)$")


def measure(p, *, token_keys=None):
    lengths = [0] * len(p.sentences)
    markers = {}
    vocabulary = set()
    first = second = third = contractions = sentence = 0
    for index, token in enumerate(p.tokens):
        while sentence < len(lengths)-1 and token.start >= p.sentences[sentence].end:
            sentence += 1
        word = token_keys[index] if token_keys is not None else normalize("NFC", token.text).casefold().replace("’", "'")
        if word in {"!", "！", "?", "？"}:
            markers.setdefault("expressive_punctuation", (token, sentence))
        if not any(c.isalnum() for c in word):
            continue
        lengths[sentence] += 1
        vocabulary.add(word)
        stem = word.partition("'")[0]
        first += stem in FIRST
        second += stem in SECOND
        third += stem in THIRD
        contracted = bool(CONTRACTION.search(word))
        contractions += contracted
        if stem in FIRST:
            markers.setdefault("first_person_perspective", (token, sentence))
        if contracted or word in {"lol", "btw"}:
            markers.setdefault("conversational_phrasing", (token, sentence))
    total = sum(lengths)
    technologies = [e for e in p.entities if e.kind == "technology"]
    if technologies:
        evidence = technologies[0].evidence
        index = next(i for i,s in enumerate(p.sentences) if s.start <= evidence.start < s.end)
        markers["technical_vocabulary"] = (evidence, index)
    features = LinguisticFeatures(word_count=total, sentence_count=len(lengths), sentence_lengths=lengths,
        average_sentence_length=mean(lengths) if lengths else None,
        sentence_length_sd=pstdev(lengths) if lengths else None,
        paragraphs=sum(bool(part.strip()) for part in re.split(r"\n(?:[^\S\n]*\n)+", p.source)),
        first_person=first, second_person=second, third_person=third, contractions=contractions,
        questions=sum(p.source.count(c) for c in "?？"), exclamations=sum(p.source.count(c) for c in "!！"),
        technical_mentions=len(technologies), lexical_diversity=len(vocabulary)/total if total else None)
    signals = [Signal(label=name, evidence=span, sentence_index=index, rule="current_input."+name)
               for name,(span,index) in markers.items()] if total >= 6 else []
    return features, signals


def plan(p, features):
    intents = {s.label:s for s in p.intents if s.certainty == "asserted"}
    events = [s for s in p.experiences if s.certainty == "asserted" and s.temporal_scope != "future"]
    explicit = [s for s in p.emotions if s.basis == "explicit" and s.author_emotion()]
    choices = []

    def offer(priority, strategy, opening, ending, reason, evidence):
        if evidence:
            indices = sorted({s.sentence_index for s in evidence})
            choices.append((priority, Direction(strategy=strategy, opening=opening, ending=ending,
                                                rationale=reason, sentence_indices=indices)))

    outcomes = [s for s in events if s.label == "outcome"]
    # An explicitly current result outranks a later mention of historical failure.
    current = [s for s in outcomes if s.temporal_scope == "present"]
    latest = None
    for outcome in current or outcomes:
        # "It worked after it failed" mentions the earlier failure last.
        if latest is None or not (outcome.connector and outcome.connector.text.strip().lower() == "after"):
            latest = outcome
    # Current unresolved wording must survive every later writing decision.
    failing = latest is not None and latest.outcome_state in {"failed", "unresolved"}
    uncertain = any(s.label == "outcome" and s.outcome_state == "uncertain"
                    for s in p.experiences if latest is None or s.evidence.start > latest.evidence.start)
    if failing:
        offer(100, "unresolved_problem", "attempt_or_problem", "remaining_issue",
              "The latest supported outcome is unsuccessful; no later resolution is stated.", [latest])
    for label, priority, strategy, opening, ending in (
        ("achievement",90,"achievement","milestone","concise_close"),
        ("professional_opinion",85,"opinion","stated_position","concise_close"),
        ("project_showcase",80,"project_showcase","project_context","concise_close"),
        ("reflection",78,"reflection","personal_observation","stated_reflection"),
        ("learning_experience",75,"learning","supported_discovery","stated_learning"),
        ("explain_concept",70,"educational_explanation","concept","concise_close"),
        ("practical_solution",70,"practical_solution","stated_solution","practical_insight"),
        ("ask_question",65,"question","stated_question","open_question")):
        if label in intents:
            offer(priority,strategy,opening,ending,"Source cue: "+intents[label].rule,[intents[label]])
    discoveries = [s for s in events if s.label == "discovery"]
    technical = features.technical_mentions or any(re.search(r"\b(?:LLM|async(?:hronous)?)\b", s.evidence.text,re.I) for s in events)
    if technical and discoveries:
        offer(72,"technical_insight","technical_realization","concise_close","Discovery with technical context.",discoveries)
    if len(explicit) >= 2 or (latest and latest.outcome_state == "successful" and not uncertain):
        offer(60,"experience","personal_observation" if explicit or any(s.label=="action" for s in events) else "direct_observation",
              "stated_outcome" if latest and not uncertain else "concise_close","Expressed feelings or a stated outcome.",[*explicit,*outcomes])
    if not choices:
        fallback = Direction(strategy="general",opening="direct_observation",ending="concise_close",
                             rationale="Insufficient evidence for a specialized direction.",
                             sentence_indices=[i for i,s in enumerate(p.sentences) if p.primary_topic and s.start <= p.primary_topic.start < s.end])
        choices.append((0,fallback))
    choices.sort(key=lambda choice:-choice[0])
    missing = []
    if not p.primary_topic:
        missing.append("specific_topic")
    if failing or uncertain:
        missing.append("resolution")
    elif choices[0][1].strategy=="general":
        missing.append("communication_objective")
    guidance = "preserve_explicit_in_order" if explicit else "suggest_tone_only" if any(
        s.certainty == "asserted" and (s.actor is None or s.author_emotion()) for s in p.emotions) else "unspecified"
    return NarrativePlan(primary=choices[0][1], alternative=choices[1][1] if len(choices)>1 and not failing else None,
                         missing_context=missing, emotion_guidance=guidance)


def enrich_profile(profile, *, token_keys=None):
    features, signals = measure(profile, token_keys=token_keys)
    profile.linguistic_features = features
    profile.style_signals = signals
    profile.narrative_plan = plan(profile, features)
    profile.check_evidence()
    return profile
