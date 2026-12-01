# Decisions

1. **Compare Gemini and Groq.** Each generates one draft using the same source prompt. Provider and model names are visible to the user.
2. **Separate Gemini judge call.** JUDGE_MODEL is configurable independently. The judge sees anonymous candidate IDs and the original brief, scores both drafts and suggests edits without rewriting them.
3. **Validate and rank on the server.** Require exact candidate coverage and bounded scores. Compute weighted totals rather than trusting a model-provided winner. Source fidelity has double weight.
4. **Preserve partial results.** A provider failure does not discard another provider's draft. A judge failure never fabricates scores or a winner. Mark single-draft results as incomplete comparisons.
5. **Manual re-review.** Changes to text or brief invalidate displayed current feedback. Re-review is an explicit paid action; no automatic calls while typing.
6. **Session-only workspace.** Keep drafts, feedback and images in memory. Reset clears them and invalidates pending browser responses.
7. **Local images and manual publishing.** No image analysis, server uploads or LinkedIn posting.
8. **Scoring replaces the old experiment.** The former score service is now an active structured comparison judge. NLP remains outside the critical path.
9. **Bounded cost.** Two concurrent generation calls and one judge call; one call for re-review. No application-level retries.
10. **Editorial judgment only.** Scores and suggested changes are model opinions. Users verify claims. A Gemini judge may favor its own model family despite anonymous labels.

## Day 1, Batch 1: package boundaries

Keep the checkout name and use backend/ (schemas, routes, services) and frontend/. Keep tests at the root under an explicit tests package. Preserve the npm lockfile and installed environments. backend/requirements.txt owns dependency declarations, with a root forwarding file. Resolve .env relative to source, preserving process-variable precedence. No business logic or HTTP contracts change. Frontend scripts bind loopback to satisfy AGENTS.md. Central settings and reliability fixes remain later batches.

## Final Day 1 decisions
Centralized settings, separate output contracts, cross-field response validation and safe request diagnostics are implemented. Small uncached functions preserve environment-mock compatibility. Pure ASGI middleware controls header/context lifetime; ordinary thread pools receive copied contexts explicitly. No future orchestration framework or persistence abstraction was added. See development/day-01.md for final evidence.
