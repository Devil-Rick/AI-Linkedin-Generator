# Day 5 Batch 3 — remove work without removing intelligence

## The starting point

Batch 1 improved evidence. Batch 2 improved how that evidence reaches a writer. Batch 3 preserves both outputs and changes the cost of producing them. A faster result is useful only if the source spans, selected keywords, qualified emotions, relationships and final prompts remain the same.

The [measurement report](day-05-batch-3-report.md) contains exact before/after numbers, memory, concurrency, cold-start measurements and remaining limitations. The examples and drafts are synthetic. No live model generated posts during this work, and latency says nothing about actual writing quality.

An **allocation** happens when the program creates an object, such as a tuple, string or Pydantic model. Even short-lived objects take time to create and memory until released. Pydantic adds useful field/type validation, but a temporary phrase that will never be selected does not need to become a public validated Keyword object. The selected result still does.

## 1. Move validated phrase construction after selection

Previously, every one-, two- and three-word candidate created a Span with copied source text. Every distinct eligible phrase then created a Keyword model. The algorithm ranked all those models and kept twelve. Varied-term input produced many distinct candidates, so most validated objects were immediately discarded.

The profile confirmed this cost. For the fixed 5,000-character varied-term source, source/prompt profiling recorded 3,891 Pydantic constructions and 4,440 key normalizations. The phrase `flush` function took 10.1125 ms under instrumentation. These instrumented durations identify work; they are not the uninstrumented request latency.

Now each occurrence is a coordinate tuple `(start, end)`. Each ranked record is `(score, first_start, original_text, occurrences)`. Only the selected twelve records become validated Keyword models with validated occurrence spans. The scoring formula and sort order do not change. The optimized source/prompt profile records 585 Pydantic constructions; instrumented `flush` time is 2.8289 ms. Whole-pipeline warm varied-term analysis is 10.636 -> 6.860 ms (-35.5%) for the combined candidate/key changes. These optimizations were not individually ablated, so this percentage is not attributed to either change alone.

Creating fewer models does not mean skipping evidence integrity. Source text slices use original offsets; selected Span/Keyword objects use normal constructors; the full profile still runs initial and enriched integrity checks. No `model_construct` is used.

For T tokens and a maximum phrase width of three, candidate generation stays O(T) occurrences. For K distinct phrases, sorting remains O(K log K). This is primarily a reduction in constants and expensive temporary objects, not a new asymptotic algorithm. Coordinates still take memory; all occurrences and candidate strings are retained until selection finishes. Peak traced varied-term memory falls from 3,516,018 to 2,068,589 bytes, while retained traced bytes increase. The report explains both sides.

## Actual NLP production code

This is the complete current file. The explanation below focuses on changed lines and the integrity-sensitive surrounding logic. Line numbers refer to the Python file.

<!-- nlp_service_START -->

```python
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
    """Keep the existing three-value diagnostic contract."""
    return _surface(source)[:3]


def _surface(source):
    """Extract once; normalized keys live only for the current analysis."""
    def span(start, end):
        return Span(start=start, end=end, text=source[start:end])

    tokens = [span(*match.span()) for match in TOKEN.finditer(source)]
    token_keys = [key(token.text) for token in tokens]
    sentences, entities = [], []


    sentence_start = 0


    i = 0
    while i < len(tokens):
        token = tokens[i]
        term = token_keys[i]
        next_token = tokens[i+1] if i+1 < len(tokens) else None
        if i and "\n" in source[tokens[i-1].end:token.start]:

            if sentence_start < i:
                sentences.append(span(tokens[sentence_start].start, tokens[i-1].end))
            sentence_start = i
        if term in TECH:
            evidence = token
            if next_token and source[token.end:next_token.start].strip(" \t") == "":
                if ((term == "docker" and token_keys[i+1] == "compose") or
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

    return tokens, sentences, entities, token_keys


def analyze_text(source: str) -> WritingIntelligenceProfile:
    if not isinstance(source, str):
        raise TypeError("source must be a string")
    if len(source) > 5000:
        raise ValueError("source exceeds the 5000-character brief limit")

    tokens, sentences, entities, token_keys = _surface(source)
    known = {" ".join(key(e.evidence.text).split()) for e in entities if e.kind == "technology"}
    occurrences = defaultdict(list)
    run = []

    def span(start, end):
        return Span(start=start, end=end, text=source[start:end])

    def flush():
        # Keep adjacent content words as phrases, and the component words as candidates.
        for end in range(1, len(run) + 1):
            for size in range(1, min(3, end) + 1):
                indices = run[end-size:end]
                coordinates = (tokens[indices[0]].start, tokens[indices[-1]].end)
                phrase = " ".join(token_keys[i] for i in indices)
                occurrences[phrase].append(coordinates)
        run.clear()

    for i, token in enumerate(tokens):
        term = token_keys[i]
        if i and "\n" in source[tokens[i-1].end:token.start]:
            flush()
        if token.text[0].isalnum() and term not in STOP and not term.endswith("n't"):
            run.append(i)
        else:
            flush()
    flush()
    ranked = []
    for phrase, evidence in occurrences.items():
        if not any(c.isalpha() for c in phrase) or len(phrase) < 2:
            continue
        score = 4 * len(evidence) + 3 * (phrase in known) + min(2, phrase.count(" "))
        start, end = evidence[0]
        ranked.append((score, start, source[start:end], evidence))
    ranked.sort(key=lambda item: (-item[0], item[1], item[2]))
    # Validate retained public objects, not every temporary phrase candidate.
    keywords = [Keyword(text=text, rank_score=score,
                        occurrences=[span(start, end) for start, end in evidence])
                for score, _, text, evidence in ranked[:12]]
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
    return enrich_profile(profile, token_keys=token_keys)
```

