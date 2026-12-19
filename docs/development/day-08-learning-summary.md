# Day 8 - Batch 0 learning

In graph.py run_generation records a start event, enters local_execution, awaits ainvoke with the request, then extracts response. The join waits for both writers. Streaming reports work while it happens. Checkpointing saves a place for a later invocation. A request ID traces one exchange. A thread ID locates saved state. Ownership requires separate authorization. Interrupt resumption restarts the node, so place approved side effects in a subsequent idempotent step.

1. Why can either writer finish first?
2. Why buffer incomplete SSE frames?
3. Why does knowing a thread ID alone not authorize resumption?

## Batch 1 - editorial approval

Imagine an editor marking a sentence and leaving it on your desk. A stateless helper needs the whole assignment again tomorrow. A stateful helper can reopen the marked page. Graph state is the working page; a checkpoint records a version of it plus where execution should continue. A request ID is the receipt for one visit. A thread ID is the folder number used across visits. Knowing that number does not authorize someone to sign for the author. In a service the server must verify ownership before showing or resuming a thread.

A conditional edge is a signpost: once the choice exists it selects the next step. An interrupt is the wait for a missing signature. InMemorySaver is a desk tray in this Python process. Restarting Python empties the tray and the simulated accepted-revision dictionary. A durable checkpointer could reload the folder after restart, with separate ownership and retention controls.

### Follow the executable

[Complete runnable Python example](../../backend/examples/day08_approval.py). From PowerShell run:

```powershell
docker run --rm --network none -e LANGSMITH_TRACING=false -e PYTHONDONTWRITEBYTECODE=1 -v C:/Users/sapta/Work/AI-Linkedin-Generator:/repo -w /repo --entrypoint python postwave-day06-foundation -m backend.examples.day08_approval
```

| Code in execution order | What that line does |
|---|---|
| `StateGraph(Revision)` | Declares named state fields. Each node returns only the fields it changes. |
| `graph.compile(checkpointer=InMemorySaver())` | Attaches a saver to this graph instance. The runtime saves intermediate snapshots between graph steps. |
| `config = {"configurable": {"thread_id": f"editorial-{name}"}}` | Gives each fixture its own checkpoint history in the same saver. |
| `graph.invoke({...}, config)` | Runs synchronously until completion or interruption. In async caller code, use `await graph.ainvoke(input, config)`. Both accept a resume command as input. |
| `prepare` returns the replacement sentence | Records a proposal and preserves the original text. |
| `decision = interrupt(...)` | On first entry returns control to the caller. The proposal and choices are available in `paused["__interrupt__"][0].value`. The decision assignment has not finished. |
| `graph.get_state(config)` | Reads the saved proposal from `values` and pending node from `next` without executing it. |
| `graph.invoke(Command(resume="accept"), threads["A"])` | Selects A's saved run. The approval node starts again, prints its diagnostic again, and this time the interrupt expression evaluates to the supplied choice. B stays paused. |
| `if decision not in ...` | Rejects unsupported decisions before returning the routing field. |
| `add_conditional_edges(...)` | Routes the validated decision to accept or reject. |
| `accepted.setdefault(...)` | Records the first approved text for this immutable fixture revision. Repeating the accept step leaves one entry. A rejection records its status without writing to this collection. An email or append before the interrupt would happen twice. |
| `get_state_history(config)` | Retrieves snapshots newest first. Empty next means the branch finished. |
| `graph.invoke(None, before_accept.config)` | Replays the pending accept node from its saved checkpoint. The final assertion checks the actual collection after the second write attempt. |

### Observed in network-isolated Docker

```text
Review node entered: A
A {'proposal': 'We used a checklist.', 'choices': ['accept', 'reject']} next: ('approval',)
Review node entered: B
B {'proposal': 'I used a timer.', 'choices': ['accept', 'reject']} next: ('approval',)
Review node entered: A
Review node entered: B
A accepted history (newest first): [(), ('accept',), ('approval',), ('prepare',), ('__start__',)]
B rejected history (newest first): [(), ('reject',), ('approval',), ('prepare',), ('__start__',)]
Accepted revisions after replay: {'A': 'We used a checklist.'}
```

