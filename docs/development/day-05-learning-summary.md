# Day 5 Batch 1 — learning summary

This lesson explains implemented corrections only. It does not claim better generated posts. Full reproducible before/after outputs, latency, file inventory and verification commands are in [the implementation record](day-05.md). The complete production code remains the authority; excerpts below are copied from that code.

## 1. From a label to qualified evidence

Previously an event carried a label, clause span, sentence index and rule ID. Emotions added explicit/inferred basis and grammatical tense. “I'm proud of my teammate for completing the project” retained only “I'm proud” as emotional evidence. That lost the target, even though it did not directly create an achievement intent.

Now the existing Signal has optional source-backed actor, target, time and connector spans, certainty, temporal scope, outcome state and a backward event reference. These fields describe what the extractor recognized, not guaranteed understanding. No new duplicate event/emotion schema was added.

```python
    actor: Span | None = None
    target: Span | None = None
    temporal: Span | None = None
    certainty: Literal["asserted", "possible", "hypothetical", "reported", "negated"] = "asserted"
    temporal_scope: Literal["past", "present", "future", "unspecified"] = "unspecified"
    outcome_state: Literal["successful", "failed", "unresolved", "uncertain"] | None = None
    related_event: int | None = Field(default=None, ge=0)
    connector: Span | None = None
```

Line by line:

1. `actor` holds a literal subject span when recognized. In “Spent three hours…” it stays None; omitted “I” is not invented.
2. `target` holds the literal object or emotional prepositional complement. “of my teammate…” survives intact.
3. `temporal` holds an actual cue such as “yesterday,” not a generated date.
4. `certainty` distinguishes asserted wording from possible, hypothetical, reported and negated material. It is a categorical interpretation, not a calibrated probability.
5. `temporal_scope` separates past/present/future/unknown. The existing emotion `tense` separately describes its grammatical verb.
6. `outcome_state` is optional. None means no recognized result classification, not failure.
7. `related_event` points to an earlier item in the experience list. Field validation rejects negative indices; profile validation rejects forward/dangling references.
8. `connector` preserves the actual conjunction or discovery marker. This is inspectable support for a discourse relationship, not evidence of causation.

Before: pride with evidence “I'm proud,” no target field. After: pride, actor `I`, target `of my teammate for completing the project.`, full clause evidence; narrative remains general, not achievement.

Why this approach: extending the existing evidence contract is smaller than separate actor/event graphs. It preserves qualifiers for Batch 2 without sending the whole profile. Limitation: literal “she” remains “she”; the system does not resolve it to a named person.

## 2. Fragments and quoted objects

Previously effort required “I spent.” Entire clauses could be discarded for containing quoted text. Two failures were “Spent three hours debugging FastAPI and Redis” and `I tried the documented "service name"`.

The effort pattern permits an omitted first-person prefix; the discovery pattern recognizes the reusable discourse marker “Turns out.” Existing event families remain small. Clauses split at independent proposition boundaries outside quotation ranges; quoted objects remain inside the surrounding clause.

```python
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
```

Line by line:

1. `cuts` starts with the sentence endpoints, so the algorithm always retains the beginning and end.
2. `connectors` maps a boundary end to its original regex match.
3. The boundary loop visits only the existing sentence text; it does not tokenize the source again.
4. The quotation containment check skips boundaries inside quoted ranges.
5. `cuts.update` records both edges of each remaining separator.
6. `connectors[match.end()]` associates the following proposition with that separator.
7. `sorted(cuts)` establishes source order.
8. `connector = None` starts with no implied relationship.
9. The paired-endpoint loop visits successive source intervals.
10. `raw` is the unchanged sentence substring.
11. A connector becomes pending when an interval begins at its endpoint.
12. Separator-only intervals are skipped; their words are not treated as experiences.
13. `strip()` removes surrounding whitespace from the evidence region, not from the accepted source.
14. Empty intervals are ignored.
15. `offset` adds sentence position, interval position and discarded leading whitespace. Python indexes Unicode code points, so an emoji still has its original position.
16. `yield` provides clause text, absolute offset and the actual pending connector.
17. The connector resets after that proposition, preventing accidental reuse for later unrelated intervals.

