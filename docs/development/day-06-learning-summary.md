# Day 6 learning summary

## Batch 0 walkthrough

Read backend/services/comparison_service.py from ComparisonService.generate to review_candidates. The first call turns the source into a profile. The next produces two provider-specific prompts. The submit loop starts both writers before the result loop waits. Each result stays paired with its assigned ID. The failure count determines whether review can run. Finally, review_candidates maps anonymous Judge feedback back by ID and computes the recommendation locally.

A graph node will express one step by returning the fields it produced. An edge specifies which step can start next. Both writers can read the same prepared state. The join must wait for both outcomes, since a slow success changes what the Judge should see. A reducer combines their independent ID-keyed updates. Conditional routing then chooses review or failure. The example in Batch 1 will make each step runnable before production integration.

The current executor is a viable baseline. Its costs include a pool per generation and synchronous workers waiting on network I/O. Native async could release those workers during I/O, but asynchronous response parsing, cancellation and client cleanup must preserve the same behavior. NLP remains synchronous and should run once.

### Check your understanding

1. If Groq finishes first and both drafts tie, why should draft-a still be selected?
2. Why is an NLP profile useful during preparation but unnecessary in the final state?
3. If Gemini returns a valid draft and the Judge rejects its response, what should the editor display and which recommendation field should be empty?

## Batch 1 walkthrough

Open [the executable example](../../backend/examples/day06_graph_foundation.py). Follow a request where only Groq returns a draft.

1. **State.** In `State`, source and available describe the fixture input. `TypedDict` describes dictionary keys for type checkers. `NotRequired` lets the result fields appear only after their producing node runs. Production input validation still belongs to Pydantic.
2. **Nodes.** `fixture_writer("draft-b", ...)` creates a function that remembers its ID and opening. Inside `write`, the membership check selects the synthetic outcome. The return dictionary updates only drafts. The Gemini fixture returns an empty mapping for this request.
3. **Reducer.** `Annotated[..., merge_drafts]` tells LangGraph how two writes to drafts combine. The intersection check detects conflicting ownership. The dictionary union returns a fresh mapping containing Groq's text. A plain overwrite could lose a sibling result.
4. **Edges and the barrier.** In `build_graph`, each START edge makes a writer eligible in the first step. The list in `add_edge(["gemini", "groq"], "collect")` requires both branches to finish. In `collect`, iterating DRAFT_IDS gives deterministic display order even when workers finish in a different order.
5. **Conditional edges.** After collect, `route` reads the available review IDs. Returning the name review schedules that node. For this fixture, review sets single draft ready. An empty result schedules unavailable. Each terminal edge reaches END, which completes this invocation.
6. **Compilation and execution.** `compile()` builds the runnable once. Each invocation starts from the supplied input. In main, `invoke` returns the final state synchronously and `await ainvoke` yields the result through the async interface. The worker around invoke keeps the demonstration event loop free. These small synchronous fixture nodes illustrate scheduling; they establish no production async performance result.

A plain Python function would be shorter for this example. The graph makes the two-writer barrier and routing decision explicit. Production design will also need sanitized failure categories and strict response acceptance. Those belong to later batches.

### Batch 1 questions

1. Which line lets both writers update drafts in the same step, and what happens if they claim the same ID?
2. For a Groq-only result, what does collect return and which node runs next?
3. Why does a successful ainvoke of these fixtures leave native async Gemini response handling unverified?

## Batch 2 walkthrough

Start with [the node](../../backend/workflows/generation/nodes.py):

```python
def prepare(state: GenerationState) -> PreparedPrompts:
    primary, alternative = prepare_prompts(state["request"])
    return {"gemini_prompt": primary, "groq_prompt": alternative}
```

