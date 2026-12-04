# Day 4 learning guide

Follow A through I, then trace the Studio request below. The runnable lessons use local functions and synthetic messages. Production uses synchronous LCEL for each writer and the native Gemini SDK for evaluation.

## A. LangChain fundamentals

### What a model abstraction solves
Previously Gemini accepted SDK contents/config while Groq accepted HTTP JSON.
PostWave translated the same DraftPrompt separately into those formats. A common
chat interface gives future stages one input shape (messages), invocation contract
and response representation (AIMessage). Provider transport details still differ.
The abstraction does not improve writing by itself; that needs benchmark evidence.

```text
PostWave: source analysis → editorial prompt → validation and recommendation
LangChain: common messages → provider adapter → standardized response
Provider SDK: authentication, HTTP transport and request serialization
```

| Package/project | Responsibility | Used today? |
|---|---|---|
| langchain-core | Common messages, models, templates, runnables | Yes |
| langchain-google-genai | Common input to Google SDK | Production writer |
| langchain-groq | Common input to Groq SDK | Production writer |
| langchain | Higher-level conveniences and agent APIs | Not installed |
| LangGraph | Workflow state, stages, routing and execution | Not installed; Day 5 |
| LangSmith | Observability/evaluation tooling | Transitive package; cloud tracing disabled |

A direct dependency is explicitly requested in requirements. A transitive dependency
is requested by another package: core needs LangSmith, and the Groq adapter needs
groq. Three direct pins add 19 distributions in total. Docker constraints preserve
exact versions of the full runtime inventory; constraints restrict versions while
the requirements/dependency graph decides what gets installed. Existing FastAPI,
Pydantic, Google SDK and HTTPX pins did not change.

The application declares FastAPI, Uvicorn, Pydantic, python-dotenv, google-genai, HTTPX and the three LangChain packages directly. Core defines the message and runnable contracts. The two integration packages translate them into provider requests. A transitive dependency arrives because a selected package requires it. LangSmith is one such distribution. The complete reproducible Linux inventory lives in backend/constraints-docker.txt.

Read the pinned runtime version from the installed distribution. An application can use this to explain why a wrapper behaves differently after an upgrade.

```python
from importlib.metadata import version
print(version("langchain-core"))  # 1.9.0
```

Revision: which distribution supplies RunnableSequence, and which one translates Gemini requests?

## B. Messages

### Message objects from the basics
The standalone example is backend/examples/day04_foundation.py:

```python
SystemMessage("Use supplied facts.")
HumanMessage("I learned Docker.")
AIMessage("Docker helped me understand service networking.")
```

These are three Python objects, not provider requests. SystemMessage carries app
instructions, HumanMessage carries user content, AIMessage represents a response.
Here AIMessage is synthetic, created by hand. Their .type values are system, human,
ai; .content contains the strings. An adapter maps human to the provider's user role.

BaseMessage is their shared parent contract, so a function can accept a list of
different roles using one common type. Messages can carry IDs and metadata too.
AIMessage.response_metadata can contain completion details; usage_metadata can
contain available token counts. We do not invent either in these examples. Real
content may be a list of blocks rather than a string; the writer must extract it safely.

Separate roles express an instruction boundary; they do not guarantee resistance
to prompt injection or factual accuracy. PostWave still treats source as untrusted.
### Existing DraftPrompt → messages
Previous representation in prompt_service.py, unchanged:

```python
@dataclass(frozen=True)
class DraftPrompt:
    system: str
    user: str
```

dataclass generates a constructor. frozen=True prevents normal field reassignment.
Both fields already contain final text; there is no need to rediscover NLP context.

Actual new code in langchain_foundation.py:

```python
def to_messages(prompt: DraftPrompt) -> list[BaseMessage]:
    return [SystemMessage(content=prompt.system), HumanMessage(content=prompt.user)]
```

Line by line:

1. Accept the existing typed DraftPrompt; return message objects sharing BaseMessage.
2. Copy system verbatim into a SystemMessage.
3. Copy user verbatim into a HumanMessage, preserving order.

Example input: a system rule and a JSON user string containing Python code,
नमस्ते 🌊, newlines and literal {this}. Output: two objects whose content equals
those exact strings. Braces do not become variables. Decoding the JSON recovers the
same accepted source. Existing FastAPI input trimming happens before prompt creation;
this conversion does not restore whitespace intentionally trimmed earlier.

