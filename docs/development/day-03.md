# Day 3 — Batch 0 decision record

**Recommendation for approval:** start with an offline English analyzer using Python's standard library and the existing Pydantic runtime. Preserve the experimental spaCy and YAKE extraction interfaces as optional upgrade points. Choose a model only when it measurably improves extraction on PostWave briefs. No application changes in Batch 0.

## Baseline and request trace

The clean Day 2 branch pointed to 6c9e15c0632bde80bd8ea65a458df196c5fa0bbe. The local feature/day-03-writing-intelligence branch starts there.

```text
App.jsx + useStudioSession → lib/api.js → Vite /api rewrite
  → FastAPI /generate-post → PostRequest → ComparisonService.generate
  → PromptService.build_prompt (one string)
  → two ThreadPoolExecutor workers: Gemini SDK | Groq HTTP
  → collect usable candidates in stable specification order
  → ScoreService.review(original source, style, audience, anonymous drafts)
  → validate judge output → compute scores and select → Studio editor
```

PostRequest strips surrounding whitespace, rejects unknown fields and bounds source to 10–5,000 characters. Keep the exact accepted source thereafter. A single generator success remains usable. If judging fails, the first available draft is selected without a recommendation. The score is (2 × grounding + audience fit + hook + readability + actionability) / 6. Grounding breaks score ties, then stable generator order. Manual review takes the separate /review-post path.

## Existing experiment

See [the source walkthrough](day-03-learning-summary.md). Its four outputs are useful starting points. It parses twice, loses entity types and offsets, discards keyword scores and collapses sentiment across the entire brief. Importing it eagerly requires an installed pipeline. No generation caller imports it. PromptService accepts an unused data argument and asks both models for the same opening/insight/question structure. That instruction can force a question even when the source contains a complete observation.

## Dependencies and resource decision

Docker actually runs CPython 3.13.18 on x86_64 Debian Bookworm. Pydantic is present (constraint 2.14.4). The optional requirements list spaCy, YAKE and TextBlob, but the Dockerfile installs only the main requirements with Linux constraints. None of the three, the English spaCy pipeline, torch or transformers was installed in the running backend.

| Option | Evidence and trade-off | Decision |
|---|---|---|
| Standard-library spans, phrase ranking and cue rules | Zero model bytes and no additional runtime package. Bounded passes over at most 5,000 characters. Low expected CPU and memory cost, no measured latency yet. Lower recall for indirect expression. | Default |
| spaCy 3.8.18 + en_core_web_sm | PyPI publishes cp313 manylinux x86_64 wheels suitable for Bookworm. A small English pipeline adds a separate model of roughly tens of MB plus compiled dependencies and per-worker memory. Offers syntax, noun chunks and statistical NER. | Optional single-pass adapter after model/dependency approval |
| YAKE 0.7.3 | Python >=3.10 and a universal wheel. Single-document unsupervised phrase ranking uses position, frequency and local context. Scores rank terms within a document. Transitive costs and upstream GPL license require review before distribution. | Keep experiment, compare against phrase baseline |
| TextBlob polarity | Existing experiment only distinguishes sign. “Frustrated, then relieved” can collapse to one label. | Retire as the production emotion contract |
| Hartmann DistilRoBERTa | Seven English classes including neutral. A single dominant class poorly represents mixed emotions. Roughly 0.3 GB fp32 weights plus inference runtime. Commercial terms need confirmation. | Defer |
| SamLowe RoBERTa GoEmotions | MIT model card, 28 independent outputs including neutral. More expressive, but Reddit language and thresholds need validation on technical briefs. Roughly 0.5 GB fp32 weights plus runtime. | Future comparison |
| TF-IDF / sentence embeddings | IDF needs a representative corpus. Embeddings add model downloads and opaque similarity thresholds. Neither establishes originality. | Defer until authorized comparison material exists |

Model sizes are order-of-magnitude estimates. Resident memory also includes tokenizers, activations and the CPU runtime. Per-segment inference multiplies work. Offline models need an approved build-time download, pinned revision and license. Direct wheel availability does not verify a complete dependency solve. Before approving any optional stack, resolve against the actual constraints in an isolated container, measure image delta, peak RSS and warm/cold CPU latency on short and maximum-size briefs. The recommended path requires no dependency changes.

