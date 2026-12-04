# Day 3 learning notes — Batch 0

The experimental file is backend/services/nlp_service.py. Read it top to bottom:

1. `import spacy`, `from yake import KeywordExtractor` and `from textblob import TextBlob` select three independent tools. None runs in today's generation request.
2. `nlp = spacy.load('en_core_web_sm')` loads trained English components immediately on module import. A missing model prevents even the independent keyword helper from being imported. `KeywordExtractor()` separately constructs YAKE with its defaults.
3. `doc = nlp(text)` tokenizes and annotates the text. In get_entity, `ent.text for ent in doc.ents` keeps surface names. The span also has offsets and a label, but the function throws those away.
4. get_nouns calls the pipeline a second time. `doc.noun_chunks` yields noun phrases from the dependency parse. A phrase can contain several words, for example “the two containers”. It need not identify a named entity or a main topic.
5. `extract_keywords(text)` returns ranked phrase/score pairs. `keywords[:5]` limits the list and `k[0]` keeps only phrase text. YAKE can work with one document. TF-IDF would need a collection to learn which terms distinguish documents.
6. `TextBlob(text).sentiment.polarity` gives a signed polarity. Two comparisons return Positive or Negative; exact zero returns Neutral. A positive number cannot tell us whether the writer expressed pride, curiosity or relief.
7. `analyze_text` calls all four helpers and returns an ordinary dictionary with Entity, Nouns, Keywords and Sentiment. Nothing currently consumes it in ComparisonService. The optional data argument in PromptService is unused.

**Practical example:** in “I was frustrated. Then the containers connected.” the first sentence supplies an explicit emotion and the second supplies an outcome. A writer could lead with either supported fact. Claiming the writer felt proud would add information. The proposed profile preserves the source span for each observation and leaves that emotion absent.

Batch 0 studied the existing code and proposed a pipeline. Later chapters should teach the actual approved implementation as each batch lands.

## Batch 1 — reproduce the extraction

The Batch 0 walkthrough describes the original file, now archived as nlp_experiment.py. Follow analyze_text in nlp_service.py for the current implementation.

1. `TOKEN.finditer(source)` walks the original Unicode string. The regular expression tries known abbreviations first, dotted or hyphenated words next, then one non-whitespace symbol. This keeps Python versions and Node.js together. Spaces live in the source between spans. Emoji sequences can occupy several tokens.
2. `span(*match.span())` passes the inclusive start and exclusive end to a small constructor. It stores `source[start:end]` verbatim. Python counts Unicode code points. JavaScript string indexes count UTF-16 units, so a future browser highlight needs a conversion after emoji.
3. `key(token.text)` creates a comparison string using NFC, case folding and straight apostrophes. The source and displayed evidence always use the original spelling. Negations stay in the token stream and break keyword phrases.
4. The sentence loop closes a sentence at terminal punctuation or a newline. A period inside a version token is never processed as a sentence ending. This is a boundary heuristic: quotes, unfamiliar abbreviations and punctuation without whitespace can produce imperfect splits.
5. The same loop checks a small technology vocabulary. Adjacent Docker and Compose yield one entity; Python plus a numeric version yields a versioned entity. Numeric literals are separately recorded. A mention of Redis in a negative sentence establishes only that Redis was mentioned.
6. `run.append(token)` collects consecutive content tokens. A stop word or punctuation calls flush. For each ending position, flush collects spans of one, two and three tokens. Normalized keys group repeated terms; each occurrence still points to its own original spelling.
7. `score = 4 * len(evidence) + 3 * (phrase in known) + min(2, phrase.count(" "))` gives four points per occurrence, three for a matched technology and up to two for phrase length. Earlier occurrence then spelling breaks ties. The first twelve ranked candidates are retained. Scores express ordering within this brief only.
8. A brief needs two alphabetic-bearing tokens before the service proposes a topic. The top candidate becomes primary; up to two more whose first evidence spans do not overlap become secondary. Otherwise primary is None. This simple threshold can still select an incidental phrase.
9. The Pydantic profile validator iterates over the evidence and checks `self.source[span.start:span.end] == span.text` and valid bounds. The consumer gets both an extracted interpretation and the exact words supporting it. Source evidence cannot verify that a user claim is true.