<!-- nlp_service_END -->

| Lines | Explanation |
|---|---|
| 17–18 | Keep the existing NFC/casefold/curly-apostrophe normalization. Normalized lookup strings are separate from source evidence. |
| 21–23 | Preserve the existing `surface(source)` three-value return contract for explicit diagnostics and other consumers. `_surface(source)[:3]` returns tokens, sentences and entities. |
| 26–29 | The private helper retains the same source span constructor. Python indices count code points; no normalization rewrites source coordinates. |
| 31 | Tokenize the unchanged source once into validated spans, as before. |
| 32 | Build one normalized key per source token for this request. This list is not a profile field and is not cached across requests. |
| 33–41 | Keep the existing sentence/entity collections and token cursor. No second tokenizer or sentence splitter is added. |
| 42 | Read the existing token key instead of normalizing that token again. |
| 43–51 | Keep newline boundaries and technology checks unchanged. Existing source offsets determine sentence and entity evidence. |
| 52 | Read the next token's cached key for Docker Compose. |
| 53–64 | Preserve Python version recognition, numeric entities, punctuation boundaries and final sentence handling. |
| 66 | The private helper also returns normalized keys. Only internal source analysis consumes the fourth value. |
| 69–73 | Preserve input type and maximum-length guards. |
| 75 | Receive source tokens, sentences, entities and keys from the same extraction pass. |
| 76 | Preserve normalized technology entity phrases for the ranking bonus. Multi-token entity text is still normalized as a unit; this is not claimed to eliminate every normalization call. |
| 77–78 | Use a local phrase-to-occurrences dictionary and a local run of token indices. No user content enters global storage. |
| 80–81 | Keep the validated source span helper; it is now used for retained phrase occurrences rather than every temporary candidate. |
| 83–86 | Preserve candidate windows of one, two and three tokens, in the same generation order. |
| 87 | Slice the current run's token indices for this window. The width is bounded by three. |
| 88 | Store the first token's start and last token's end as a lightweight tuple. No candidate Span model or candidate source substring is created here. |
| 89 | Join already normalized token strings to obtain exactly the old phrase lookup key. |
| 90 | Append coordinates in encounter order. This preserves occurrence counts and the first-occurrence tie-break. |
| 91 | Clear the local run after its windows have been recorded. |
| 93–94 | Walk original tokens and reuse their normalized keys. |
| 95–96 | Flush at the same newline boundaries as before. |
| 97–100 | Preserve alphanumeric/stop-word/negative-contraction eligibility and boundaries. Store token indices instead of token models in the run. |
| 101 | Flush a final unfinished run. |
| 102–105 | Create ranked records only for the same eligible alphabetic phrases of minimum length. |
| 106 | Preserve the exact score: four times occurrence count, plus three for a known technology phrase, plus up to two for phrase width. |
| 107 | Recover the first occurrence's original coordinate pair. |
| 108 | Store score, first position, original source spelling and coordinates in a tuple. Original spelling is needed for the existing final tie-break; normalized spelling must not replace it. |
| 109 | Sort by descending score, ascending first occurrence and original text. Python's stable sort retains the previous behavior for otherwise equal records. |
| 110–113 | After selecting at most twelve, construct validated Keyword models. The inner comprehension constructs validated Span objects for all retained occurrences; it does not truncate evidence. `_` ignores the already-used sort position. |
| 114–121 | Preserve topic eligibility and non-overlap selection using the same chosen keyword ordering and validated first spans. |
| 122–126 | Preserve contextual extraction and complete validated profile construction, including Batch 1 qualifier fields. |
| 127 | Pass the ephemeral normalized keys to enrichment. The final returned profile has the same fields and values as before. |

