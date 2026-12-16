# User and data flows

## Current Day 5 Batch 3 flow

Validated brief -> one shared source token/sentence pass plus request-local keys ->
coordinate phrase candidates -> unchanged ranking -> validated selected keywords ->
qualified context and complete linguistic/narrative profile -> final evidence check
-> unchanged Batch 2 prompts -> existing two LCEL writers -> native Gemini Judge ->
unchanged response. Discarded draft diagnostics no longer run automatically.
Explicit offline analyze_candidates remains available and unchanged. No new API,
cache, model or NLP executor. Manual review still enters the Judge directly.
Earlier milestone flows below describe their historical execution status.

## Day 4 production writer flow

Validated brief → one-time NLP → existing primary/alternative DraftPrompt → two
existing workers with request context → LangChain writer invoke → complete AIMessage
→ final text only → existing bounds → candidates/diagnostics → native schema-bearing
Gemini Judge → unchanged recommendation and response. Manual review goes directly
to the native Judge and creates no LangChain writer.

Each writer owns sync/async clients through invocation, extraction and validation;
context exit closes both. Failure retains the other writer's result. Tracing is
locally disabled and inherited callbacks excluded. Safe response logs add reported
counts only; missing usage stays absent. One LCEL sequence executes per writer within its owned model context.

## Day 4 Batch 1 offline foundation (historical)

Production request flow remains unchanged. Separately, an offline example creates
message objects → converts existing DraftPrompt without formatting → demonstrates
ChatPromptTemplate → enters configured_model → reads existing settings → constructs
call-scoped SDK clients → inspects configuration → closes async and sync resources.
No model is invoked. local_execution disables automatic cloud tracing throughout,
including template formatting; unsupported enabled legacy flags fail before clients.
There is no connection from production LLMService to this foundation until Batch 2
is approved. See development/day-04.md and day-04-learning-summary.md.

## Docker development flow

Windows editor saves source -> bind mount exposes change -> Vite polling updates
browser or Uvicorn reloads Python. Browser requests localhost:5173/api/* -> Vite
removes /api -> Docker DNS resolves backend -> FastAPI runs the existing flow.
Only backend receives provider configuration. Startup waits for backend health,
then frontend runs npm ci in its named volume and starts Vite. See
[Docker guide](development/day-02-docker.md) for details and verified behavior.

## Generate and compare
Enter source -> choose style/audience -> client validation -> lock inputs -> POST /api/generate-post -> Pydantic validation -> build shared prompt -> Gemini and Groq generate concurrently -> validate drafts -> Gemini judge evaluates anonymous drafts against the original brief -> validate review schema and IDs -> compute weighted scores -> load the highest-scoring draft into the editor.

The UI shows both originals, their model identities, scores and the judge's recommended candidate. Selecting an alternative loads its text and feedback. No content is published.

## Improve and review again
Edit the draft or brief -> current feedback becomes stale -> Review current draft -> POST /api/review-post -> one Gemini judge call -> show refreshed scores, actionable improvements and claims to check. Original generated alternatives remain available. Copy text copies only the edited draft.

## Failures
One generator fails -> keep the other draft with incomplete-comparison warnings.
Both fail -> actionable API error; UI preserves the prior results.
Judge fails or returns invalid JSON/IDs/scores -> keep drafts unranked and show a warning.
Reset while pending -> clear state and abort fetch; ignore late results.

## Images
Select -> validate count/type/size -> local object URLs -> thumbnails and preview.
Remove/reset/unmount -> revoke URLs. No image bytes enter generation or review requests.

## Privacy
Source/brief goes to both providers. Both candidate drafts and source/brief go to Gemini for evaluation. Current text goes to Gemini for manual review. Each generation can use three paid calls; review uses one.

## Batch 1 path update

frontend/src/App.jsx -> frontend/src/lib/api.js -> /api/generate-post -> Vite proxy -> backend/routes/posts.py -> backend/services/comparison_service.py -> Gemini and Groq -> score_service.py -> schemas/score_response.py -> editor and JudgePanel. /review-post uses the current draft and original brief. URLs, prompts, weighted ranking and fallback behavior are unchanged.

## Request diagnostics
HTTP request -> new server UUID/context -> route -> copied context for each writer -> judge and response validation -> X-Request-ID header -> completion log -> context reset. Safe event fields exclude prompts, drafts and exception messages. HTTP URLs and product flow are unchanged.

## Day 2 Batch 1 presentation changes

The existing request lifecycle is unchanged. Blur marks a required field touched; its current value derives the displayed error. Shared controls link labels/errors to native inputs. Loading shows accessible skeletons while preserving any existing draft. Reset clears touched fields as well as existing application state. Keyboard users can skip to the main generator. No new API flow or provider call was introduced.

## Day 2 Batch 2 navigation

URL -> BrowserRouter -> AppLayout -> active header/navigation and route content.
Create post -> /studio without reset. Leaving Studio hides its mounted component;
requests can finish and update its draft, but cannot focus its hidden editor. Returning
shows the current draft/review state. Refresh still clears memory. Mobile links close
the native modal and unlock page scrolling. Quick navigation closes then changes URL.

## Day 2 Batch 3 Overview transfer

Overview keystroke -> local proposed brief -> trim/10..5000 validation -> busy guard
-> existing different work? native confirmation : direct transfer -> shared setIdea
-> /studio. No API request. Cancel preserves both workspaces. Confirm preserves draft,
images, style and audience; existing source-key mismatch makes feedback stale.
Studio request -> same shared values -> derived Overview session activity. Both views
stay mounted; navigation preserves memory, refresh does not. Suggestions change only
local guidance. Planned feature links use their existing routes.

## Day 5 Batch 1 evidence and fallback flow

Validated original source -> existing tokens/sentences -> quote-aware clauses ->
qualified events/emotions -> nested span and event-reference integrity -> existing
narrative strategies -> qualification filter in existing prompts -> unchanged
parallel writers -> retained optional diagnostics -> native Judge -> existing API.

Invalid internally derived evidence/schema -> safe defect event with request ID ->
profile None -> original source-only prompting. Unexpected source-analysis error ->
safe programming-defect event -> re-raise -> existing sanitized HTTP 500 boundary.
Optional diagnostic errors -> distinct evidence/programming defect event -> keep
valid drafts and continue judging. No raw source or exception messages enter events.

## Day 5 Batch 2 context-to-writer flow

Validated original source/style/audience -> one existing analysis and evidence check
-> selected qualified exact clauses -> group shared spans -> map discourse endpoints
to selected clause IDs -> common human JSON (source, requirements, optional context)
-> optional supported editorial angle per candidate -> unchanged DraftPrompt strings
-> exact SystemMessage/HumanMessage LCEL conversion -> existing concurrent writers
-> retained optional diagnostics -> native Judge -> unchanged public response.

Neutral/sparse/missing profile -> source and explicit preferences only. Missing plan
-> no angle. Nondefault certainty, attribution, time and outcome travel with evidence;
no guessed actor, paraphrased fix or implicit emotion. Opening/ending categories stay
internal. All Batch 1 failure classifications/logging remain in ComparisonService.
Historical A/B/C now read frozen exact prompts; Batch 2 captures remain separate.