Actual output excerpts: “Docker Compose! Docker Compose with Python 3.13.” yields Docker Compose (12), Docker (8), Compose (8). “We tried pottery. Pottery did not crack!” yields pottery (8) and crack (4). The standalone keyword crack has lost its negation context; read its original sentence before using it in a prompt.

## Batch 2 — how a feeling differs from a fact about the experience

Read backend/services/context_analysis.py alongside the existing span validator. The earlier polarity experiment could collapse a frustrating start and a relieving finish into one number. The current analyzer can preserve both expressions in order. A separate discovery rule recognizes “it finally made sense” without interpreting that as relief.

1. In analyze_text, analyze_context(source, sentences) receives the original string and Batch 1 sentence spans. For each clause, offset adds the sentence start, clause position and discarded leading whitespace. The original curly apostrophe or emoji still counts toward the original character position.
2. QUOTES.finditer(source) marks quoted ranges before segmentation. HOLD.search(clause) skips scoped conditional, hypothetical or reported language. This can discard a legitimate nearby statement, particularly in complex sentences. The recognizer is designed for English.
3. DIRECT.finditer(clause) matches a first-person affirmative frame such as “I was relieved”. The named verb group identifies grammatical past or present. The adjective lookup maps “relieved” to relief. “I wasn't relieved” and “my teammate was relieved” do not satisfy that frame. Past tense describes the wording and cannot establish whether the feeling continues.
4. INFERRED matches the phrase “I couldn't wait to try”. The output label is excitement and the basis is inferred. This idiom is deliberately checked before the negation guard for events. The evidence remains the actual phrase. For “the documentation was frustrating”, the weaker inferred label describes language about the task.
5. In fields(), a = offset + left and b = offset + right convert a local match to absolute boundaries. Span(start=a, end=b, text=source[a:b]) copies the original evidence. The profile validates the substring and containment within the referenced sentence. Each rule ID names the reasoning step; it is not a probability.
6. EVENTS maps experience roles to anchors such as “I tried” and “kept failing”. Each match appends the whole clause so the object of the attempt or the failed outcome remains readable. Different roles can cite the same clause. Ordered clauses can produce several outcomes.
7. INTENTS uses separate cues. “I think” supports an opinion; technical vocabulary alone cannot establish an intent to teach. The classifier keeps each matching label once, choosing its first evidence. Source clause order comes first; dictionary declaration order breaks ties in a clause. This is a presentation order, not a confidence ranking.
8. Empty lists preserve uncertainty. “I can't believe this happened” could signal joy, disappointment or surprise. This implementation abstains. Conversely, an explicitly worded sarcastic “I am excited” can still match literally. Later analysis should consume the evidence and basis together.

To evaluate a future emotion classifier, replace the emotion-matching portion of analyze_context while retaining the same evidence contract. Compare false attributions and missed indirect expressions before accepting broader coverage.

## Batch 3 — from evidence to a writing direction

In narrative_service.measure, the loop visits the existing token spans. A moving sentence index advances when token.start reaches the previous sentence end. A word is one Batch 1 token containing at least one alphanumeric character, so numbers and Node.js each count as one. Punctuation and emoji alone do not count as words. There is no emoji-frequency feature because the tokenizer does not reliably distinguish grapheme clusters.