## 2. Reuse normalization within one request

Previously, keys were normalized in surface extraction, again in keyword scanning, repeatedly inside phrase windows, and again in linguistic measurements. Tokenization and sentence segmentation were already shared; repeated tokenization was not the problem.

Now the source path computes a token-key list once and passes it through candidate construction and measurement. For the varied-term source, source/prompt cProfile records `key` calls falling from 4,440 to 556. Its instrumented cumulative key cost falls from 3.6405 to 0.3752 ms. Instrumented source `measure` cost falls from 2.2761 to 1.6310 ms, while every measurement value remains unchanged. These are profiler observations, not separately isolated latency gains.

**Request-local reuse** means reusing data while handling this source, then letting it go. A global content cache would add retention, invalidation and privacy questions and is outside scope. The token-key list does not become a new profile field, public API value or persistent personal voice.

The optional keyword-only `token_keys` argument changes an internal function signature, not the profile contract. Without it, explicit diagnostics normalize their own token text exactly as before. No measurement is represented as zero or empty to avoid computing it. `technical_mentions` still influences narrative selection; the other measurements remain inspectable profile/diagnostic values. Keeping those values avoids a larger selective-computation contract change.

## Actual measurement and enrichment production code

The complete narrative file is retained here to show that the planning rules themselves were not rewritten.

<!-- narrative_service_START -->

```python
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
```

<!-- narrative_service_END -->

Changed lines in `narrative_service.py`:

1. Line 14 adds `*, token_keys=None` to `measure`. The `*` requires callers to name this optional argument, reducing accidental positional misuse. The default preserves explicit diagnostic behavior.
2. Line 19 uses `enumerate(p.tokens)` to retain each token's position in the aligned key list. The original token object is still used for evidence and sentence references.
3. Line 22 uses `token_keys[index]` when supplied. Otherwise it executes the same NFC/casefold/apostrophe conversion as before. Both branches feed identical strings into all existing calculations.
4. Lines 121–122 add the same keyword-only argument to `enrich_profile` and forward it to `measure`.
5. Lines 123–125 still assign complete linguistic features, style signals and the unchanged narrative plan.
6. Line 126 still validates enriched evidence; line 127 returns the same profile. The initial profile validator and this final check protect different states, so neither is removed.

## 3. Remove a discarded request-time diagnostic result

Previously, after collecting valid candidates, `ComparisonService.generate` called `analyze_candidates`. It built measurements, findings and similarity reports for the drafts, then discarded the return value. No candidate, Judge input, scoring, ordering, recommendation or response consumed that report. Failure logging made this optional work observable, but did not give it a product effect.

The updated default path proceeds directly from candidate collection/partial recovery to `review_candidates`. The analyzer implementation remains unchanged in `writing_quality.py`; explicit offline diagnostics and future approved evaluation workflows can still call it. No new API, UI or configuration toggle is needed for an unused default step.

The combined implementation reduces measured default local generation from 41.763 to 12.797 ms (-69.4%). This operation uses real orchestration with fixed offline provider results and a fixed review boundary; it includes thread-pool/candidate overhead and excludes live network/Judge latency. Explicit two-max-draft diagnostics remain available and measure 26.985 -> 27.502 ms; they were not claimed to become faster. Their complete report is exactly equal before/after.

Removing unused computation does not remove intelligence communicated to the writers: these diagnostics ran after writing and never fed the prompts. The recommendation still comes from the native Gemini Judge and existing deterministic score calculation.

