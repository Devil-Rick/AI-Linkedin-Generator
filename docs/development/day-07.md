# Day 7: bounded draft refinement

Batch 1 added evidence-backed editorial guidance to the existing writing-quality analyzer. Batch 2 adds a standalone builder in `Backend/services/refinement_prompt.py`. Its inputs are a validated PostRequest, the exact editor text, one of six intentions, and optional source profile, draft report and reviewed snapshot. It returns the existing DraftPrompt type. No route, graph or Studio action invokes it yet.

The original source and editor each appear once as full inputs. Optional profile metadata has a 2,400-character serialization budget. At most three relevant diagnostic references and two schema-bounded Judge comments accompany the edit. These are prompt-size controls. They do not score writing or guarantee factual preservation.

Offline Docker verification exercised all six intentions across three source/editor pairs, checked source and editor preservation, diagnostic intent membership, system objectives and exact-text Judge freshness. The learning summary contains the actual messages. No provider calls, orchestration changes or UI changes were required. Batch 3 awaits review.

## Batch 3: independent refinement workflow

The internal async entry point is `run_refinement(RefinementRequest(...))` in `Backend/workflows/refinement.py`. The caller supplies the original validated brief, edited text, original candidate ID, intention and optional reviewed snapshot. Day 6 assigns draft-a to Gemini and draft-b to Groq. The graph prepares once and can call only that writer. The result holds a separate preview, safe failure category or terminal status. A changed preview can include exact draft-only technology and numeric evidence from the existing analyzer. No routes, generation nodes or review contracts changed.

Focused verification ran `python -m unittest tests.backend.test_day07_refinement` in the Day 6 foundation image with Docker networking disabled. Both methods passed across targeted success, identical output, incomplete completion, timeout, degraded analysis, unexpected defect and invalid intention. Intercepted HTTP requests and client handles supplied attempt, correlation and cleanup evidence. No live writing-quality assessment was performed.

## Batch 4: FastAPI and Studio

POST /refine accepts the originating brief, exact editor string, candidate ID, one intention and optional reviewed snapshot. It returns the candidate ID, terminal status, optional preview and grounding findings. The server owns the writer mapping. Validation failures return a sanitized 422 and retain request correlation.

Studio saves the submitted brief with the comparison and keys the refinement interaction by generation, selected candidate and editor revision. Preview text remains request-local until acceptance. Acceptance invalidates earlier feedback and leaves the original comparison available. Navigation away, reset, editing, candidate selection and a new request invalidate pending work.

Offline verification used the real FastAPI route and LangGraph with intercepted provider HTTP, and production-built Studio in Chromium with synthetic API responses. Three focused backend test methods passed. The browser exercised manually edited input, keyboard selection, preview, accept, discard, stale feedback, unchanged output, failure and late completion after editing in both themes at 1440 x 900 and 390 x 844. Desktop and mobile captures were supplied for visual approval. No live providers or combined browser-to-provider deployment test. Batch 5 awaits approval.

## Batch 5 closure

The production-built Studio ran in Chromium against the real FastAPI app over loopback inside a Docker network namespace with external networking disabled. Synthetic HTTP responses replaced only the provider boundary. The observed sequence was two generation writers, generation Judge, one Groq refinement discarded, one Groq refinement accepted, and one explicitly requested manual Judge review. Four application request IDs covered these operations. The synthetic writer checked the original brief and exact manually edited text. Both candidate texts survived acceptance. Prior feedback became stale. Six focused backend tests also passed, including timeout, invalid completion and resource cleanup. Earlier Batch 4 browser evidence covers late completion after editing. Cancellation ends the client's wait; an in-flight sync writer may still complete.

Cleanup corrected the waiting label and aligned browser preview length validation with the server's 12,000 Unicode-code-point limit. The generation graph and Judge implementation have no Day 7 changes. The lifecycle adds no refinement step to initial generation. Known limitations include heuristic English diagnostics, literal numeric comparisons, optional analysis fallback, and session-local feedback provenance. Functional verification provides no evidence of superior writing quality, authenticity or originality. The Day 5 quality pilot remains inconclusive.

### Proposed change inventory

Stage only the Day 7 hunks in these files. Generated screenshots, temporary verification assets, unrelated frontend edits and earlier milestone artifacts are outside the proposed commit.

```text
backend/main.py
backend/routes/posts.py
backend/schemas/refinement.py
backend/services/writing_quality.py
backend/services/refinement_prompt.py
backend/workflows/refinement.py
frontend/src/App.jsx
frontend/src/components/JudgePanel.jsx
frontend/src/components/RefineDraft.jsx
frontend/src/lib/api.js
frontend/src/styles/editorial.css
tests/backend/test_day07_refine_api.py
tests/backend/test_day07_refinement.py
docs/development/day-07.md
docs/development/day-07-learning-summary.md
docs/ARCHITECTURE.md
docs/DESIGN.md
docs/PostWave_AI_Master_Roadmap.md
README.md
```

Proposed commit: `feat: add source-grounded, user-triggered draft refinement`.

Day 8 remains pending. The master roadmap covers workflow interrupts, local checkpointing, thread IDs, approval/edit/regenerate and resumption with feedback, plus SSE delivery of actual workflow events. Secure persistence is required before beta.