Before: no fragment effort/discovery; quoted action omitted. After: effort plus discovery with no outcome; quoted object action retained and the later failure recognized. The discovery marker can refer back to the prior experience, but does not assert a fix.

Why this approach: reuse sentence spans and a bounded clause splitter rather than adding a parser or dozens of technology-specific phrases. Limitation: quotation and clause recognition is intentionally English-oriented and does not resolve every nested structure.

The relevant actual event patterns are:

```python
    "effort": re.compile(r"\b(?:I\s+)?spent\b.+\b(?:debugging|trying|working|learning)\b", re.I),
    "action": re.compile(r"\b(?:I|we|he|she|they)\s+(?:(?:might|may|will|would|could)\s+)?(?:tried|try|built|changed|implemented|configured|fixed|tested|replaced)\b|^\s*(?:tried|built|changed|implemented|configured|tested|replaced)\b", re.I),
    "discovery": re.compile(r"\b(?:I (?:finally )?(?:understood|discovered|realized)|it finally (?:clicked|made sense)|turns? out)\b", re.I),
    "future_intention": re.compile(r"\bI (?:(?:plan|intend) to|(?:might|may|will) try)\b", re.I),
    "reaction": re.compile(r"\b(?:I|we|he|she|they)\s+(?:just\s+)?(?:sat there smiling|smiled|laughed|sighed)\b", re.I),
```

Line by line:

1. Effort makes `I` optional and requires a spending phrase followed by an activity verb. The complete clause retains duration and object; it does not infer an omitted actor.
2. Action accepts recognized pronoun-led verbs, optional modal auxiliaries, or past-tense sentence fragments. Qualification is applied separately, so matching “might try” does not establish a completed action.
3. Discovery retains the earlier first-person/realization frames and adds the discourse marker “turns out.” That marker supports a discovery label, not a successful fix.
4. Future intention retains plan/intend frames and possible future trying. Temporal and certainty fields prevent use as completed experience.
5. Reaction recognizes stated observable reactions such as smiling or sighing. It adds no emotional label or explanation of why the reaction occurred.

These are bounded grammatical/event families. The source text, rather than a generated paraphrase, preserves action details. A larger expression dictionary was rejected because apparent recall from hand-picked phrases would not establish contextual understanding.

## 3. Qualify a match rather than deleting its clause

Previously the presence of “said,” “might” or a quotation caused blanket rejection. This discarded valid neighboring facts. Example: “I tried Redis and said it never connected.” The attempted action precedes the report marker; only the reported result follows it.

```python
            def certainty_for(match):
                if any(a <= offset + match.start() < b for a, b in quotes):
                    return "reported"
                if REPORTED.search(clause[:match.start()]):
                    return "reported"
                return certainty
```

Line by line:

1. The helper takes a match, allowing qualification at the recognized statement rather than at every statement in the clause.
2. It compares the absolute match start with original quotation ranges.
3. A match beginning inside quotation returns `reported`; a quoted “I” is not the source author's verified experience.
4. The report-marker search examines only text before that match.
5. A preceding “said” or equivalent returns `reported`.
6. Otherwise the helper preserves the clause qualification already calculated from hypothetical/modal wording.

Before: the whole example was skipped. After: action asserted; outcome reported and uncertain. Neither the planner nor prompt context treats the reported outcome as the writer's verified completion.

A leading conditional, such as “If I tried Redis, it worked,” conservatively qualifies both propositions within that sentence. “I might try Redis next week” retains a possible future intention, not a completed action.

Why this approach: keep useful evidence while preserving uncertainty, instead of either deleting everything or accepting everything as fact. Limitation: complex reported speech and conditional scope still require abstention; this helper is not a general grammar parser.