Takeaway: a future graph generation node can consume DraftPrompt without rerunning
analysis. PromptService remains the owner of grounding, preferences and narrative.

## C. Chat models

### Constructing versus executing a model
Actual factory use:

```python
with configured_model("gemini") as model:
    model_id = model.model
```

This creates/closes a configured object without generating a completion. The
example prints its ID and configuration summary, never a model repr or credential.
It temporarily supplies synthetic keys and restores the environment afterward.

Common factory lines:

```python
model_id = settings.model_for(provider)
key = settings.api_key(provider)
with local_execution(), ExitStack() as resources:
```

The first line reads existing model settings; blank values retain original defaults.
The second uses existing server-side credentials, including Gemini_API_Key, and
raises ConfigurationError for missing keys before allocating clients. The third
establishes a local tracing scope and resource owner. Nothing allocates at import
or application startup. Allocation begins only when entering with: lazy initialization.

Actual Gemini configuration:

```python
model = _DefaultTemperatureGemini(
    model=model_id, api_key=key, vertexai=False,
    temperature=None, max_output_tokens=4096,
    timeout=35, max_retries=1,
)
```

The subclass inherits ChatGoogleGenerativeAI and only changes temperature to an
optional float defaulting to None. model/key use existing settings. vertexai=False
keeps the Gemini Developer API. None preserves SDK temperature omission rather than
the wrapper's 0.7 default; explicit None also avoids its automatic Gemini-3 setting.
The remaining fields set the output cap, timeout in seconds and one SDK attempt.

Actual Groq configuration:

```python
timeout = httpx.Timeout(35, connect=10)
sync = resources.enter_context(groq.Groq(
    api_key=key, timeout=timeout, max_retries=0,
))
asynchronous = groq.AsyncGroq(api_key=key, timeout=timeout, max_retries=0)
resources.callback(lambda: asyncio.run(asynchronous.close()))
model = _DefaultTemperatureGroq(
    model=model_id, api_key=key, temperature=None,
    timeout=timeout, max_retries=0,
    model_kwargs={"max_completion_tokens": 4096},
    client=sync.chat.completions,
    async_client=asynchronous.chat.completions,
)
```

Read it in order: timeout sets connect to 10 and read/write/pool waits to 35 seconds.
These are transport limits, not an overall deadline. enter_context registers sync
SDK closure. AsyncGroq has its own close coroutine, registered for exit. Supplying
both completion resources stops ChatGroq creating additional unowned SDK objects.
model_kwargs retains the native max_completion_tokens field. Zero Groq retries means
one attempt. The subclass allows None and removes the temperature key from prepared
parameters, avoiding both 0.7 and JSON null.

The wrappers still differ, and these temperature hooks are tied to their pinned
implementations. The outbound payload determines provider behavior.
### Client lifecycle
@contextmanager turns the factory's yield into the body of with. Code before yield
constructs the model; the caller receives it; leaving with unwinds ExitStack on
success or exceptions. Do not retain a model after its context exits: clients close.

Google creates sync and async resources. The project registers:

```python
resources.callback(model.client.close)
resources.callback(lambda: asyncio.run(model.client.aio.aclose()))
```

ExitStack is last-in, first-out: async closes, then sync closes. The lambda creates
the close coroutine only at exit. asyncio.run supplies a temporary event loop for
cleanup. The factory rejects entry on an active event-loop thread before allocation;
it is intended for sync workers. A future async boundary needs its own lifecycle.

ChatGroq normally allocates sync and async SDK clients during model validation.
The factory supplies both and keeps ownership. No client is globally shared. This
preserves the existing call-scoped philosophy without introducing a service container.
Future LangGraph generation nodes can enter the context, execute, and release it.
### Retry semantics, limits and privacy
Google adapter 4.2.0 converts timeout seconds to milliseconds: 35 → 35000. Its
max_retries maps directly to HttpRetryOptions(attempts=...), so 1 means one attempt.
Groq max_retries counts retries after the initial request, so 0 means one attempt.
Identical parameter names do not imply identical semantics. No extra retry layer
is introduced.

4096 tokens limit provider generation. 12000 characters bound accepted application
text through unchanged validation. Tokens may represent word pieces, punctuation or
parts of Unicode sequences; these counts are not interchangeable. Finish-reason
and response-format checks are also required during generation.