- `lengths[sentence] += 1` assigns a word to its sentence. Sentence count includes every existing segment, even a punctuation-only segment. mean(lengths) measures words per sentence; pstdev(lengths) measures their population standard deviation. Empty input gives undefined averages. One sentence gives zero variation.
- `vocabulary.add(word)` records the NFC-normalized, case-folded form with standardized apostrophes. Distinct forms divided by total words gives lexical diversity. A one-word brief can score 1, making it poor evidence about the writer. Empty input returns None.
- Pronoun counts use English word lists and the stem before an apostrophe. Third person covers listed personal pronouns, not every reference to another person. Contractions count recognized suffixes and a few unambiguous pronoun forms. These are counts; divide by word count for per-word rates. The source supplies literal ASCII/fullwidth question and exclamation counts. Nonempty blocks separated by blank lines count as paragraphs. Technology mentions count existing matched technology occurrences.
- For “I'm here!” followed by a blank line and “You and they are here?”, the seven words form sentences of lengths 2 and 5. Their mean is 3.5 and population deviation is 1.5. Six distinct forms give diversity 6/7. The input has one contraction and one listed pronoun of each person.
- `markers.setdefault(...)` retains the first supporting token for an observation. For example, a contraction or “lol” can suggest conversational phrasing. The service emits these current-input signals only from six words onward. This minimum is a conservative product rule, not a learned threshold. Slang and typing errors are not instructions to imitate. User-selected preferences and future authorized Brand DNA belong outside these measurements.

In plan, the intent lookup makes every detected label available regardless of input order. offer collects eligible directions with reasons and sentence references. Continued failure in the last matched outcome takes precedence. Specific milestone and stated-opinion cues outrank a general experience. A supported discovery with technical context can also offer an insight-first treatment. Sorting by descending rule priority and stable declaration order yields reproducible choices. These integers are policy precedence, not likelihoods. Missing resolution prevents offering an alternative success story.

For “After implementing concurrent LLM requests, I finally understood why asynchronous execution matters,” the learning direction opens with the discovery and closes with the stated learning. Its alternative opens with the technical realization. Neither supplies an emotion or a prior struggle. The plan instructs later consumers to preserve explicit emotions in source order, use inferred emotions only as tone hints, or leave tone unspecified. In mixed cases read each emotion's basis separately. The opening and ending values describe approaches, not draft sentences.

Limits: technology matching misses unfamiliar terminology; “kept failing” recognizes only a narrow unresolved pattern. Rules can miss an outcome expressed differently or associate technical terms in one sentence with a discovery elsewhere. Pronouns and punctuation cannot establish personality, authorship or lasting preferences. Future prompt construction must check the cited source rather than treating a suggested strategy as a new fact.

## Batch 4 — follow one generation request

Previously build_prompt interpolated the brief, style and audience into one string. Its optional data argument was unused. Both workers received identical instructions even when the source supported two perspectives.

1. FastAPI validates PostRequest before ComparisonService.generate runs. The line profile = analyze_text(source.learning_text) analyzes the accepted original wording once. Audience and style enter the prompt later so “Founders” cannot accidentally become a claim about the author's experience.
2. A ValueError limited to that analysis call (including Pydantic validation failures) selects the conservative source-only path. Unrelated programming or transport exceptions are outside this recovery boundary. An insufficient-context profile takes the same restrained writing approach, but the event records a distinct status. perf_counter measures elapsed time; event records operation, duration and request ID without recording the exception message or writing.
3. select_context keeps the possible topic and bounded lists of terms, experience roles, inferred intents and input-local style hints. Each emotional cue carries its wording and basis. The original brief supplies full evidence. The model never needs offsets, keyword scores or the full tokenizer output.
4. build_prompts creates one common dictionary with requirements, source and context. render copies that dictionary and adds just strategy, opening and ending. For the concurrent-requests example, the plan selects learning first and technical_insight second. Both receive identical facts. If there is one direction the second worker reuses the identical immutable prompt.
5. DraftPrompt separates trusted system instructions from the JSON user message. The application establishes grounding first. Explicit style overrides conversational input cues. The source overrides a mistaken topic or narrative prediction. For unresolved Redis failures, leave_unstated includes resolution. For an inferred feeling, preserve the original expression without asserting a psychological fact.
6. The existing executor submits each prepared message with its corresponding model and request context. Gemini passes the system string into GenerateContentConfig; Groq builds two chat messages. The shared rules live in PromptService. Neither transport reanalyzes the brief.
7. ScoreService receives the original validated request and anonymized drafts. The judge has its own prompt and schema. It never receives the generation profile. Reviewing an edited draft invokes that review path directly. The request-local profile is discarded when generation returns.