## Actual comparison production code

<!-- comparison_service_START -->

```python
from contextvars import copy_context
from time import perf_counter
from pydantic import ValidationError
from backend.schemas.writing_intelligence import EvidenceIntegrityError
from backend.services.nlp_service import analyze_text
from concurrent.futures import ThreadPoolExecutor
from backend.schemas.score_response import Candidate, ComparisonResponse
from backend.services.llm_service import ConfigurationError, LLMService
from backend.services.prompt_service import PromptService
from backend.services.score_service import ScoreService

from backend.core.logging import event, operation


def generate_candidate(fn, prompt, model, provider):
    with operation("provider_generation", provider, model):
        return LLMService._text(fn(prompt, model=model))

class GenerationError(RuntimeError):
    pass

def review_candidates(source, candidates, warnings=None) -> ComparisonResponse:
    warnings = list(warnings or [])
    model = LLMService.judge_model()
    recommended = None
    status = "unavailable"
    try:
        with operation("judge_evaluation", "gemini", model):
            judged = ScoreService.review(source, candidates, model=model)
        reviews = {review.candidate_id: review for review in judged.reviews}
        for candidate in candidates:
            candidate.review = reviews[candidate.id]
            candidate.overall_score = candidate.review.scores.overall()
        # Stable candidate order breaks exact ties. Highest grounding wins a score tie.
        selected = max(candidates, key=lambda c: (c.overall_score, c.review.scores.grounding))
        recommended = selected.id
        status = "reviewed"
    except Exception:
        # The operation boundary already recorded the safe failure category.
        selected = candidates[0]
        warnings.append("Judge review is unavailable. This draft is unranked; review it yourself or retry the review.")
    return ComparisonResponse(
        post=selected.post, selected_candidate_id=selected.id,
        recommended_candidate_id=recommended, candidates=candidates,
        judge_status=status, judge_model=model, warnings=warnings,
    )

class ComparisonService:
    @staticmethod
    def generate(source) -> ComparisonResponse:
        event("generation_started", operation="generation")
        started = perf_counter()
        try:
            profile = analyze_text(source.learning_text)
        except (EvidenceIntegrityError, ValidationError):
            # Invalid internally constructed context is a defect, not sparse input.
            event("nlp_evidence_defect", operation="source_analysis", category="invalid_analysis_evidence")
            profile = None
        except Exception:
            event("nlp_programming_defect", operation="source_analysis", category="unexpected_internal_failure")
            raise
        outcome = profile.status if profile is not None else "fallback"
        event("nlp_" + outcome, operation="source_analysis", duration_ms=(perf_counter()-started)*1000)
        started = perf_counter()
        primary, alternative = PromptService.build_prompts(source.learning_text, source.style, source.audience, profile)
        event("prompts_built", operation="prompt_construction", duration_ms=(perf_counter()-started)*1000)
        candidates, warnings, failures = [], [], []
        specs = [
            ("draft-a", "gemini", LLMService.generate_gemini, primary),
            ("draft-b", "groq", LLMService.generate_groq, alternative),
        ]
        # The two generation calls run concurrently, then one judge call compares them.
        with ThreadPoolExecutor(max_workers=2) as pool:
            tasks = []
            for cid, provider, fn, prompt in specs:
                model = LLMService.model_for(provider)
                tasks.append((cid, provider, model, pool.submit(copy_context().run, generate_candidate, fn, prompt, model, provider)))
            for cid, provider, model, future in tasks:
                try:
                    post = LLMService._text(future.result())
                    candidates.append(Candidate(id=cid, provider=provider, model=model, post=post))
                except Exception as exc:
                    failures.append(exc)
                    reason = "is not configured" if isinstance(exc, ConfigurationError) else "could not return a draft"
                    warnings.append(f"{provider.title()} {reason}. Comparison is incomplete.")
                    # Worker diagnostics already recorded this failure.
        if not candidates:
            if all(isinstance(exc, ConfigurationError) for exc in failures):
                raise ConfigurationError("No generators configured")
            raise GenerationError("No drafts available")
        if len(candidates) == 1:
            event("partial_generation_recovered", operation="generation")
            warnings.append("Only one draft is available. Its review does not establish a winner across models.")
        return review_candidates(source, candidates, warnings)
```

<!-- comparison_service_END -->

Read the changed execution boundary:

1. The `writing_quality.analyze_candidates` import is absent. Default comparison no longer needs to import an analyzer that it does not use.
2. Lines 78–86 still consume writer futures in the original specification order, validate text, build candidates and record the same provider failure warnings.
3. Lines 87–90 still raise the same configuration or generation error when no candidate survives.
4. Lines 91–93 still preserve single-provider recovery and its warning.
5. Line 94 calls `review_candidates` immediately. The old timer, automatic analyzer invocation and automatic `draft_analysis_*` events are removed with the work they described.
6. The unchanged review function supplies the same candidates/source to the native Judge, attaches the same reviews, calculates weighted scores and selects the same recommendation. Manual review already enters this review path directly and remains unchanged.

## Read performance results correctly

**Profiling** answers where time/calls occur. Instrumentation changes timing, so the report separates cProfile/line-trace evidence from warm uninstrumented observations.

The **median** is the middle observation; p95 is the sorted observation at the 95th-percentile position. Median describes a typical measured operation, while p95 exposes slower observations. A burst's worker service time includes scheduling and GIL delays; its queue time measures waiting before worker entry. These are not provider network latency or steady-state HTTP timings.

This work is predominantly **CPU-bound**: it spends time in Python phrase construction, rule matching, measurement and object handling. Increasing benchmark threads from one to eight does not improve throughput and can increase service time and memory. Async network concurrency does not make this Python computation cheaper. No production NLP executor or provider-async migration is introduced.

Cold initialization is separate from warm operation. Five fresh-process observations include substantial interpreter, import and filesystem variability. The report retains those regressions/variation and claims no cold-start speedup. Direct process VmRSS/VmHWM is reported separately from traced Python allocations; neither is a complete live-server resource budget.

## Trade-offs, rejected changes and limits

The code still builds candidate strings, coordinate lists, source spans, measurements and rule-based evidence. Repeated text can retain many selected occurrences, so it benefits less than varied-term text. Its measured source-analysis time changes only about one percent, and traced peak memory rises slightly. Smaller temporary model counts do not guarantee every retained-memory metric decreases.

Skipping numeric measurements would break full profile parity and require a deliberate optional/uncomputed contract. Skipping integrity checks would remove safeguards over different validation states. More production NLP threads have no supporting throughput evidence. Extra lazy abstractions, caches, regex rewrites or alternate dataclasses were not introduced without a separate demonstrated benefit.

Contextual understanding is unchanged: the rules still cannot resolve arbitrary actors/coreference, every implicit feeling, sarcasm or multi-issue causality. The original source and all Batch 1 qualifiers remain authoritative. Future model work needs its own cost/quality comparison and model-disabled ablation; Batch 4 has not begun.

## Lifecycle, files and application commands

```mermaid
flowchart TD
    A[Validated source and preferences] --> B[One source token/sentence pass + local keys]
    B --> C[Lightweight phrase coordinates and original ranking]
    C --> D[Validated selected keywords + contextual evidence]
    D --> E[Complete measurements and narrative plan]
    E --> F[Final evidence validation]
    F --> G[Unchanged Batch 2 prompts]
    G --> H[Existing two LCEL writers]
    H --> I[Native Gemini Judge]
    I --> J[Unchanged response]
    K[Explicit offline diagnostic caller] --> L[Preserved Writing Quality Analyzer]
```

`nlp_service.py` owns the lightweight candidates and token-key lifetime. `narrative_service.py` accepts those keys while preserving all measurements/plans. `comparison_service.py` removes the unused automatic diagnostic step. `writing_quality.py`, `prompt_service.py`, the evidence schema, contextual rules, API, providers and frontend are unchanged in this batch. Benchmark/corpus/frozen-output files preserve reproducibility; the implementation record contains the exact inventory and commands.

The application run command remains `docker compose up --build` from the repository root, with UI at `http://localhost:5173`. Live provider use remains a separate authorization boundary. Offline reports and this lesson require no live model. Relevant verification/reproduction commands are in the measurement report rather than this learning walkthrough.

Three revision questions:

1. Why must ranking still use original source spelling for its final tie-break even though normalized keys group phrases?
2. Why can temporary phrase models disappear while both profile-integrity checks remain necessary?
3. Why does removing a 27 ms discarded diagnostic step reduce local request work without demonstrating better generated writing?