## 4. Emotional experiencer, target and temporal progression

Previously direct feelings required an affirmative first-person frame. Third-party feelings were dropped, targets were truncated and optimistic/worried were unrecognized. The new direct pattern retains recognized first- and third-person subjects, negated forms and two additional explicit adjectives. No smile-to-relief inference was added.

```python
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
```

Line by line, following each logical statement:

1. Iterate direct emotion matches in the clause, preserving source order.
2. Create common fields with the full clause as evidence; no default subject is used for the emotion.
3. Store the exact named `actor` match span.
4. Mark explicit negation in the modifier or verb as `negated`; otherwise retain match-specific reported/hypothetical/modal qualification.
5. Normalize the verb for comparison only, leaving evidence unchanged.
6. Classify “was/were/felt” as grammatical past; other supported affirmative forms as present.
7. When no explicit temporal scope exists, use that grammatical tense.
8. Search the text after the adjective for a supported target preposition, retaining its original complement.
9. If a target exists, convert its local offsets to source coordinates.
10. Iterate the first and optional coordinated second adjective.
11. Ignore the absent optional adjective.
12. Add an explicit Emotion with the shared qualifiers and matched label. The label maps wording; it does not establish a new personal achievement.

Before: “I was frustrated yesterday, but today I'm optimistic” produced only frustration. After: frustration/past/yesterday followed by optimism/present/today. “My colleague said she was excited, but I was worried” now records reported excitement with actor `she` and asserted concern with actor `I`.

Why this approach: retain explicit language and literal attribution while leaving implicit emotions to a later model experiment. Limitation: sarcasm and arbitrary actor names remain outside reliable coverage. “I just sat there smiling” is stored as a reaction, with no forced emotion label.

## 5. Negation and outcome state are separate questions

Previously a negation guard skipped event extraction, and the planner recognized unresolved state mainly through “kept failing.” That missed “It never connected,” “The approach didn't work,” and “I haven't figured it out yet.”

The new predicate matcher recognizes completion/failure families and their local negative forms. Infinitives, ordinary personal employment wording and educational “works by” explanations are excluded from outcome interpretation.

```python
                negative = bool(match["negative"])
                # Negated failure does not prove successful operation.
                failed = bool(FAILURE.match(match["predicate"]))
                if failed and negative:
                    state = "uncertain"
                elif negative or failed:
                    state = "unresolved" if PERSISTENT.search(clause) or PRESENT.search(clause) else "failed"
                else:
                    state = "successful"
```

Line by line:

1. `negative` records whether the predicate itself has a matched negative auxiliary/adverb.
2. The failure-family check identifies a lexical failure predicate, independently of negation.
3. If the source negates failure (“It never failed”), do not infer success.
4. Store `uncertain` for that insufficient conclusion.
5. Otherwise a negated completion or an affirmative failure is unsuccessful.
6. Persistent/current cues such as still/never/yet/remains produce `unresolved`; an unsuccessful attempt without those cues is `failed`.
7. An affirmative supported completion produces `successful`.

The following production code qualifies that preliminary state:

```python
                outcome_certainty = certainty_for(match)
                if re.search(r"\b(?:think|believe|seems?|probably)\b", prefix, re.I):
                    outcome_certainty = "possible"
                if outcome_certainty != "asserted" or scope == "future":
                    state = "uncertain"
                if HISTORICAL.search(clause) and state == "unresolved":
                    state = "failed"
                details["outcome_state"] = state
                details["certainty"] = outcome_certainty
```

Line by line:

1. Obtain match-specific certainty.
2. If the prefix presents the result as a belief or estimate, retain `possible` rather than verification.
3. Nonasserted or future results become `uncertain`.
4. An explicit historical cue downgrades a persistent-sounding historical failure from current `unresolved` to `failed`.
5. Store the resulting state and certainty separately.

Before: “It never connected” had no event. After: asserted unresolved outcome. “The approach didn't work” becomes a failed attempt. “It might work” becomes an uncertain result. A missing outcome stays absent; “Turns out localhost was the problem” does not become a success.