The nine [prompt captures](day-03-prompt-examples.md) show actual user messages, the shared system message and the old discovery prompt. They illustrate construction only. Fixed primary-to-Gemini assignment means any future quality study must counterbalance direction and provider to separate their effects.

## Batch 5 — read a draft as text

Previously the service sent surviving candidates straight to review_candidates. Now analyze_candidates first returns ComparisonDiagnostics with one DraftReport per successful candidate, in input order, and optional bigram_jaccard. The Judge still receives only the source, requirements and anonymized draft texts.

1. surface(draft) reuses the source tokenizer, segmentation and small technology matcher. measure calculates words, sentence lengths, variation and vocabulary diversity from those spans. The draft does not need another emotion analysis or narrative plan.
2. FORMULA.finditer(draft) returns whole phrase matches. add records their inclusive start and exclusive end in the draft. The report groups them by kind and normalized wording. Each finding carries a total count and up to five draft spans. A caller can inspect the original wording before deciding whether it sounds appropriate.
3. A unigram is one token, a bigram two neighboring tokens and a trigram three. The loop walks each sentence once, grouping normalized trigrams and the first two words of each sentence. Duplicate sentences use the whole normalized token tuple. The occurrence lists give both frequency and location. A phrase needs two occurrences, an opening three, and a meaningful non-technology term four. Below nine words these three signals are suppressed. Duplicate sentences and explicit phrase matches can still be returned.
4. Lexical diversity divides distinct normalized words by word count. Repeating a technical name can be necessary; a high ratio in four words says little. The number matcher compares written forms including percentages. Retained, absent and newly mentioned technology names reflect the small matcher. Paraphrases, spelled-out numbers and equivalent formats can disagree with literal matching. These signals invite review and cannot verify claims.
5. pairs.update(zip(keys,keys[1:])) collects distinct within-sentence word pairs. len(a & b)/len(a | b) divides shared pairs by all distinct pairs. “Redis stores values” and “Redis stores keys” share only “Redis stores”. Both sets must contain a pair. Jaccard captures local wording; different words can express identical ideas. No external document collection or historical drafts are consulted.
6. Studio derives counts directly from post. Changing the editor value, selecting a candidate or restoring an original triggers a render with fresh counts. The visible character counter uses JavaScript string length; draft-report character counts use Python code points, which can differ for emoji. Original generated text stays on each candidate, so replacement confirmation can preserve manual edits without another draft store.

A diagnostic match can describe good writing: a repeated opening may be deliberate parallelism. That is why the report stays independent of the Judge formula and why none of these measurements estimates human authorship.

## Day 3 quick revision

1. Preserve source first. A span uses Python code points and an exclusive end. Normalize a separate key to group repeated terms; slicing the original recovers what the writer actually said.
2. A rule gives an interpretation and its evidence. “I was confused” supports explicit confusion. “It finally made sense” supports discovery. A discovery alone cannot supply a feeling.
3. Count features on existing tokens. Distinct-word ratio is sensitive to length. A single word gives 1.0 and provides little basis for judging style.
4. Choose only directions with cited evidence. Two directions share one factual brief. An unresolved outcome constrains both.
5. Build native system and user messages. Style and audience are preferences; the original source controls claims. The provider transports carry the prompt, while the service constructs it.
6. Analyze outputs after generation. “Redis stores keys” and “Redis stores values” have bigram Jaccard 1/3. Overlap describes wording. Read both drafts to judge meaning.
7. Keep contracts distinct. PostRequest carries validated input, WritingIntelligenceProfile carries internal analysis, DraftPrompt carries provider instructions, ComparisonResponse carries user-visible results. Local quality reports have no vote in ranking.

spaCy and its English model would add a trained runtime and model lifecycle; YAKE overlaps the bounded phrase ranker; TextBlob polarity loses mixed feelings. Transformers add inference and calibration costs. The active path uses Python and existing Pydantic. The experiment remains available for later comparative research.