local_execution disables automatic LangSmith traces, clears/restores an inherited
LangChain tracer and rejects enabled obsolete v1 flags. Compose explicitly disables
modern and legacy tracing flags. No process-wide environment mutation is used to
control concurrent execution. Keep factory use inside its context; do not attach
external callbacks. Installing LangSmith transitively is not tracing authorization.
### Gemini from message list to accepted text
configured_model selects the Google adapter using the existing Gemini model/key
accessors. The adapter converts SystemMessage to systemInstruction and HumanMessage
to a user contents part. The SDK serializes the model ID into the request URL.
Temperature is omitted, maxOutputTokens is 4096 and the SDK timeout becomes 35
seconds at HTTP. One attempt is allowed. No tools or thinking settings are added.

A representative adapter response, simplified to important fields, is:

```python
AIMessage(
    content=[
        {"type": "thinking", "thinking": "Internal reasoning"},
        {"type": "text", "text": "Docker taught me an important lesson.\n\n"},
        {"type": "text", "text": "Services need reachable names."},
    ],
    response_metadata={"finish_reason": "STOP"},
)
```

Expected extracted final text:

```text
Docker taught me an important lesson.

Services need reachable names.
```

The pinned adapter otherwise strips newlines from each text part. PostWave's Google
subclass now uses its _generate extension hook to call the pinned request builder,
execute client.models.generate_content, and reuse the pinned result converter. It
then restores original text/thought blocks from each SDK candidate so paragraph
separators survive. Nontext fields become unsupported blocks, not serialized data.

Key restoration lines in langchain_foundation.py:

```python
fields = part.model_dump(exclude_none=True)
if set(fields) - {"text", "thought", "thought_signature"}:
    blocks.append({"type": "unsupported"})
elif part.text is not None:
    blocks.append({"type": "thinking", "thinking": part.text} if part.thought
                  else {"type": "text", "text": part.text})
```

model_dump inspects which provider fields are actually present. The set subtraction
rejects capabilities beyond supported text/thought/signature fields. A thought is
labeled as thinking; ordinary text retains every character. This is a version-bound
compatibility correction, not a replacement NLP or prompt system. Upgrade review
must recheck it against the selected adapter implementation.
### Groq from messages to accepted text
configured_model constructs owned Groq and AsyncGroq SDK clients and gives their
completion resources to ChatGroq. invoke serializes separate system/user messages
and calls chat.completions.create through the SDK. The configured model remains
openai/gpt-oss-120b unless existing settings intentionally select another model.

The serialized body keeps max_completion_tokens=4096. Temperature, reasoning_format,
reasoning_effort and service_tier are omitted. The pinned wrapper otherwise chooses
on_demand explicitly; the subclass leaves the tier unset to match the native request.
n=1 and stream=false make existing defaults explicit. Timeout remains 35 seconds
with a 10-second connect limit; SDK max_retries=0 means one attempt.
Both owned SDK clients explicitly keep https://api.groq.com, the previous native
endpoint, instead of accepting the SDK's additional GROQ_BASE_URL environment option.

Representative response:

```python
AIMessage(
    content="Service names made my Docker setup easier to understand.",
    additional_kwargs={"reasoning_content": "Internal provider reasoning"},
    response_metadata={"finish_reason": "stop"},
)
```

Only content becomes the draft. additional_kwargs is metadata, not an extra paragraph.
No reasoning-format/effort setting is introduced to obtain this separation. If
inline reasoning markers appear in content, PostWave rejects the output instead of
guessing where a final answer begins. Groq is the provider; this is not xAI Grok.

## D. Prompt templates

### Templates as a standalone learning example
```python
template = ChatPromptTemplate.from_messages([
    ("system", "Explain to {audience}."),
    ("human", "{source}"),
])
messages = template.invoke({"audience": "engineers", "source": prompt.user}).to_messages()
```

from_messages declares stable roles and text. {audience} and {source} are named
variables. invoke supplies their values and returns ChatPromptValue, not a model
response. to_messages exposes the formatted message objects. System output is
"Explain to engineers."; human output is the original prompt.user string, including
literal braces. Inserted values are not recursively interpreted as templates.

PromptTemplate handles a string-only prompt; ChatPromptTemplate retains separate
roles. Neither replaces PostWave's richer Dynamic Prompt Builder today. Never turn
raw user source into a new template and format it again. Template.invoke is also
a runnable that can inherit tracing, so the example uses local_execution.
### Format a prompt and inspect the value

