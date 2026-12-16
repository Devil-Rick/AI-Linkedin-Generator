# Batch 4 local emotion experiment

**Decision D. Retain deterministic NLP.** Two near-duplicate smiling cases accounted for all accepted additions. Five of seven opportunities were missed. Across 30 synthetic briefs the hybrid abstained on 28, including all 23 cases labeled as needing no additional author cue. This small, author-labeled corpus cannot establish production precision. The eight development examples selected a shared 0.70 threshold by rewarding recovered cases and penalizing false additions twice. Per-label calibration needs more independent examples.

## Actual observations

| Source | Model-only top label and score | Hybrid added | Additional acceptable cues | Prompt character delta |
|---|---|---|---|---:|
| Spent three hours debugging FastAPI and Redis. Turns out localhost was the problem. | realization 0.486 | Abstained | None | 0 |
| I tried connecting Redis to FastAPI, but it never connected. | disappointment 0.722 | Abstained | None | 0 |
| I was frustrated yesterday, but today I'm optimistic. | optimism 0.772 | Abstained | None | 0 |
| I'm proud of my teammate for completing the project. | pride 0.479 | Abstained | None | 0 |
| I spent hours debugging. When it finally worked, I just sat there smiling. | joy 0.860 | joy | joy, relief | 110 |
| FastAPI supports asynchronous endpoints. | neutral 0.963 | Abstained | None | 0 |
| I think developers rely too much on frameworks before understanding the underlying concepts. | neutral 0.768 | Abstained | None | 0 |
| Docker. | neutral 0.967 | Abstained | None | 0 |
| FastAPI supports asynchronous endpoints. Write a concise technical post without hashtags or a closing question. | neutral 0.956 | Abstained | None | 0 |
| I might experiment with Redis next week. | neutral 0.839 | Abstained | None | 0 |
| My colleague said she was excited, but I was worried. | nervousness 0.541 | Abstained | None | 0 |
| I am not proud of this result. | neutral 0.415 | Abstained | None | 0 |
| It works now, but it failed yesterday. | disappointment 0.716 | Abstained | None | 0 |
| It worked after it failed. | neutral 0.834 | Abstained | None | 0 |
| The connection never failed. | neutral 0.750 | Abstained | None | 0 |
| I might try Redis next week. | neutral 0.621 | Abstained | None | 0 |
| I tried the documented "service name", but the connection still fails. | disappointment 0.728 | Abstained | None | 0 |
| When the connection worked, I just sat there smiling. | joy 0.849 | joy | joy, relief | 110 |
| I finally got it working and couldn't stop smiling. | joy 0.896 | Abstained | joy, relief | 0 |
| I caught myself wondering why the scheduler behaved differently. | surprise 0.816 | Abstained | curiosity | 0 |
| I reread the trace three times and still couldn't make head or tail of it. | neutral 0.636 | Abstained | confusion | 0 |
| Great, another deployment failure. Exactly what I needed. | admiration 0.701 | Abstained | None | 0 |
| I wasn't angry about the delay. | neutral 0.342 | Abstained | None | 0 |
| She said she was relieved after the release. | neutral 0.893 | Abstained | None | 0 |
| I might be excited about this if the prototype actually works. | excitement 0.794 | Abstained | None | 0 |
| I couldn't sit still waiting for the build to finish. | neutral 0.822 | Abstained | excitement, nervousness | 0 |
| I was frustrated. Then the test passed and I grinned. | annoyance 0.373 | Abstained | joy | 0 |
| The quuxbeam transducer accepts a zigzag vector. | neutral 0.970 | Abstained | None | 0 |
| After three hours debugging Docker networking, I finally got the containers talking. | neutral 0.566 | Abstained | None | 0 |
| I was frustrated by Docker networking. After using the service name, I finally understood why the frontend connected. I  | Over length | Abstained | None | 0 |



## Timings and resource use

Two CPUs, 512 MiB hard memory and swap limit, CPU execution provider, sequential graph scheduling. Each process reused one session. Each warm operation and burst used 100 observations. Medium and maximum briefs use the Batch 3 repeated corpus. Maximum whole-brief input exceeds the tokenizer limit and falls back. Only the sentence/group observations classify its bounded segments.



| Threads | Brief chars | Deterministic plus prompt median ms | Hybrid median/p95/max ms |
|---:|---:|---:|---|
| 1 | 14 | 0.25 | 6.94 / 8.43 / 9.41 |
| 1 | 550 | 1.74 | 50.41 / 53.82 / 58.14 |
| 1 | 5000 | 12.32 | 13.42 / 17.45 / 23.05 |



Thread setting 1 initialized the tokenizer in 54.9 ms and session in 674.1 ms. Loaded RSS increased 178.9 MiB. Container initialization peak was 232.4 MiB. Warm RSS was 255.2 MiB.