### Understanding questions

1. Why is the review-node diagnostic printed twice for each revision while the preparation step only runs once?
2. How can B remain paused after A accepts when both use the same graph and saver?
3. If acceptance sent an email, what would have to remember the revision ID to prevent duplicate delivery after a restart?

## Batch 2 - reading progress while work is running

Imagine two editors reviewing a brief. Each sends a short slip when their draft is ready. A coordinator numbers the slips as they arrive. Number 5 means the fifth report received for this assignment. Either editor can send it. When both editors have reported an outcome, the coordinator submits the usable drafts for review. Only the final delivery contains the writing.

### From the slip to the Python implementation

1. **Producer.** In nodes.py, prepare sends `writer({"type": "preparation_started"})` immediately before preparing the prompts. Its next emission follows the successful return. An exception skips the completion line.
2. **Parallel work.** Each _write call sends its own writer_started with the stable candidate ID. The existing synchronous LCEL call runs in a graph worker. _write constructs a Candidate before emitting writer_completed. Its expected-exception branch emits writer_failed with a fixed category. A programming defect escapes.
3. **Consumer.** In graph.py, stream_generation reads the middleware request ID (or creates one for a standalone invocation), initializes seq to 1 and yields Started. Each iterator has its own counter and response variable.
4. **Stream modes.** The async for line awaits one emission at a time. LangGraph custom mode carries reports written explicitly by nodes. Updates mode describes node-returned changes. Values mode would expose a whole state snapshot. PostWave selects custom and updates, requesting only the response output key for state updates.
5. **Thread handoff.** LangGraph 1.3.4's Pregel.astream stream_writer calls `aioloop.call_soon_threadsafe` to schedule a queue insertion on the event loop. A synchronous writer can report completion while its sibling is inside its SDK call. Waiting for the joined graph state instead would delay that report.
6. **Typed projection.** The custom branch adds request_id and the next seq. `progress_adapter.validate_python(...)` uses the type discriminator to select the permitted fields. A writer completion requires a known candidate ID; an extra post or exception field fails validation. The progress adapter also rejects either terminal type. `yield progress` hands one validated event to the caller while preserving the iterator's position.
7. **Evaluation.** The join routes zero candidates to failure. For one or two candidates final_response emits evaluation_started and calls the existing finish_generation once. Its result selects evaluation_completed or evaluation_unavailable. The latter can still lead to workflow_completed with usable unranked writing.
8. **Terminal delivery.** The updates branch keeps the final response privately. After the loop ends, Completed validates the response contract. The exception branch builds Failed using configuration, generation or internal. Both paths meet at one `yield terminal`. A cancelled or abandoned iterator need not deliver a terminal event.

See [the iterator](../../backend/workflows/generation/graph.py), [event contracts](../../backend/workflows/generation/events.py) and [offline consumer](../../tests/backend/test_day08_events.py). A request-local custom report avoids polling the graph, shipping private state or invoking a provider again. Arrival order describes observation; the existing reducer still determines candidate display order.

### Run the offline demonstration

From PowerShell with the existing foundation image:

```powershell
docker run --rm --network none -e PYTHONDONTWRITEBYTECODE=1 -v C:/Users/sapta/Work/AI-Linkedin-Generator:/repo -w /repo --entrypoint python postwave-day06-foundation -m unittest tests.backend.test_day08_events tests.backend.test_day06_generation tests.backend.test_day06_preparation tests.backend.test_api
```

Observed summary: 26 tests, OK. Request alpha received draft-a's completion first and beta received draft-b's first. Both final responses listed draft-a then draft-b.

### Understanding questions