PromptTemplate.from_template("For {audience}: {source}") defines two named slots. Calling partial(audience="engineers") fills one slot ahead of time. Invoking with source="{raw} 🌊" returns a formatted prompt value. Its to_string() yields "For engineers: {raw} 🌊". The braces in the inserted string survive.

ChatPromptTemplate.from_messages defines role-specific templates. The example formats them and calls to_messages(), producing the pairs ("system", "Write clearly.") and ("human", "{raw} 🌊"). A plain string holds characters. A template holds slot definitions. Formatting supplies values. A formatted chat prompt retains roles when converted into standardized message objects. Production PromptService has already done its editorial work when it returns DraftPrompt, so the writer copies both final strings exactly once.

StrOutputParser extracts "Draft" from the synthetic AIMessage. JsonOutputParser turns the JSON text into a dictionary. Score.model_validate then checks the integer and its 1–10 bounds and returns score 8. Provider structured output can constrain generation to a schema. Application validation checks the response actually received. Only the offline lesson uses these parsers here.

## E. Runnables and LCEL

### Batch 3 — run one stage, then compose three
Run the local lesson with python -m backend.examples.day04_runnables in the backend container. It uses synthetic values under local_execution. The following outputs came from langchain-core 1.9.0.

| Expression in the example | What executes and what comes back |
|---|---|
| RunnableLambda(double).invoke(5) | The wrapper calls the ordinary Python function with integer 5 and returns integer 10. Wrapping it adds a shared invocation interface. Its algorithm and cost stay the same. |
| parse &#124; twice &#124; label | Python's overloaded pipe operator constructs a RunnableSequence. Invoking it on " 5 " calls int, then double, then formatting. The types are str → int → int → str. The result is "result=10". Construction executes none of the stages. |

RunnableConfig supplies execution options. The example uses a run name to identify the invocation, tags to group runs, and synthetic chapter metadata to describe it. max_concurrency=2 bounds concurrent work for supported batch methods. Callbacks observe execution and can see inputs or outputs. Production supplies an empty callback list at the outer sequence and disables automatic tracing in the model context. Request correlation still comes from PostWave's copied request context. The sequence can propagate its own internal child callback managers to stages.

### Follow the production code

Previously _generate_writer called to_messages, chat.invoke and final_text directly. Now the configured_model block contains these two lines:

    chain = RunnableLambda(messages_for_writer) | chat | RunnableLambda(accept_response)
    return chain.invoke(prompt, config={"callbacks": []})

1. messages_for_writer accepts a DraftPrompt and delegates to the original role conversion. It also accepts the existing string input as a single human message. JSON, code, Markdown and Unicode remain literal.
2. The chat object already implements Runnable. It receives list[BaseMessage] and returns AIMessage with completion and usage metadata. Only this stage makes the writer request.
3. accept_response selects reported token counts, checks completion and content through final_text, and applies _text to the extracted string. A malformed draft logs the existing rejection event and raises. An accepted draft logs available counts and returns str.
4. The return expression invokes the complete sequence synchronously before exiting the with block. ExitStack closes the clients on success or exception. ComparisonService owns recovery, diagnostics, Judge evaluation and selection.

LCEL gives the writer a composable input/output contract that a future graph node can call. Ordinary functions still express local business rules directly. Persistent state, conditional routing and graph execution require separate orchestration. Async and batch methods and parallel branches in this lesson use only local functions. The production model owner requires a synchronous worker.

Revision questions: What value crosses each pipe? Why does usage collection precede conversion to str? Which context closes clients if the last stage raises?

## F. Execution methods

The production worker calls invoke once and waits for its draft. Python owns concurrency across providers. The offline lesson below exercises the other execution interfaces with a local integer function. Batch accepts several independent inputs, while parallel branches accept the same input. A framework batch can issue separate requests when its runnable contains a model.

| Offline expression | Observed behavior |
|---|---|
| await twice.ainvoke(3, config) | The event loop can run other work while awaiting 6. A synchronous RunnableLambda can delegate to a worker thread. A runnable wrapping an async function can await its native coroutine. An async interface alone gives no speed guarantee. |
| sequence.batch(["3", "1"], config) | Independent inputs can execute concurrently. The returned list preserves input order: ["result=6", "result=2"]. |
| await sequence.abatch(["2", "4"], config) | The asynchronous batch returns ["result=4", "result=8"]. Provider-side batching is a separate API capability. |
| sequence.batch(["bad", "2"], config, return_exceptions=True) | int raises ValueError on the first input and the remaining stages for that input are skipped. The result positions contain ValueError and "result=4". Ordinary invoke propagates the exception to its caller. |
| RunnableParallel(original=RunnablePassthrough(), doubled=twice).invoke(5) | Each branch receives 5. Passthrough retains its input while the other branch derives 10. The result is {"original": 5, "doubled": 10}. |