- 1 concurrent classifier callers: 95.3 briefs/s, service p95 12.5 ms, burst queue p95 985.6 ms, container peak 240.0 MiB.

- 2 concurrent classifier callers: 171.9 briefs/s, service p95 13.1 ms, burst queue p95 539.8 ms, container peak 240.0 MiB.

- 4 concurrent classifier callers: 162.0 briefs/s, service p95 62.6 ms, burst queue p95 538.3 ms, container peak 240.0 MiB.

- 8 concurrent classifier callers: 130.0 briefs/s, service p95 97.6 ms, burst queue p95 742.4 ms, container peak 240.0 MiB.

| 2 | 14 | 0.25 | 4.89 / 5.51 / 6.05 |
| 2 | 550 | 1.76 | 28.99 / 41.05 / 71.94 |
| 2 | 5000 | 12.27 | 13.37 / 18.59 / 26.90 |



Thread setting 2 initialized the tokenizer in 66.5 ms and session in 632.9 ms. Loaded RSS increased 176.8 MiB. Container initialization peak was 224.8 MiB. Warm RSS was 254.0 MiB.

- 1 concurrent classifier callers: 147.4 briefs/s, service p95 8.0 ms, burst queue p95 638.3 ms, container peak 230.4 MiB.

- 2 concurrent classifier callers: 150.4 briefs/s, service p95 42.7 ms, burst queue p95 598.8 ms, container peak 230.4 MiB.

- 4 concurrent classifier callers: 141.0 briefs/s, service p95 80.7 ms, burst queue p95 689.2 ms, container peak 230.4 MiB.

- 8 concurrent classifier callers: 100.1 briefs/s, service p95 101.3 ms, burst queue p95 898.1 ms, container peak 236.3 MiB.



## Reconciliation and limitations

The deterministic profile owns actors, quoted or hypothetical language, outcomes and chronology. The experimental renderer appends a qualified tone cue with a source span only when the conservative author filter accepts it. Existing explicit emotion suppresses additions. The full-brief guard misses the second emotion in a mixed brief and suppresses positive reactions containing negative constructions. The standalone classifier can score disappointment highly for an unresolved connection without evidence of the writer’s feeling. Span offsets identify the classified passage. They provide no token-level explanation.

Whole briefs, individual sentence spans and adjacent groups were classified using batches of up to four. The score files preserve the text offsets and all 28 scores. Isolating a sentence can separate it from an earlier speaker, conditional or negation. Only whole-brief proposals reached the hybrid prompt. A causal comparison of batch sizes and per-label threshold tuning remain unmeasured.



## Learning walkthrough

Load the pinned local tokenizer once with Tokenizer.from_file. Its RoBERTa subword IDs differ from application word spans. encode_batch adds the beginning/end tokens and right-pads shorter rows with ID 1. attention_mask distinguishes actual tokens from padding. Truncation is disabled and inputs over 512 tokens abstain. Convert IDs and masks to two int64 arrays with dimensions batch by sequence. The CPU ONNX session executes the quantized encoder graph and returns one float logits row per sequence. Validate shape and finite values, then apply sigmoid independently to each logit. Labels follow config.json order. Multiple emotions may score highly. These scores have no professional-domain calibration.

Standalone example inside the experiment container:

```python

from tests.benchmarks.day05_emotion import Model

model = Model(1)

scores, timing = model.scores(['When the connection worked, I just sat there smiling.'])

print(scores[0]['joy'])

```

Observed joy score: 0.8495. An encoder classifies the supplied text. The existing generative writers perform the separate writing task.



## Reproduction and inventory

Run python -m tests.benchmarks.day05_emotion 1 and again with 2 in the isolated postwave-day05-experiment image. Mount backend/tests and verified assets read-only, docs/development at /reports, and use the approved network, tracing and CPU/memory limits. Run python -m tests.benchmarks.day05_emotion_fallback for the eleven controlled failure/conflict/saturation cases. A full queue immediately returns the original prompt. Active native inference runs to completion. Expected operational failures use safe categories and programming errors propagate.

Raw outputs and both complete writer prompts: [one thread](day-05-batch-4-1.json), [two threads](day-05-batch-4-2.json), [fallback captures](day-05-batch-4-fallback.json). [Actual inference and evaluation code](../../tests/benchmarks/day05_emotion.py). [Failure evaluation](../../tests/benchmarks/day05_emotion_fallback.py). The six verified model files occupy 127,509,968 bytes. Docker reported image size 73,314,876 to 145,030,854 bytes. The weights are a separate mount. The experimental image passed pip check, all 51 original pins and 121 backend regressions. The checkpoint verified seven frontend contracts. Model acquisition used only approved revision files and wheel hashes. Production activation remains disabled. Batch 5 decision: deterministic configuration is ready as the comparison baseline. Hybrid adoption is declined.