Why this approach: separate linguistic negation, factual qualification and outcome state rather than treating negative wording as either irrelevant or always present failure. Limitation: outcome predicates remain a bounded vocabulary, and a failed attempt does not prove that the problem persists today.

## 6. Chronology without replacing the narrative system

Previously the planner searched the last recognized outcome text for “kept failing.” Now it consumes typed states and explicit time/connector information. Existing strategy names and priorities are retained.

```python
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
```

Line by line:

1. Select outcome signals from asserted, nonfuture events.
2. Collect explicitly present outcomes.
3. Start without a selected latest result.
4. Walk current outcomes when available, otherwise the recognized outcomes in mention order.
5. A trailing “after” clause describes the earlier event in “It worked after it failed”; do not replace the selected later result with that historical failure.
6. Otherwise retain the current candidate as latest.
7. An unsuccessful latest result activates the existing unresolved narrative direction.
8. A later uncertain result prevents implying an established successful conclusion.

Before: “The connection failed twice before it finally worked” had no recognized result. After: failed and successful outcomes with the explicit `before` connector; the experience ends with the stated outcome. A later mention of “It failed yesterday” cannot override “It works now.” Conversely “It worked yesterday, but the connection still fails” remains unresolved.

Why this approach: correct the confirmed safety decision without redesigning openings/endings in Batch 1. Limitation: separate issues and complex time embeddings are not resolved into a global event graph. Relationships retain their evidence instead of claiming comprehensive chronology.

## 7. Validate details and separate internal defects from sparse context

Previously source analysis caught every ValueError as ordinary fallback; span checks also raised ValueError. Unexpected bugs and invalid derived evidence were indistinguishable. EvidenceIntegrityError now identifies invalid internal analysis without embedding user content.

```python
            for detail in (signal.actor, signal.target, signal.temporal):
                if detail is not None:
                    if not signal.evidence.start <= detail.start < detail.end <= signal.evidence.end:
                        raise EvidenceIntegrityError("Signal detail outside its evidence")
                    spans.append(detail)
            if signal.connector is not None:
                spans.append(signal.connector)
        for index, signal in enumerate(self.experiences):
            if signal.related_event is not None and not signal.related_event < index:
                raise EvidenceIntegrityError("Invalid preceding event reference")
```

Line by line:

1. Visit the actor, target and temporal spans attached to each signal.
2. Ignore absent details.
3. Require each present detail to lie inside the signal's evidence.
4. Raise a sanitized integrity error on containment failure.
5. Append the detail for the later exact source-substring check.
6. Append a connector span when present; it can precede its clause, so it need not lie inside the signal evidence.
7. Enumerate experience signals so event-reference order can be checked.
8. Reject a reference that does not point to an earlier experience.

The existing final span loop now also rejects negative starts and raises EvidenceIntegrityError when any text differs from its original source slice. Ordinary Pydantic type/field failures remain ValidationError; both represent defects when raised by internal source analysis.

```python
        try:
            profile = analyze_text(source.learning_text)
        except (EvidenceIntegrityError, ValidationError):
            # Invalid internally constructed context is a defect, not sparse input.
            event("nlp_evidence_defect", operation="source_analysis", category="invalid_analysis_evidence")
            profile = None
        except Exception:
            event("nlp_programming_defect", operation="source_analysis", category="unexpected_internal_failure")
            raise
```

Line by line:

1. Analyze only the original validated learning text.
2. Catch typed evidence or internal schema-validation defects.
3. Emit a distinct safe defect event through the existing request-context logger.
4. Set profile to None so the existing source-only prompt path is used.
5. For any other exception, emit a programming-defect category.
6. Re-raise it; the existing HTTP boundary returns a sanitized response with the request ID.

Before: an arbitrary ValueError silently fell back. After: only invalid internal evidence/schema takes this fallback; unexpected defects are observable and propagate. No exception message, source, prompt or credential is added to logs.