Revision: which result position belongs to an input that finishes last? What would a batch of three model inputs do to the request budget?

## G. Output processing

### Completion, extraction and validation are different steps
The core extraction conditions in model_response.py are:

```python
expected = {"gemini": "STOP", "groq": "stop"}[provider]
if response.response_metadata.get("finish_reason") != expected:
    raise MalformedProviderResponse("Provider did not complete the draft")
```

The provider identifies completion differently; PostWave owns the strict acceptance
policy. A partial post with a length/safety/tool termination is rejected even if it
contains readable text. No finish reason means no proof of normal completion.

For content, the function accepts a string or ordered list of text/string blocks.
It skips explicitly typed thinking/reasoning blocks and rejects unknown/nontext or
malformed blocks. The final join is:

```python
text = "".join(parts)
```

It preserves the provider's text boundaries without inserting invented spaces or
paragraphs. Empty/thought-only output reaches _text and is rejected. Tool-call
metadata also causes rejection, regardless of any accompanying text.

Four separate boundaries matter:

| Boundary | What it establishes |
|---|---|
| Provider 4096-token cap | Generation budget, not acceptance |
| Finish reason | Whether the provider completed normally |
| _text, 12000 characters | Nonempty, bounded application text |
| Pydantic response | Candidate fields, relationships, ranking consistency |

StrOutputParser alone would not preserve these checks. Turning an AIMessage into
a string representation would expose metadata and is never used.

Run this from the project root inside the backend environment. The synthetic response contains two paragraphs. The first function checks completion, roles and content blocks. The second checks the final size and strips outer whitespace.

```python
from langchain_core.messages import AIMessage
from backend.services.model_response import final_text
from backend.services.llm_service import LLMService

message = AIMessage(content="First paragraph.\n\nSecond paragraph.",
                    response_metadata={"finish_reason": "stop"})
print(repr(LLMService._text(final_text(message, "groq"))))
# 'First paragraph.\n\nSecond paragraph.'
```

## H. Structured output

### Batch 4 — from a model opinion to a validated review
A sentence such as “the hook works well” expresses an opinion. A JSON object gives software named fields. JSON Schema describes which fields, types and ranges the provider should generate. PostWave supplies JudgeOutput.model_json_schema() to Google GenAI. Pydantic enforces the corresponding constraints locally, and PostWave checks whether the evaluation belongs to this request. Valid structure alone gives no evidence that a judgment is factual, fair or useful.

Read these six synthetic evaluations alongside ScoreService.review and Scores.overall:

1. Scores.model_validate_json reads a JSON object with grounding 10 and the four other scores 7. It returns a Scores object. Calling overall() returns 8.0.
2. Changing hook to 11 violates its upper bound. Removing hook violates a required field. Supplying the string "7" violates strict integer typing. Each produces ValidationError.
3. json.dumps(values) serializes the Python mapping. The native service first bounds the raw text and runs json.loads. A dangling brace fails syntax here. A syntactically valid empty object passes JSON parsing but fails JudgeOutput validation because reviews is required.
4. chat.with_structured_output(JudgeOutput, method="json_schema", include_raw=True) creates a runnable. invoke sends the schema with the prompt, then locally parses the AIMessage. For valid synthetic JSON the returned raw value is an AIMessage, parsed is JudgeOutput and parsing_error is None. For {"reviews":[]} raw remains available, parsed is None and parsing_error contains the parser exception. A MAX_TOKENS response containing valid JSON also yielded JudgeOutput. Completion and size therefore need independent checks. The native production Judge can perform both before parsing.
5. An otherwise valid review for candidate "different" passes JudgeOutput. ScoreService compares the actual IDs against the submitted IDs using both length and set equality. With only draft-a submitted it raises InvalidStructuredOutput. This request-specific rule cannot be expressed by a reusable static score schema alone.
6. Scores.overall computes round((2 * grounding + audience_fit + hook + readability + actionability) / 6, 2). The model with grounding 10 and four 7s ties the all-8 model on 8.0, then wins on grounding. Python max over (overall_score, grounding) returns the earlier candidate on an exact tie. The LLM supplies five judgments. PostWave owns the arithmetic and recommendation.

