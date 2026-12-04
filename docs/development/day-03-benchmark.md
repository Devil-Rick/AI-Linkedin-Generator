# Day 3 blind writing benchmark — prepared, awaiting live authorization

Use the ten synthetic briefs, expected facts and prohibited additions in [the offline preparation script](../../tests/benchmarks/day03_prepare.py). Each row uses Practical style and Professional peers as audience. The script emits exact messages and has no generation transport.

| Arm | Request | Comparison |
|---|---|---|
| A | Single user message with exact baseline template from 6c9e15c. Omit the empty system message at transport. | Historical generation behavior |
| B | Current system message; JSON contains only requirements and source. | Effect of updated writing instructions and message separation relative to A |
| C | Production primary system/user pair built from the same brief and analyzed once. | Incremental effect of selected context relative to B |

Use a single model, proposed gemini-3.5-flash-lite, across all arms. This compares prompt behavior; it does not reproduce a historical provider snapshot. Record returned model/version, date, temperature (proposed 0.7), identical thinking setting, output cap 4096, identical timeout and no tools, retries, alternatives or judge calls. Stop if version changes mid-block. Interleave the three arms in randomized order per brief to reduce time/order effects. Keep failures in the record. Repeat whole blocks before drawing stronger conclusions. A/C includes both instruction and NLP changes; B/C is the narrower contrast.

**Call authorization:** pilot three briefs (technical learning, neutral explanation, unresolved challenge), nine generation calls. Full dataset once: 30 calls; three independent repeats: 90. Each supplementary judge comparison adds one call per brief per repeat (10 for a full single pass), separately authorized. No calls executed.

Total prompt characters A/B/C = 5,480 / 10,430 / 13,680. Individual ranges 499–602 / 994–1,097 / 1,207–1,557. Enhanced adds 325 characters per brief on average over B. For learning example A/B/C use 602/1097/1557; unresolved uses 544/1039/1430. These are Unicode counts, not provider token measurements. No local equivalent tokenizer was used. Thirty calls allow up to 122,880 output tokens across responses. At [standard text pricing](https://ai.google.dev/gemini-api/docs/pricing) of $0.30/M input and $2.50/M output including thinking, 122,880 billable output tokens would cost about $0.31 plus input. This is a cap-based scenario, not a usage prediction or a total spend guarantee. Record actual usage metadata and recheck pricing/availability before execution.

### Blind worksheet

The operator assigns a random permutation of X/Y/Z to A/B/C independently for each brief and repeat (shuffle three labels using SystemRandom). Store the mapping, model snapshot, exact requests, usage, finish reason, elapsed time and raw responses in an operator-only manifest. Give reviewers only the brief, requested style/audience, expected facts and the three anonymized drafts. Hide diagnostics and mappings until ratings are locked. Use a new mapping each repeat.

| Criterion | Look for | X | Y | Z |
|---|---|---|---|---|
| Source fidelity | Claims match the brief; flag invented outcomes or numbers | | | |
| Specificity | Concrete details survive | | | |
| Emotional authenticity | Expressed feeling and intensity fit, including neutral inputs | | | |
| Flow | Sentences and transitions read naturally | | | |
| Narrative suitability | Structure suits explanation, opinion or experience | | | |
| Audience relevance | Language and detail suit the requested reader | | | |
| Formulaic phrases | Stock language distracts; quote examples and count | | | |
| Repetition | Unhelpful repeated openings or phrases; cite examples | | | |
| Length | Space is proportionate to the material | | | |
| Ending | Closing thought fits the brief | | | |

Rate each 1 (material problem), 2 (usable with edits), or 3 (fits well); mark unknown where necessary. For each score of 1 cite a passage. Record preferred draft or tie, reason, reviewer ID, brief ID and repeat. Unblind only after independent review. Summarize paired B/C and A/C wins, ties, disagreements and concrete omissions/inventions. Attach offline quality observations afterward. Deliver the private manifest, blind sheets and a short comparison report. Small samples cannot establish general superiority.