1. The signature declares the state this node reads and the two fields it promises to produce. In [state.py](../../backend/workflows/generation/state.py), TypedDict describes ordinary Python dictionaries for tooling and LangGraph channel discovery. Pydantic validates the source, preferences and response structures at application boundaries. A caller constructing graph input directly must supply a validated PostRequest.
2. The lookup retrieves that same request object. The [shared preparation function](../../backend/services/comparison_service.py) analyzes learning_text once and passes the resulting profile, style, audience and source into one build_prompts call. The builder owns evidence selection and narrative guidance. Known evidence or schema defects pass None into the builder; an unexpected error records the sanitized event and propagates.
3. The return statement hands LangGraph a partial update. Only request is required at entry. NotRequired marks channels that callers may omit; it does not make None a valid prompt or response. Both prompts are required in the node's narrower return type. Response belongs to a future finishing node.
4. Each invocation owns its channel values. The profile is a local variable and can be released after building prompts. Immutable DraftPrompt values can be shared when the builder supplies identical directions. Request correlation travels through the existing ContextVar. The example compiles once, then supplies a fresh request for each brief.
5. In state.py, Annotated attaches merge_outcomes to the outcomes channel. A future Gemini branch could supply a Candidate under draft-a, while Groq supplies the literal configuration under draft-b. The intersection check rejects a second claim on either ID. The union creates a fresh mapping. Validation rejects unexpected categories and mismatched candidate IDs. The final comprehension follows CANDIDATE_IDS, so merging the two independent updates in either order yields the same ordered result. The mapping copies references to candidate objects; later code that mutates a Candidate must account for shared references.

The [offline demo](../../backend/examples/day06_preparation.py) connects START to prepare and prepare to END. Look at the two source briefs side by side. The rollback produces attributed evidence. The checklist produces just source and requirements. Adding inferred detail to make the latter look richer would change the product's writing rules. Sharing the preparation function keeps both execution paths aligned while allowing graph scheduling to evolve separately.

### Batch 2 questions

1. Why can the caller omit gemini_prompt at graph entry while prepare must return it?
2. If the Groq branch reports configuration first and Gemini succeeds later, what determines the iteration order of outcomes?
3. Where does an evidence-validation failure become a conservative prompt, and what would happen to an unexpected RuntimeError at the same point?

## Batch 3 walkthrough

Read [graph.py](../../backend/workflows/generation/graph.py) alongside [nodes.py](../../backend/workflows/generation/nodes.py). Calling run_writers(request) creates a coroutine. Awaiting it lets the event loop advance the coroutine until it must wait, then schedule other ready work. The async entry point compiles no per-request resources. It enters local_execution, awaits the shared graph with fresh state, and returns just the outcomes mapping.

The compiled graph uses these edges:

```python
graph.add_edge("prepare", "gemini")
graph.add_edge("prepare", "groq")
graph.add_edge(["gemini", "groq"], "joined")
```

The first two lines schedule independent readers of the same prepared state in one superstep. Each writer sees the prompts produced in the preceding step. The third line is an explicit barrier. LangGraph applies their partial updates through merge_outcomes before joined can run. That node returns an empty update because the reducer has already placed both outcomes in canonical ID order.

Follow one writer from its node into the service:

```python
return _write("groq", "draft-b", state["groq_prompt"])
```

1. The node chooses the alternative prompt and binds the fixed provider and candidate ID. _write resolves the configured model and picks the existing writer.
2. generate_candidate enters the request-correlated operation scope. The LCEL sequence converts the prompt to messages, invokes the configured model, then validates the answer. Its chain.invoke blocks the current worker during provider I/O. The outer graph.ainvoke schedules synchronous nodes off the event loop. A long wait on a socket is I/O-bound. Source analysis spends time executing CPU instructions and runs once before fan-out.
3. On success _write constructs a Candidate and returns a one-key outcomes update. A classified provider exception becomes a sanitized configuration or generation value. An unclassified exception propagates out of the node and fails the invocation. Candidate construction sits outside the catch so local schema defects are visible.
4. A sibling's successful update survives a handled provider failure. Duplicate candidate IDs fail in the reducer. Canonical IDs preserve display order even if Groq finishes first.
5. Cancelling an awaiting coroutine interrupts its wait. Python cannot interrupt an already-running synchronous SDK call in another thread. Each call's configured_model context owns cleanup until that worker exits. The cancellation fixture holds both workers at HTTP, cancels the awaiter, releases both transports and observes the SDK clients close.