Read the production path in order. ScoreService.review serializes anonymous IDs and posts alongside source and preferences, and passes the schema and configured Judge model into generate_gemini. Its schema branch creates a call-scoped Google client, issues one constrained request and extracts only allowlisted reported counts. SDK context exit releases the synchronous transport. The STOP check rejects incomplete results. _judge_text bounds raw text before decoding JSON. JudgeOutput.model_validate_json validates required fields, strict scores 1–10, feedback limits and additional fields. The ID check binds those reviews back to the original candidates. ComparisonResponse finally checks relationships among selected text, candidate IDs, reviews and deterministic scores.

Usage is available even for a response that later fails validation. A synthetic promptTokenCount of 9 yields input_tokens=9 with no invented output or total count. Where reported, candidate tokens plus thought tokens represent Google output usage. Counts reveal neither candidate quality nor factual correctness. A failed Judge leaves surviving drafts editable and unranked.

Revision questions: Why can parsing succeed on a truncated evaluation? Where is an unknown candidate ID rejected? Which candidate wins a weighted-score tie?

Use the actual project schema to convert five judgments into a reproducible score.

```python
from backend.schemas.score_response import Scores
scores = Scores(grounding=10, audience_fit=7, hook=7, readability=7, actionability=7)
print(scores.overall())  # 8.0
```

The constructor checks each integer's range. The method gives grounding two of the six units of weight. A valid object can still refer to the wrong candidate, so ScoreService checks coverage separately.

## I. Production engineering

### Batch 2 — follow one real writer invocation
The previous Gemini writer directly called client.models.generate_content and read
response.text. The previous Groq writer posted HTTP JSON and read
choices[0].message.content. Both separately checked completion and bounded text.
Now the provider implementations share one explicit synchronous model interface.
PostWave still owns prompt intelligence, orchestration and acceptance rules.

Actual routing in llm_service.py:

```python
if schema is None:
    return LLMService._generate_writer("gemini", prompt, model=model)
```

This branch is at the start of generate_gemini. A normal writer has no schema and
takes the new path. ScoreService supplies JudgeOutput.model_json_schema(), so it
continues into the original native Google SDK code. generate_groq delegates to
_generate_writer("groq", ...). There is no second active native Groq writer path.

The intermediate Batch 2 version below makes each stage visible. Section E shows the final composed implementation.

```python
model_id = model or LLMService.model_for(provider)
messages = to_messages(prompt) if isinstance(prompt, DraftPrompt) else [HumanMessage(content=prompt)]
started = perf_counter()
with configured_model(provider, model=model_id) as chat:
    response = chat.invoke(messages, config={"callbacks": []})
    counts = token_counts(response, provider)
    try:
        text = LLMService._text(final_text(response, provider))
    except MalformedProviderResponse:
        event("writer_response_rejected", operation="writer_response", provider=provider,
              model=model_id, duration_ms=(perf_counter()-started)*1000, **counts)
        raise
    event("writer_response_accepted", operation="writer_response", provider=provider,
          model=model_id, duration_ms=(perf_counter()-started)*1000, **counts)
    return text
```

Read this sequence carefully:

1. Reuse the model snapshot selected by the worker, otherwise read existing settings.
2. Convert final DraftPrompt strings; legacy string inputs become one human message.
3. Start a monotonic elapsed-time measurement.
4. Enter the lazy model context, which owns clients and blocks automatic cloud traces.
5. invoke receives a list of messages. It synchronously runs the selected adapter.
   Explicit empty callbacks exclude inherited runnable callbacks; they do not create
   a new execution thread or pool.
6. The adapter builds the SDK request, the SDK executes HTTP, and the adapter returns
   AIMessage. LangChain's BaseChatModel defines this shared invocation contract.
7. Select only available numeric counts; never print the entire response.
8. Inspect completion/content and run the existing text validator inside the owned
   context. Extracting text alone does not establish a valid draft.
9. Log accepted/rejected status, duration, model fingerprint and reported counts.
   Re-raising preserves the existing worker's failure recovery.
10. Returning exits the context and closes both resource types before delivery.

Example input messages:

```text
SystemMessage(content="Use source facts only.")
HumanMessage(content='{"source":"I learned Docker networking.","context":{...}}')
```