1. Why does waiting for joined hide information that a writer can report immediately?
2. What stops a worker from putting draft text or a fake workflow_completed into the public progress stream?
3. When one writer succeeds and the Judge times out, which evaluation and terminal events should the author see?

## Batch 3 - delivering progress over HTTP

Imagine placing one printing order. With a traditional request you receive one receipt when the job finishes. With a streamed response the same order stays open while the print shop sends updates. SSE gives each update a simple text format. A WebSocket also allows the customer to send messages back over the open channel. Here the brief arrives in the initial POST and the remaining messages travel from server to client, so a single HTTP response is sufficient.

### Read the route in execution order

1. `async def generate_post_stream(data: PostRequest)` asks FastAPI to parse and validate the JSON body before it calls the route. Invalid input takes the ordinary HTTP validation path.
2. `async def frames()` defines an async generator. Calling it produces an iterator. Its body runs when StreamingResponse asks for bytes.
3. `async with aclosing(stream_generation(data)) as events` ties one existing graph event iterator to the HTTP body lifetime. There is one generation request.
4. `async for item in events` waits for the next validated event. Other requests and the sibling writer can continue during that wait.
5. `item.model_dump_json()` serializes the event, including escaping quotes and embedded line breaks. The surrounding data prefix and two LF characters form one SSE message. UTF-8 encoding preserves characters such as accented letters.
6. `yield` hands a frame to StreamingResponse and suspends at that line. The next iteration continues from there. A return would end the generator. Network chunks can split or combine frames, so the receiver uses the blank line to find a message boundary.
7. The route returns GenerationStreamResponse. Its media type identifies SSE. Cache-Control no-store instructs caches to avoid storing the response. X-Accel-Buffering no asks compatible proxies to forward bytes promptly. The actual Vite transport check establishes incremental delivery for this development setup.
8. Once HTTP headers have gone out, the status is fixed. The graph reports a later failure as workflow_failed inside the body. Closing a connection early can prevent delivery of the last frame.
9. The response subclass delegates sending to Starlette. Its finally block closes the body even if send was interrupted between frames. The AnyIO shield lets that cleanup await finish during cancellation. The frames context closes the generation iterator, whose own aclosing closes LangGraph's async iterator. Cancellation continues to the caller. Workers still own their synchronous SDK clients; a call already in progress may finish or time out and still incur charges.

[Route and serializer](../../backend/routes/posts.py) and [real HTTP example](../../tests/backend/test_day08_stream_http.py).

### Captured SSE frames from two separate requests

The first frame crossed the Vite proxy while the Groq fixture was blocked. The second came from a failed run read directly over loopback. Each data line ended with two LF bytes.

```text
data: {"request_id":"7d55900c-0148-4831-ace3-6c827f980302","seq":6,"type":"writer_completed","candidate_id":"draft-a"}

data: {"request_id":"fc6634d7-108f-4afc-83db-eb5e15deda11","seq":8,"type":"workflow_failed","category":"generation"}

```

Run the direct HTTP example from the repository root in PowerShell:

```powershell
docker run --rm --network none -e PYTHONDONTWRITEBYTECODE=1 -v "${PWD}:/repo:ro" -w /repo --entrypoint python postwave-day06-foundation -m unittest tests.backend.test_day08_stream_http
```

### Understanding questions

1. Why can a valid SSE response have HTTP status 200 and finish with workflow_failed?
2. How do the JSON serializer and the blank line serve different purposes when a draft contains a newline?
3. If the author closes the connection while a synchronous writer is running, which resources can the server release immediately and which remain owned by the worker?

## Batch 4 - reading the stream in Studio

Imagine a printer delivering strips of paper. A strip might contain three messages or end halfway through a letter. To read the messages, first reconstruct the letters, then find the blank lines separating complete messages. Keep the unfinished strip for the next delivery.

### Follow streamPost in frontend/src/lib/api.js