Draft diagnostics remain optional and active: typed evidence defects and unexpected defects have separate events, then valid drafts still proceed to the Judge. This deliberate optional recovery is narrower in purpose than treating source-analysis defects as ordinary sparse input.

Why this approach: invalid optional context should not block a safe raw-source generation, but arbitrary programmer errors must not disappear under a broad ValueError catch. Limitation: classifications identify failure boundaries, not the root cause; debugging must use safe reproduction, not raw production text logging.

## 8. Keep newly retained signals from becoming misleading instructions

Retaining third-party/reported/hypothetical information internally is useful, but the old consumer would forward all emotion labels. For Batch 1, only a qualification filter was added; prompt structure and SYSTEM are unchanged.

```python
    def author_emotion(self) -> bool:
        """Only an affirmative, unreported first-person feeling may guide author tone."""
        return (self.certainty == "asserted" and self.actor is not None
                and self.actor.text.casefold() in {"i", "we"})
```

Line by line:

1. `author_emotion()` centralizes author-tone eligibility.
2. Require asserted wording, rather than reported, hypothetical, possible or negated wording.
3. Require an actual actor span whose literal text is I or we.

The planner and prompt selector use this same predicate. Existing actorless inferred task cues may remain optional tone hints, but are not stated personal feelings. Experience labels are forwarded only for asserted, nonfuture events whose outcome is not uncertain. Rich event context, prompt shortening and narrative redesign remain Batch 2.

Before: the old schema could not retain third-party emotions, so there was no eligibility gate. After: internal colleague excitement remains inspectable, while only author concern is eligible for the author emotion prompt cue. The original source remains in every prompt.

Why this approach: a small safety-consumer correction avoids a new attribution regression without beginning the Dynamic Prompt Builder redesign. Limitation: the existing 100-character cue bound and compact context design still need Batch 2 review.

## Remaining boundary

Rules work well for explicit wording, local negation and inspectable source spans. They cannot reliably identify every implicit feeling, sarcastic statement, actor/coreference relationship or causal insight. Adding expressions indefinitely would increase brittle apparent coverage without establishing contextual understanding. Unsupported material stays in the original source; empty/qualified signals preserve uncertainty.

No new package, weights or provider behavior was introduced. To inspect a profile use `analyze_text(source)` in the existing isolated Python environment. Run the benchmark and verification commands from the implementation record; do not call a live writer to inspect evidence.

Three revision questions:

1. Why does a missing actor in “Spent three hours debugging” remain None, while “I'm proud of my teammate” has actor I and a teammate target?
2. Why do “It never connected” and “It never failed” lead to different outcome interpretations?
3. Why is an evidence-integrity defect allowed to use source-only prompting while an arbitrary ValueError is re-raised?

## December 15: Batch 2 learning update

The sections above explain the historical Batch 1 corrections. Approved Batch 2 now transfers qualified evidence clauses into the human prompt and replaces fixed opening/ending categories with optional editorial angles. It preserves the source, all Batch 1 integrity/fallback behavior and the existing provider-neutral writer/Judge architecture. Neutral or unsupported analysis can omit derived context entirely.

Read [Batch 2: actual code and line-by-line explanation](day-05-batch-2-learning.md) together with [complete actual before/after prompts](day-05-batch-2-prompts.md). These cover exact evidence selection, annotation grouping, local reference remapping, attributed/qualified emotions, temporal contrasts, explicit preferences, narrative flexibility and remaining ambiguity. Measurements and all 17 inputs are linked in the implementation record. Source-backed context is improved; superior generated posts have not been demonstrated. Batch 3 remains unstarted.

## December 15: Batch 3 learning update