The full production payload also contains existing preferences and narrative
direction selected by PromptService. Those strings do not change in this batch.
### Failures, ownership and concurrent work
Groq SDK timeout, connection, HTTP-status and response-validation exceptions are
mapped to existing categories. Google's known wrapper chains a native APIError;
error_category follows only that recognized cause. It does not inspect raw messages
or follow arbitrary RuntimeError causes into unrelated provider errors.

The configured_model with block encloses invoke, extraction and validation, so a
timeout, empty result or oversized post still closes both sync/async clients. The
existing request-scoped two-worker executor remains the only writer concurrency
mechanism. Each worker receives copied request context, and each factory is local
to that worker. Source analysis and prompt construction happen once before them.

After both workers finish, ComparisonService retains successes in stable candidate
order, runs existing quality diagnostics and invokes the native Judge. A failed
writer does not discard the other draft; a failed Judge returns valid unranked drafts.
There is no cross-provider fallback or extra request. Manual review remains one
schema-bearing native Google call.
### Usage and safe observability
usage_metadata is LangChain's normalized view; response_metadata retains adapter
details. Normalization can fill missing numbers with zero or derive a total. Those
values must not be presented as reported measurements without provenance.

The Google correction preserves available original numeric counts in internal
postwave_token_counts metadata. output_tokens combines reported candidate tokens
and reported thought tokens when available. Groq token_counts selects original
prompt_tokens, completion_tokens and total_tokens from token_usage. It does not
invent a total when absent. A genuine zero is retained; missing fields stay absent.
The providers need not account for reasoning identically. These are not post-length
measurements or a cost estimate.

Safe events contain request ID, provider, fingerprinted model, duration, outcome and
allowlisted integer counts. Never log response_metadata wholesale. Third-party
adapter/SDK HTTP log namespaces are prevented from propagating raw feedback/debug
payloads; PostWave's own safe events remain available.

local_execution and explicit empty invoke callbacks prevent automatic exports from
modern inherited tracing settings, an ambient trace or surrounding runnable callbacks.
Both context changes are restored after execution. There is no process-wide
environment mutation and no LangSmith cloud tracing authorization.

Quick revision for Batch 2:

- invoke receives messages and returns AIMessage through a common chat interface.
- Provider adapters translate requests; PostWave decides whether output is usable.
- Reasoning metadata is not draft text. A normal finish reason is mandatory.
- Token cap, finish state, text bounds and Pydantic checks solve different problems.
- Retry values differ between providers; one attempt remains the budget.
- Resource ownership covers failures as well as successful output.
- The Judge stays native. Each writer runs its own synchronous LCEL sequence.

Three understanding questions:

1. Why does a readable draft with finish_reason=length still fail acceptance?
2. Why must missing total_tokens stay absent even if input/output counts are known?
3. Why must extraction stay inside the model context rather than after it exits?

Limitations: version-bound adapter hooks, synchronous-only lifecycle, conservative
rejection of unknown content/inline reasoning, unverified live model access and no
measured writing-quality improvement. Section E shows how these stages compose.
### Run and revise
```powershell
docker compose exec -T backend python -m backend.examples.day04_foundation
```

The four outputs show synthetic message content, exact DraftPrompt conversion,
formatted template messages and current writer configuration. No model is invoked.
Configured IDs can differ if the existing environment intentionally selects others.

Quick revision:

- PostWave owns editorial intelligence; LangChain standardizes interaction.
- A DraftPrompt is already final text; message conversion does not rebuild it.
- A template invocation can format messages without requesting a completion.
- Inspect wrapper defaults rather than copy tutorial settings.
- Own and close both sync and async SDK resources.
- One Google attempt and zero Groq retries express the same request budget here.
- Both production writers use the foundation inside an LCEL sequence.

Three understanding questions:

1. Why does literal {audience} inside source remain unchanged in to_messages?
2. Why are Google's retry value 1 and Groq's value 0 intentional?
3. Why does closing Google's synchronous client alone leave cleanup incomplete?

Known limits: synchronous-only lifecycle, version-bound adapter hooks, no live
compatibility proof and no measured writing improvement. No graph execution,
automatic refinement or Judge migration has been introduced.

Observe the difference between a reported count and a missing count.

```python
from langchain_core.messages import AIMessage
from backend.services.model_response import token_counts
message = AIMessage(content="Draft", response_metadata={"token_usage": {"prompt_tokens": 9}})
print(token_counts(message, "groq"))  # {'input_tokens': 9}
```

Only the reported input count enters the safe event. Neither the draft nor the whole metadata dictionary belongs in logs.