1. `fetch("/api/generate-post/stream", ...)` sends the writing brief once. The signal connects this fetch to the active AbortController. Before reading, check the HTTP status, media type, body and server request ID.
2. `response.body.getReader()` takes ownership of the ReadableStream. Each awaited read returns a Uint8Array of bytes or signals end of input. A read can complete while the backend's second writer is still running.
3. `decoder.decode(value, { stream: !done })` keeps partial UTF-8 characters inside TextDecoder. The final call flushes its state. Fatal decoding rejects invalid or incomplete characters.
4. Append decoded text to pending and normalize CRLF. Search for the blank line. Slice out one complete frame, retain the rest and repeat until the buffer holds only an unfinished frame.
5. Parse the JSON after data:. Compare its request ID to the header and seq to the next expected number. advance checks the event's fields and permitted state transition. A candidate completion requires a running writer with the same stable ID. The sibling's state is copied unchanged.
6. `onProgress(state)` gives React a new immutable snapshot. React may combine updates into one render. The snapshot includes both writers, so a later update cannot erase the sibling's completion.
7. On workflow_completed, validate the existing ComparisonResponse and reconcile candidate IDs and Judge status with the milestones. Keep the result local until clean EOF. Any extra frame, truncated frame or missing terminal success rejects the operation. A workflow_failed event ends the request with a safe message.
8. The finally block cancels the reader and releases its lock, including when parsing fails. There is no fallback POST.

### Why Studio checks ownership

Consider cancelling one print order and starting another. A late receipt from the first order must not mark the second one complete. In App.jsx each accepted operation captures its own controller and revision. `ownsRequest()` compares both before setting progress, replacing candidates, showing an error or clearing busy. Stop waiting increments the revision before aborting. The timeout applies to the current connection. Synchronous provider work can continue after the browser stops waiting.

Only terminal success returns the comparison to submit. Ordinary milestones update the short progress region. The stage heading is a polite live status; individual writer labels are available to read without announcing every update. Refinement and manual review still use their own contracts.

### Understanding questions

1. Why does decoding every network chunk independently risk corrupting a Unicode draft?
2. What happens if both writers finish and the connection closes before the final comparison arrives?
3. Why check operation ownership in finally even after aborting the old request?

## Day 8 in one request

**Offline lesson.** Think of saving an editorial assignment in a folder while its author decides. In day08_approval.py, `graph.compile(checkpointer=InMemorySaver())` saves each step in memory. The thread ID selects the folder. `interrupt(...)` hands a question to the caller. `graph.invoke(Command(resume="accept"), config)` restarts the interrupted node with the answer. The later accept node uses `accepted.setdefault(...)` so replay leaves a single accepted revision. Restarting the process empties both stores. The Batch 1 walkthrough above follows those lines through both decisions.

**Production path.** Think of receiving dispatch updates for one delivery. This workflow finishes during one HTTP request. The custom writer sends a slip when its candidate is ready; the other writer may still be working. The Batch 2 walkthrough follows each slip from the node to the typed event. Batch 3 follows that event through the HTTP response. Batch 4 follows the same bytes into Studio.

### The final reader boundary

```js
requireEvent(boundary <= MAX_FRAME_CHARS);
const frame = pending.slice(0, boundary);
```

The first line limits the size of one complete message before parsing. The second extracts just that frame. After complete messages have been consumed, `requireEvent(pending.length <= MAX_FRAME_CHARS)` also limits the unfinished remainder. Imagine a printer that never prints the blank separator: without this last check Studio would keep the growing message in memory until the request ended. A rejected frame follows the existing cleanup path and leaves the editor intact.

### Understanding questions

1. Why does the offline author approval need saved state while production progress can use one HTTP request?
2. Which event is allowed to carry a draft, and when can Studio actually put it in the editor?
3. If the author stops waiting while Groq is writing, which layer protects the next draft from a late result?