Batch 2 was approved and Batch 3 is now implemented for review. [The Batch 3 lesson](day-05-batch-3-learning.md) includes actual production code and line-by-line explanations of coordinate candidates, deferred validated construction, request-local normalized-key reuse and removal of discarded automatic diagnostics. [The measured report](day-05-batch-3-report.md) separates warm latency, profiling overhead, allocations, process memory, queueing, cold starts and unchanged output evidence. It also explains why full measurements/validation were retained and additional production NLP threads were rejected. Explicit diagnostic functionality remains available. Batch 4 is unstarted; no writing-quality improvement is claimed.

## Day 5 Batch 4 acquisition checkpoint

Batch 3 approved. Fresh offline checks passed 121 backend tests, seven frontend tests and 51 runtime pins on Python 3.13.18. Existing performance numbers are archived paired measurements. The candidate is SamLowe/roberta-base-go_emotions-onnx at 90ee0c1c4796d370e68968687b8ba51fc11224f4. See day-05-batch-4-manifest.json for repository metadata and day-05-batch-4-resolution.json for all 14 exact additional wheels and hashes. The acquisition whitelist is onnx/model_quantized.onnx, onnx/tokenizer.json, onnx/config.json, onnx/tokenizer_config.json, onnx/special_tokens_map.json and onnx/ort_config_quantized.json. Other repository files in the metadata inventory are excluded. Verify the weight SHA-256, byte sizes and ordinary Git blob IDs before loading local assets. Use an ignored test-results/day05-batch4-assets revision directory mounted read-only. The model card declares MIT. Retain the license and copyright notices for distribution. A 2 CPU, 512 MiB isolated experiment will measure whether the model fits. Published weights occupy 119.6 MiB alone. The proposed 128 MiB incremental RSS budget is tight. Wheel downloads total 49,990,693 bytes. Allow roughly 150–250 MB additional unpacked image space as a planning estimate. Assets are mounted separately. Explicit acquisition approval is pending.

The pinned export config describes dynamic 8-bit integer quantization and 28 RoBERTa emotion labels. Its subword tokenizer supplies model vocabulary IDs. The encoder assigns scores to a sequence. Scores alone cannot establish who experienced a feeling. Graph shape, numerical outputs, memory, latency and professional-writing utility require the approved offline experiment.

Batch 4 acquisition was approved and the isolated experiment completed. Decision D retains deterministic NLP. See [actual results, code walkthrough and resource measurements](day-05-batch-4-report.md). Batch 5 awaits separate approval.

Batch 4 decision D is approved: retain deterministic NLP. On the synthetic evaluation, the classifier recovered two similar smiling cues among seven opportunities, missed five and abstained on all 23 briefs needing no extra cue. Its negation guard missed positive reactions. Loaded RSS rose 179 MiB against a provisional 128 MiB allowance. Generated-writing gains remain unmeasured. Batch 5 prepared 144 frozen writer requests, including a matched NLP ablation and blind worksheet. See [benchmark protocol](batch5/README.md). Batch 6 awaits separate approval.

Batch 6 live pilot completed on gemini-2.5-flash. Eighteen distinct writer attempts yielded sixteen accepted drafts and two HTTP 503 responses. Zero retries or Judge calls. Manual review is pending in docs/development/batch6/blind-review.md. Preserve blinding until preferences are locked. Day 5 closure remains pending.

## Day 5 closeout and reading order

1. Follow a source clause through the evidence checks in the Batch 1 walkthrough above. Attribution and uncertainty travel with the clause.
2. Read the [Batch 2 lesson](day-05-batch-2-learning.md) and [prompt pairs](day-05-batch-2-prompts.md) together to see what the writers receive.
3. Trace the [Batch 3 optimizations](day-05-batch-3-learning.md) against the [parity measurements](day-05-batch-3-report.md). Reusing request-local computations preserved the frozen profiles and prompts.
4. Read the [Batch 4 experiment](day-05-batch-4-report.md) for the operational cost and limited coverage behind the decision to keep deterministic NLP.
5. The live pilot produced 16 accepted Gemini drafts from 18 attempts, with two 503s. Acceptance measures transport and output validity. The pilot provides inconclusive evidence of writing quality. Benchmarking ends here.