## Walk through a Studio request

Suppose a user enters "I learned to inspect Docker logs before restarting a service", selects Practical, and supplies an audience. The following traces the normal entry points. Generated prose and scores depend on the provider.

| Stage and actual entry point | Input, output and error behavior |
|---|---|
| 1. App.jsx, submit | Takes the form values, checks the brief, trims source and audience, and snapshots the inputs. It guards duplicate clicks and owns the AbortController. |
| 2. lib/api.js, generatePost and request | Sends one JSON brief to /api/generate-post. The dev proxy strips /api. The client checks HTTP status and the comparison contract before updating Studio state. |
| 3. routes/posts.py, generate_post | FastAPI constructs PostRequest before calling the route. Invalid input receives a validation response. The route passes one validated object to ComparisonService.generate. |
| 4. nlp_service.analyze_text | Reads the source once and returns WritingIntelligenceProfile. ComparisonService handles a ValueError by continuing with a fallback profile. |
| 5. PromptService.build_prompts | Combines validated source, audience, style and selected context. Returns two frozen DraftPrompt objects with system and user strings. Explicit preferences take priority. Primary and alternative directions come from supported source evidence. |
| 6. ComparisonService.generate and generate_candidate | Snapshots the configured model and submits each prompt to one of two workers with copy_context().run. draft-a belongs to Gemini and draft-b to Groq. Futures are collected in that order even if Groq finishes first. |
| 7. LLMService._generate_writer and configured_model | The worker resolves its credential on demand, creates its clients and model, and composes the three stages inside the context. A missing credential fails that worker. A chain cannot outlive the clients. |
| 8. messages_for_writer, chat, accept_response | RunnableSequence.invoke converts DraftPrompt to SystemMessage and HumanMessage, passes both to the provider adapter, then receives AIMessage. It reads reported usage before final_text checks completion and supported content. _text enforces a nonempty draft of at most 12,000 characters. Resource cleanup runs on success and exceptions. Only draft text returns to the worker. |
| 9. ComparisonService.generate and writing_quality.analyze_candidates | Workers return Candidate objects through the collector. One survivor proceeds with a warning. Zero survivors yield 503 for missing configuration on both paths or 502 for generation failure. Local diagnostics run over survivors and record a status. The diagnostics payload is discarded, and a diagnostic exception preserves drafts. |
| 10. review_candidates and ScoreService.review | Serialize the source, style, audience and anonymous candidate IDs/text. Send one native schema-bearing Gemini request. The response must finish with STOP. _judge_text bounds the serialized text at 401,056 characters before JSON decoding. Strict JudgeOutput validation precedes exact ID coverage. |
| 11. Scores.overall and review_candidates | Compute round((2 * grounding + audience_fit + hook + readability + actionability) / 6, 2). Highest overall wins, then highest grounding, then earlier candidate. Judge failure returns the first survivor as editable, with unavailable status and no recommendation. |
| 12. ComparisonResponse and App.submit | Server-side relationship checks bind the selected ID, post and reviews together. Studio adopts the validated selection, displays alternatives and feedback, and keeps the draft editable. A stale or aborted response cannot overwrite a newer session. |
| 13. Optional reviewPost and routes/posts.py, review_post | Editing invalidates prior feedback. Manual review submits the current text as edited-draft to review_candidates, bypassing source analysis and both writers. |

### A possible Day 5 graph

An analysis node could reuse analyze_text and a prompt node could reuse build_prompts. Each provider branch could call its existing public writer with its own prompt and model snapshot. Join both outcomes before analyzing successful drafts. ScoreService.review can evaluate the survivors. Scores.overall and the selection logic currently inside review_candidates supply the deterministic recommendation rule. Evaluation and selection currently share orchestration and would need an explicit boundary if represented as separate nodes.

Candidate state would carry the validated request, profile or fallback status, provider prompts, outcomes keyed by stable candidate ID, sanitized provider failures, diagnostic status, evaluation and recommendation. Give each branch ownership of one outcome key. Merge disjoint keys once, surface conflicting writes and materialize candidates in draft-a, draft-b order. A failed branch contributes a failure value without erasing its sibling. Join only after both branches settle. Preserve the existing zero-survivor errors and Judge-unavailable response.

Pass request correlation into workers via copied context. Keep clients, chains, raw messages and credentials out of graph state. Each writer still owns its clients until acceptance finishes. This is a design boundary for separate approval.