Sources: [spaCy metadata](https://pypi.org/project/spacy/3.8.18/), [English model](https://spacy.io/models/en), [YAKE metadata](https://pypi.org/project/yake/0.7.3/), [YAKE implementation](https://github.com/INESCTEC/yake), [DistilRoBERTa model card](https://huggingface.co/j-hartmann/emotion-english-distilroberta-base), [GoEmotions model card](https://huggingface.co/SamLowe/roberta-base-go_emotions).

## Proposed profile and algorithms

Example source: “I tried Docker Compose. At first I was frustrated. Then the containers connected.”

| Profile field | Proposed example / derivation |
|---|---|
| version, language scope, status | v1, English rules, complete/partial/unavailable |
| evidence | Raw character offsets [8,22) recover “Docker Compose”. Keep punctuation, case, version numbers, emoji and negation. Case-fold only comparison keys. |
| primary topic, secondary phrases, entities | Rank bounded 1–3 token spans by repeated mention, early occurrence and explicit technical form. Prefer meaningful longer spans over nested duplicates. Supplement with a small tested alias list. Abstain on ambiguous domains or names. |
| experience | First sentence supplies an attempt. Last sentence supplies the observed outcome. Cause and performance gain remain unknown. Store span IDs per role. |
| emotion progression | “frustrated” is explicit. “Then” marks sequence, not relief. Split contrast clauses, check negation, quotation and experiencer before assigning multiple supported labels. Use explicit/inferred/unknown evidence grades rather than fabricated probabilities. |
| intent and preferences | First-person action plus outcome suggests experience-sharing with limited confidence. Explicit purpose, style and audience take precedence. Allow tied alternatives or general intent. |
| linguistic signals | Record sentence lengths, first-person markers, questions and technical density. These describe this input only. Avoid inferring a durable personal voice. |
| narrative options | Use attempt → outcome when both have evidence. An explanation can lead with a concept; an opinion can lead with its stated claim. Sparse input gets a direct factual treatment. Missing details stay empty. |
| constraints | Preserve source terms and quantities. Never invent causation, achievements, feelings or audience outcomes. |

## Integration and release plan

1. **Foundation:** evolve backend/services/nlp_service.py and add backend/schemas/writing_intelligence.py. Produce raw offsets, sentences, ranked phrases and typed entities. Learn segmentation, n-grams and entity matching. Retain the old experimental functionality behind explicit optional initialization.
2. **Emotional/contextual intelligence:** add segment-level cues, experience roles and intent evidence with unknown fallback. Learn negation scope, multiple labels and the difference between a sequence and causation.
3. **Voice and planning:** assemble input-local linguistic measurements and choose admissible narrative plans using evidence and explicit preferences. Learn why a single brief cannot establish Brand DNA.
4. **Prompt integration:** call the analyzer exactly once in comparison_service.py immediately before the current build_prompt call. Supply each worker its own prompt from prompt_service.py. Both receive the same original brief, audience, style and fact constraints. Draft A can open with the attempt and B with the observed outcome when both exist. With sparse evidence, vary structure only. Treat source and extracted strings as untrusted data. Bound profile size, retain original source, and fall back to source-only generation on analysis failure. Log duration, status and counts only. Leave judge payload, scoring and manual-review contract intact.
5. **Candidate diagnostics and Studio:** after generator collection and before review_candidates, compute normalized repeated trigrams, cliché matches with offsets, candidate-to-candidate n-gram overlap and length-aware lexical diversity. Display actionable observations separately from judge scores; short samples may be insufficient. Extend response schemas and frontend validation compatibly. Use existing App.jsx, JudgePanel and shared session for optional writing preferences and explicit confirmation before replacing edited text. Preserve the frozen design.
6. **Baseline and closure:** prepare paired baseline/enhanced briefs across technical, neutral, ambiguous and mixed-emotion examples. Hold model, settings and source constant, counterbalance narrative assignment across providers, blind and randomize human review order. Rate grounding, specificity, emotional fit, flow and audience usefulness; retain disagreement and sample sizes. Establish runtime/failure measurements separately. Real quality comparisons require approval for live calls.

**Roadmap proposal:** Day 4 LangChain; 5 parallel LangGraph; 6 conditional evaluation and recovery; 7 bounded refinement and originality-aware evaluation; 8 human approval and SSE; 9 history; 10 authorized Brand DNA; 11 sample ingestion; 12 retrieval and historical repetition; 13 research; 14 fact-checking/GitHub; 15 planning; 16 human-rated benchmarking. Preserve Days 17–20. Update the master roadmap only after scope approval.

Key risks are overconfident emotion inference, technical-token fragmentation, distracting Studio diagnostics and confounding provider quality with narrative choice. Keep evidence inspectable, allow abstention and measure those failure cases. NLP-derived quality improvement is an open hypothesis.

## Batch 1 implementation

The independently callable backend.services.nlp_service.analyze_text now returns WritingIntelligenceProfile. The original optional experiment is preserved in backend/services/nlp_experiment.py. Only the new service and schema are needed for extraction. Callers can inspect source, tokens, sentences, entities, ranked keywords with all occurrences, optional primary topic, secondary topics and status. TypeError rejects non-text input and ValueError rejects more than 5,000 code points. Empty text returns insufficient_context. Each returned span is checked against the original string during profile construction.

Docker verification: all 47 backend checks (including three new foundation cases) and seven frontend checks passed. The technical example yielded Docker Compose at [0,14), rank 12. The nontechnical pottery example yielded pottery at [9,16), rank 8. No dependencies or model weights were installed. No provider calls were made. Batch 4 retains responsibility for generation integration.

## Batch 2 — standalone contextual analysis

The internal profile adds emotions, intents and experiences. All three default to empty lists. Each signal carries its source evidence, zero-based sentence index and rule ID. Emotion adds basis and grammatical tense. The existing status still describes topic context; callers inspect each list independently. Empty emotion means no supported observation. Empty intent means unknown. If future callers supply an explicit objective, keep it separate and select it ahead of these inferred candidates.

### Observed Docker outputs

| Brief (abbreviated) | Emotion in order | Candidate intent | Experience in order |
|---|---|---|---|
| Genuinely excited about what I learned | explicit excitement | learning experience | learning |
| Frustrated by Docker, relieved when containers connected | explicit frustration, explicit relief | — | outcome |
| Couldn't wait to try the new approach | inferred excitement | — | — |
| FastAPI supports asynchronous endpoints using async def | — | explain concept | — |
| Wasn't excited | — | — | — |
| Teammate was excited | — | — | — |
| Tried Redis, connection kept failing | — | discuss challenge | action, challenge, outcome |
| After implementing concurrent requests, finally understood why | — | learning experience | approach, discovery, learning |
| Docker. | — | — | — |
| I think developers should understand networking | — | professional opinion | — |
| I can't believe this happened | — | — | — |
| Tried pottery, first attempt cracked, second survived | — | discuss challenge | action, challenge, outcome, outcome |

The pottery result illustrates a weak inference: the writer may simply be sharing a first experience. An outcome can be unsuccessful. The Docker mixed-emotion example retains both expressed feelings but misses the underlying networking challenge as a separate event. The rules offer neither emotional intensity nor psychological certainty. Sarcasm, paraphrases and distant attribution remain open limitations. An emotion model might improve implicit-language recall; it would still need evidence alignment, attribution checks and technical-domain evaluation. Keep the current rules as an interpretable baseline and compare on independently annotated briefs before proposing model installation.

Verification inside Docker: 49 backend and 7 frontend checks passed. The same analyzer entry point produced the recorded outputs. No dependencies, public API, provider calls, scoring changes or UI changes were required. Batch 3 awaits approval.

## Batch 3 — current-input measurements and narrative planning

analyze_text builds the existing profile and passes it to narrative_service.enrich_profile. The typed additions are linguistic_features, style_signals and narrative_plan. Each direction carries a strategy, opening, ending, selection rationale and zero-based source sentence references. The plan also records missing context and a policy for using emotional evidence. Batch 2 emotion and event spans remain the authoritative evidence for individual stages. Two small cue additions recognize “completed my first” and “now it works”.

Observed results from the ten approved briefs, in their supplied order:

| Input | Words | Primary | Alternative | Relevant evidence or limitation |
|---|---:|---|---|---|
| Docker frustration then relief | 15 | experience | — | Two explicit feelings and a stated connection outcome; no discovery extracted |
| Concurrent requests finally understood | 12 | learning | technical_insight | A technical discovery supports either emphasis |
| FastAPI async def | 7 | educational_explanation | — | Explain cue and named framework |
| Redis connection kept failing | 9 | unresolved_problem | — | Ends at remaining issue; resolution is missing |
| Developers should understand networking | 11 | opinion | — | First-person position |
| Completed first FastAPI project | 13 | achievement | — | Completion cue, explicit pride |
| Docker. | 1 | general | — | No style signals |
| Pottery attempt cracked, second survived | 16 | experience | — | Two outcomes remain distinct |
| Can't believe this happened | 5 | general | — | No emotion label or style signal |
| finally got redis working lol ... now it works | 12 | experience | — | Stated outcome and informal cue; no numeric effort inferred |

Docker verification: 52 backend and seven frontend checks passed. Includes independent checks of sentence-length dispersion, lexical diversity, empty input, evidence references, multi-intent preference, deterministic selection and emotional guidance. The production path remains unchanged. Batch 4 proposal: call analyze_text once on the validated source before building prompts, apply explicit user preferences ahead of input-style hints, and pass both candidates the same raw source and evidence. When no second direction exists, use the primary for both. No Batch 4 work or quality claim is part of this result.

## Batch 4 — production integration

The validated learning_text now passes through analyze_text once in ComparisonService.generate. Audience and style are separate request preferences. PromptService selects bounded context and prepares both messages before starting either provider. Existing concurrency, timeouts, candidate order, partial recovery, judge fallback and manual review remain in their existing services. The profile stays in request memory. No new response fields or persistence.

The previous fixed target below 100 words, closing question and hashtag suggestion no longer direct generation. Existing request length validation, provider limits of 4,096 output tokens and draft validation of 12,000 characters still apply. There is no request field for a custom word limit or hashtag count. Gemini receives native system_instruction and user contents; Groq receives separate system and user messages. JSON escaping preserves embedded quotes and structured source. Role separation reduces instruction confusion but cannot guarantee model compliance.

Judge compatibility requires a separate decision: its readability rubric still targets below 100 words, and actionability asks for a natural closing question. This may favor drafts conforming to the former defaults. Proposed wording: evaluate readability for natural, concise writing at an appropriate length; evaluate actionability for a useful insight or context-appropriate takeaway. Preserve all weights, anonymization and tie-breaking. Neither change was applied.

Verified in Docker: 54 backend and seven frontend checks passed. Controlled API exercises covered validation before analysis, one analysis per request, delivery of alternate directions, source-only fallback, sparse input and request IDs. Existing integration checks cover concurrent workers, review and provider failures. Duration events record milliseconds for analysis and prompt construction (including selection), in addition to existing provider and judge measurements. One cold short-brief observation was 29.448 ms for analysis; this is not a latency benchmark.

See [actual prompt captures](day-03-prompt-examples.md). “Docker.” and the Professional style are builder-only examples because the current API enforces a ten-character minimum and four enumerated styles. The endpoint sparse check used “Docker........”. No live provider comparison was run.

## Batch 5 — draft diagnostics and Judge alignment

After the executor collects successful drafts and before review_candidates, ComparisonService calls analyze_candidates. The source profile supplies recognized source terms when available. Reports and pair overlap are internal, request-local and discarded after analysis in the generation path. Standalone callers receive the typed results. Manual review uses the revised shared ScoreService prompt. It does not rerun either analyzer. A diagnostic exception records only status and duration and judging continues with the original candidates.

| Judge dimension | Before | Actual new instruction |
|---|---|---|
| readability | natural, concise writing (target below 100 words); | natural writing of contextually appropriate length, respecting any explicit length constraint; |
| actionability | useful insight and a natural closing question. | a useful takeaway or contextually appropriate ending. Do not reward a forced engagement question. |

The remaining dimensions are compatible. The original anonymized payload, weighting (2:1:1:1:1), 1–10 range and tie-breaking remain intact.

| Controlled example | Observed result |
|---|---|
| A. Formulaic post | 18 words, 119 characters, four sentences. Matches: “Excited to share my latest learning journey”, “game-changer”, “The biggest takeaway”, “Never stop learning”. |
| B. Specific connection debugging | 23 words, 140 characters, two sentences, no findings with the draft as comparison brief. |
| C. Redis expiration | 14 words, two sentences. Both Redis mentions allowed; no findings with matching brief. |
| D. Docker/networking/containers | 12 words, three sentences. “I learned” occurs at three sentence openings. |
| E. Deployment-time claim | “80%” is new relative to “I configured FastAPI inside Docker.” Both known terms retained. |
| F. Finally understood Docker networking. | Four words, one sentence, limited sample. |
| G. Redis stores values. / Redis stores keys. | One shared bigram among three distinct bigrams; lexical Jaccard = 1/3. |
| H. I understand the connection now. / How do you check a connection? / Check the service name first. | Respectively 5/6/5 words and 0/1/0 questions. Zero findings for each. The two Judge instructions above were captured from the actual shared review call. No model scores were generated. |

The editor already derived word and character counts. The brief now invites concrete details and optional emotional context. The existing Use this draft action now confirms before replacing text that differs from every original generated candidate. Cancel preserves the edit.

Docker verification: 57 backend checks, seven frontend checks, production build, Chromium Judge/editor checks including cancellation and restoration, and 52 theme/material checks passed. Offline timing averaged 0.172 ms over 100 short reflective/question pairs in this container. This excludes providers and does not estimate maximum-input or production latency. No dependencies or API changes. Batch 6 awaits approval.

## Batch 6 — Day 3 integration review

Batches 0–5 delivered the audit, source spans, contextual signals, linguistic measurements and planning, production prompts, output diagnostics and editor protection. Batch 6 reviewed the cumulative implementation, reconciled obsolete architecture/PRD/roadmap descriptions and prepared the offline benchmark. No live generation or human preference measurement occurred.

    Studio → /api/generate-post → Vite → PostRequest → analyze_text (once)
      → surface/phrases/entities → emotions/intents/events → measurements/plan
      → WritingIntelligenceProfile → PromptService.build_prompts
      → [Gemini primary | Groq alternate or primary] concurrently
      → successful drafts → local quality reports and optional pair overlap
      → anonymized Judge → deterministic selection → validated client response → editor
      → explicit manual review → same Judge, current draft and original brief

The original accepted source stays in PostRequest and profile. Only bounded cues and source enter prompts. A recoverable analysis ValueError falls back to source-only generation; insufficient context is an ordinary outcome. A single surviving candidate is reviewed; zero successes give the existing request error. Diagnostics run once per distinct successful text, only compare two candidates, and their reports are discarded. Failure preserves the drafts. Judge failure returns unranked text. Its five dimensions score 1–10, grounding counts twice, higher grounding breaks a total-score tie, then stable generator order. Both review paths use the corrected readability and ending rules. No raw text or reports are written to operational logs.

### Local timing observations, milliseconds

One initial invocation per case, followed by 20 warm calls, in a single Docker Python process. The first source observation includes lazy imports. Other first observations are first for the case, not fresh processes. Inputs repeat short synthetic technical sentences and are sliced to the stated length. Distinct pair texts differ in the final character. Times exclude provider/network time and include profile construction or complete draft/pair analysis.

| Stage and characters | First | Warm mean | Median | Min | Max |
|---|---:|---:|---:|---:|---:|
| Source 14 |13.46|0.11|0.10|0.09|0.16|
| Source 550 |1.67|1.42|1.23|1.18|3.17|
| Source 3000 |19.14|7.11|7.05|6.17|8.57|
| Source 5000 |11.05|17.62|17.40|10.49|29.67|
| Draft 36 |0.36|0.15|0.15|0.14|0.19|
| Draft 12000 |19.37|17.53|18.12|13.90|20.49|
| Two drafts of 12000 each |38.56|37.71|36.71|29.30|51.17|

Existing Docker suites rerun: 57 backend and seven frontend checks passed; Vite production build passed. Rendered Studio judge/editor workflow passed candidate selection, cancel/accept replacement, stale feedback, manual review, clipboard, partial/unavailable judge, reset race and mobile. All 52 theme/material groups and 45 Honeycomb/shell groups passed; final corrections suite passed Chromium, Firefox and WebKit. These exercise local synthetic responses and simulated viewports. They do not demonstrate better generated prose or physical-device usability.

The [worksheet and experiment controls](day-03-benchmark.md) accompany the offline preparation script. No benchmark switches enter production. Day 4 can wrap one existing DraftPrompt-to-provider boundary as a runnable and compare equivalent outputs/error contracts before changing orchestration. Keep the synchronous NLP callable, typed request/profile/response, independent Judge, timeouts, fallback and React session intact. Day 5 owns graph concurrency. Day 16 owns comprehensive benchmarking.
