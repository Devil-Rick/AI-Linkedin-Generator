# Decisions

## Day 4 Batch 2: LangChain writers and native Judge

Route non-schema Gemini and Groq calls through the call-scoped foundation. Keep
schema-bearing Judge calls native and retain comparison workers, NLP, prompts,
diagnostics, ranking and contracts. Require normal completion, exclude reasoning,
reject tools/nontext/inline reasoning and retain _text. Correct pinned Google
text-part newline trimming and retain reported usage; omit Groq service-tier/optional
defaults and reject malformed choices. These subclass hooks need upgrade review.
Log only available numeric counts and safe operation fields. Exclude inherited
invoke callbacks and suppress payload-bearing library logs. After stale mocks
reached providers with invalid synthetic keys, migrate them to HTTP fixtures and
block external test HTTP/DNS/sockets. No dependencies, fallback requests or LCEL added.

## Day 4 Batch 1: unused LangChain foundation

Use core 1.9.0, Google adapter 4.2.0 and Groq adapter 1.2.1; retain every original
runtime pin. The latest examined Google adapter requires a conflicting SDK major
upgrade. Pin all 19 additions; omit the higher-level langchain package and LangGraph.
Keep DraftPrompt and dynamic prompt intelligence unchanged. Copy final strings to
messages without another formatting pass. Two narrow subclasses remove wrapper
temperature defaults. Own and close both sync/async SDK resources in a lazy sync
context; reject event-loop-thread use. Disable automatic cloud tracing explicitly,
including ambient context, and fail closed on obsolete enabled flags. Production
migration and Judge changes require later approvals. See development/day-04.md.

## Day 2 Batch 0: approved Docker prerequisite

- Development runs in two containers, Python 3.13 and Node 24, before UI redesign.
- Preserve canonical requirements and npm manifests. Constrain all 32 existing
  Python package versions; Linux installation and regressions passed unchanged.
- Source bind mounts support Windows editing; a named volume isolates Linux npm
  dependencies. Non-root runtime users own writable runtime locations.
- Run npm ci on every frontend start for simple synchronization. Accept added
  startup time and possible network access; no custom synchronization script.
- Publish only frontend on 127.0.0.1:5173. Preserve API rewrite/native fallback.
- Inject provider settings only into backend. No private env file in either build
  context or runtime mount. Startup without credentials remains supported.
- Keep browser tooling separate. Preserve host dependencies and `.agents`.
- No design skills, MCP changes, UI work, provider calls, commit or push in Batch 0.

Evidence and line explanations: [Docker development](development/day-02-docker.md).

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

## Day 2 Batch 1: shared UI foundation

Use CSS custom properties as the source of design values and expose them through Tailwind 3. Preserve native form controls and React JSX. Reuse Button, Card, Field, EmptyState and Skeleton where the generator needs them. Self-host licensed Geist; no npm package additions. Use static loading skeletons and opacity feedback with reduced-motion support; routing and sidebar motion await Batch 2. See development/day-02.md for references and deliberate skill exceptions.

## Day 2 Batch 2: routing without losing Studio work

Use pinned react-router 7.18.7 with BrowserRouter. Keep the existing generator mounted
and hidden outside /studio, preserving drafts, image URLs and in-flight handling.
Only the collapse preference persists to localStorage. Use native dialog for mobile
and quick navigation, with explicit Tab cycling and focus restoration. No Motion or
component-framework dependency is needed. Replace measured expensive live-workspace
translation with a native snapshot crossfade; unsupported browsers switch directly.

## Day 2 Batch 3: shared session and safe transfer

Lift eight existing Studio values/setters to useStudioSession in AppLayout. Keep
request lifecycle refs and operations in the mounted Studio. Derive Overview activity
from that owner, without localStorage or a synchronized duplicate. Keep the proposed
Overview brief separate until valid, idle and confirmed if existing work differs.
Change only idea; retain draft/images/tone/audience and existing stale-review logic.
Use CSS/native controls rather than new animation or UI dependencies.