Both provider adapters do implement native async HTTP. Simply replacing the inner invoke with ainvoke would require an async owning context and equivalent Google response handling. The detailed audit and offline observations are in the [implementation record](day-06.md#batch-3-parallel-writers-december-17).

### Batch 3 questions

1. If Groq times out while Gemini returns a valid draft, what two values does joined see under draft-a and draft-b?
2. Why can the event loop serve another request while the synchronous writer is waiting on HTTP?
3. If an awaiting request is cancelled after both writers start, which code owns each client's eventual cleanup?

## Batch 4 walkthrough

Read [the graph](../../backend/workflows/generation/graph.py) and [the routing and final response functions](../../backend/workflows/generation/nodes.py) together.

```python
graph.add_conditional_edges("joined", route_after_writers)
```

Once both writers finish, this edge asks route_after_writers for the next node. The function reads the reducer's completed mapping:

```python
count = sum(isinstance(result, Candidate) for result in state["outcomes"].values())
if count == 2:
    return "compare"
return "single" if count else "failed"
```

1. Each validated Candidate contributes one. A sanitized failure contributes zero.
2. Two successes select anonymous comparison. One selects review of the surviving draft. The count fully determines the route and requires no model call.
3. The failed path calls raise_no_drafts. Checking every outcome distinguishes missing configuration from generation failure. Raising the domain error terminates the invocation before any Judge call.
4. Both successful routes run final_response. Its loop copies each Candidate because review_candidates attaches scores and review fields. For each failure the loop adds a sanitized warning. The return statement writes only response into state.
5. finish_generation adds the existing single-draft warning when appropriate and calls review_candidates. The native Judge supplies editorial assessments. Python validates their IDs, calculates weighted scores and selects the winner. If the Judge is unavailable, the user can still edit the selected draft. The response schema checks that every unranked draft has empty score and review fields.
6. The terminal edge reaches END. run_generation returns the validated response. Nothing schedules another writer. The independent manual review endpoint can still call review_candidates with an edited draft.

For example, if Gemini times out and Groq succeeds, the graph reviews draft-b once. If that review also times out, draft-b remains selected with its original text. Its recommendation and score are absent. This outcome is covered by the shared recovery contract; the parity suite exercises both partial generation and failed review.

### Batch 4 questions

1. Why must route_after_writers run after the join even when one valid draft is already available?
2. Which component chooses the winner if the Judge returns equal scores in reverse ID order?
3. How do both writers timing out and only the Judge timing out differ for the editor?

## Day 6 consolidated request lifecycle

1. In frontend/src/App.jsx, Studio validates the brief and passes an AbortSignal to generatePost in frontend/src/lib/api.js. Vite proxies /api/generate-post to /generate-post. The middleware assigns a request ID, and FastAPI validates the PostRequest.
2. In [posts.py](../../backend/routes/posts.py), the route uses the following production call. Await lets the server event loop handle other work while graph steps run.

   ```python
   return await run_generation(data)
   ```

3. In [graph.py](../../backend/workflows/generation/graph.py), module import executes `generation_graph = _build_graph()` once per process. StateGraph declares the channels, nodes and edges. Compilation produces the shared runnable. Every request supplies a new input dictionary. local_execution scopes tracing and the request ContextVar propagates into scheduled workers.

   ```python
   result = await generation_graph.ainvoke({"request": request}, config={"callbacks": []})
   return result["response"]
   ```

4. prepare reads the validated request and returns two DraftPrompt fields. A node returns a partial dictionary. Existing fields stay available to the next step. TypedDict describes the in-memory state, while Pydantic validates external input and model output. The profile stays local to preparation.
5. Two outgoing edges make both writers eligible in the same superstep. Each synchronous node calls its existing LCEL sequence with invoke. Both SDKs can wait for I/O concurrently on workers. The outer ainvoke is asynchronous graph orchestration. Native async provider execution would require the inner SDK calls to await their async clients and preserve the same parsing and cleanup behavior.
6. Each writer returns one outcome under its fixed ID. The reducer rejects conflicts and merges in stable order. The explicit two-predecessor edge releases the join when both finish. This topology expresses simultaneous independent work and the one place where both results are required.
7. A conditional edge counts successes. Zero raises a domain exception mapped by the API to 503 for missing credentials on both writers, or 502 otherwise. One or two successes reach the response node. The Judge sees anonymous draft IDs and text. Strict validation precedes local weighted ranking. An invalid or unavailable Judge leaves editable unranked drafts. A programming defect propagates to the sanitized request boundary.
8. END terminates the graph and run_generation returns ComparisonResponse. FastAPI serializes it and the middleware adds X-Request-ID. Studio displays candidate cards, the selected text, scores and warnings. Editing invalidates old feedback. Manual review sends the edited text to /api/review-post and follows the independent review route.

LangGraph gives the team one inspectable schedule for preparation, parallel generation and recovery. The services still own prompt content, provider clients, response acceptance and editorial scoring. A simpler executor sufficed for two simultaneous calls, but the join and conditional termination previously lived inside imperative result collection.

### Closure questions

1. Which values are shared across requests and which are allocated per invocation?
2. Where can the server event loop yield while a synchronous provider call is blocked on HTTP?
3. If only Groq succeeds and the Judge returns invalid JSON, which draft, score and recommendation reach Studio?
