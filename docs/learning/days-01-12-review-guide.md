# Days 1–12 · PostWave code-reading guide

**DEVELOPMENT PAUSED — DAYS 1–12 LEARNING AND ARCHITECTURE REVIEW**

The goal is to explain a real draft from the first keystroke to a restored revision. Work through one module at a time. Follow links left to right, sketch the values that cross each boundary, then answer the questions without the code open. Keep a notebook of assumptions and unanswered product decisions. No provider calls, schema changes or new features are needed for these exercises.

Use the [architecture diagram](../ARCHITECTURE.md#day-12-application-map) as a map. In the [actual message captures](../development/day-12-batch-2-prompts.json), follow B_achievement throughout. The author built a semantic cache but has no measurements. Priya's result belongs to Priya. In the [Studio walkthrough](../development/day-12-learning-summary.md) follow the PostgreSQL example for saved references.

**Suggested sequence.** A–B explain the application boundary. C–E follow the evidence into the model. F–H follow execution and editing. I–J describe durable data and voice. K–M build retrieval from text and numbers. N connects the parts.

## A. Application architecture and FastAPI

A writing form needs a predictable contract before any expensive work begins. Learn ASGI, route registration, Pydantic validation, request middleware and the difference between a route and a service.

### Read in order

1. [backend/main.py](../../backend/main.py) — lifespan, app.include_router and validation_error
2. [backend/core/logging.py](../../backend/core/logging.py) — RequestContextMiddleware and request_id
3. [backend/schemas/post_request.py](../../backend/schemas/post_request.py) — PostRequest and GenerationInput
4. [backend/routes/posts.py](../../backend/routes/posts.py) — _generation_input, generate_post and generate_post_stream

**Trace.** The middleware assigns a request ID. FastAPI parses the JSON body into GenerationInput. The route extracts the original PostRequest and request options. Graph execution produces the comparison. Response validation checks the result before delivery.

**Decision and limitation.** Thin routes let JSON and streaming share orchestration. A route that called each provider directly would duplicate recovery logic. Validation establishes shape and bounds, not authorship. A schema-valid brief can still be false.

**Practice.** Copy the lock question from the walkthrough. Circle the fields that reach PostRequest. Put the optional retrieval and voice fields beside it. Find the source length bounds and the rule for extra fields.

**Explain aloud.** Where would a short source be rejected? Which layer correlates a request with its logs? Why is the route asynchronous?

## B. Docker, networking and the frontend

A browser and a backend container use different addresses. Learn host ports, service DNS, reverse proxies, health checks, volumes and startup order.

### Read in order

1. [compose.yaml](../../compose.yaml) — services, depends_on, networks and volumes
2. [frontend/vite.config.js](../../frontend/vite.config.js) — server.proxy rewrite
3. [frontend/src/lib/api.js](../../frontend/src/lib/api.js) — streamPost and parseComparison
4. [backend/core/database.py](../../backend/core/database.py) — make_engine and database_lifespan

**Trace.** The browser posts to /api/generate-post/stream at loopback port 5173. Vite removes /api and forwards to backend:8000. FastAPI reaches db on the internal network. The normal Compose dependency chain places migration completion before backend readiness.

**Decision and limitation.** The proxy gives the browser one origin. An exposed database port is unnecessary. Containers can be replaced while named volumes survive. Bind mounts can make code inside a running container differ from its baked image. Local binding does not provide identity checks.

**Practice.** Draw the path for GET /api/knowledge/documents. Annotate each network boundary and mark which files live in the image, source bind mount, model volume and database volume.

**Explain aloud.** Whose localhost is 127.0.0.1 in a container? Which data survives an image rebuild? What does a passing health check leave unknown?

## C. Source-grounded NLP and dynamic prompts

The phrase “haven’t measured latency yet” must survive rewriting. Learn tokens, sentence boundaries, source spans, attribution, uncertainty, intent and prompts with separate instruction and data roles.

### Read in order

1. [backend/services/nlp_service.py](../../backend/services/nlp_service.py) — _surface and analyze_text
2. [backend/services/context_analysis.py](../../backend/services/context_analysis.py) — clauses and analyze_context
3. [backend/schemas/writing_intelligence.py](../../backend/schemas/writing_intelligence.py) — Span and WritingIntelligenceProfile.check_evidence
4. [backend/services/narrative_service.py](../../backend/services/narrative_service.py) — plan and enrich_profile
5. [backend/services/prompt_service.py](../../backend/services/prompt_service.py) — select_context and PromptService.build_prompts

**Trace.** Source offsets point to exact text. Context analysis describes actors and outcomes. The profile checks evidence. Planning offers optional directions. The builder retains the full source and a compact subset of observations. A second angle appears only when the plan supports it.

**Decision and limitation.** Deterministic observations can be inspected and tied back to the source. A model-generated summary could lose a qualification. Rules can miss sarcasm, references across sentences and unusual wording. An omitted annotation does not remove the original sentence.

**Practice.** In B_achievement locate the span for the cache action. Underline the unmeasured result in source. Compare A_learning’s two optional angles and identify the common facts.

**Explain aloud.** Why preserve source when context exists? How do start and end offsets establish provenance? Why can the two prompts be identical?

## D. LangChain messages, models and LCEL

Two providers accept different wire formats. Learn SystemMessage, HumanMessage, AIMessage, a runnable, a context manager and the pipe operator in LangChain Expression Language.

### Read in order

1. [backend/services/prompt_service.py](../../backend/services/prompt_service.py) — DraftPrompt
2. [backend/services/langchain_foundation.py](../../backend/services/langchain_foundation.py) — to_messages, configured_model and local_execution
3. [backend/services/llm_service.py](../../backend/services/llm_service.py) — generate_gemini, generate_groq and _generate_writer
4. [backend/services/model_response.py](../../backend/services/model_response.py) — final_text and token_counts

**Trace.** The writer chain is RunnableLambda(messages_for_writer) | chat | RunnableLambda(accept_response). The first step constructs messages, the second invokes the configured model and the third checks the result. The context manager owns client cleanup. The native Judge takes a separate schema-aware branch.

**Decision and limitation.** A short chain standardizes both writers. Keeping the Judge on its native path preserves its validation and response bounds. Wrapper defaults can change behavior. Synchronous SDK work can outlive a disconnected browser.

**Practice.** Take one B_achievement system/human pair. Mark the input and output types of each pipe stage. Locate the callback registration that closes each provider client.

**Explain aloud.** Which pipe stage spends a provider call? Why are credentials absent from DraftPrompt? Which path validates Judge JSON?

## E. NLP optimization and hybrid-model decisions

Repeated text processing costs time and creates opportunities for inconsistent interpretations. Learn normalization, request-local reuse, measured features and the difference between a signal and an assertion.

### Read in order

1. [backend/services/nlp_service.py](../../backend/services/nlp_service.py) — _surface, key and analyze_text
2. [backend/services/narrative_service.py](../../backend/services/narrative_service.py) — measure and enrich_profile
3. [backend/services/writing_quality.py](../../backend/services/writing_quality.py) — analyze_candidates
4. [backend/services/comparison_service.py](../../backend/services/comparison_service.py) — analyze_writing and render_writing
5. [docs/development/day-05.md](../../docs/development/day-05.md) — December 16 decision

**Trace.** Normalized token keys feed ranking and narrative features while spans refer to the original wording. One profile supplies preference selection, query planning and prompt construction. Refinement is a separate user action and can analyze its original source again.

**Decision and limitation.** Reuse stays within one request. A global text cache could retain private input. Day 5 kept the optional emotion classifier inactive. The writing pilot was inconclusive. Day 11 MiniLM handles similarity, a different responsibility. Neither inferred emotion nor proximity proves a personal experience.

**Practice.** Draw two columns for original text and normalized lookup keys. Follow a repeated technology mention through occurrences and ranking. Mark where the original spelling returns to the prompt.

**Explain aloud.** What does a repeated keyword tell you? What does it leave unresolved? Why can adding a classifier increase cost without improving authenticity?

## F. LangGraph state, nodes, reducers and routing

Two writers finish independently and may fail in different orders. Learn typed state channels, a reducer, fan-out, a join barrier and conditional routing.

### Read in order

1. [backend/workflows/generation/state.py](../../backend/workflows/generation/state.py) — GenerationState, PreparedPrompts and merge_outcomes
2. [backend/workflows/generation/graph.py](../../backend/workflows/generation/graph.py) — _build_graph and run_generation
3. [backend/workflows/generation/nodes.py](../../backend/workflows/generation/nodes.py) — prepare, _write, route_after_writers and final_response
4. [backend/services/comparison_service.py](../../backend/services/comparison_service.py) — finish_generation and review_candidates
5. [backend/schemas/score_response.py](../../backend/schemas/score_response.py) — Scores.overall and ComparisonResponse

**Trace.** prepare returns two prompts and optional context. Each writer updates a distinct candidate ID. The reducer rejects duplicate outcomes and restores fixed candidate order. joined waits for both branches. Routing chooses compare, single or failed. A usable draft can survive Judge failure.

**Decision and limitation.** Parallel execution avoids waiting for one writer before starting the next. The join still waits for the slower branch. A separate retrieval node would add coordination without independent work here. Overall score counts grounding twice and four other dimensions once, divided by six. Grounding then stable order resolve ties.

**Practice.** Write draft-b first and draft-a second on paper. Reduce both updates. Repeat with one timeout and then with two failures. Count how many candidates the Judge receives in each route.

**Explain aloud.** Why is last-write-wins unsafe here? What prevents the fastest writer from winning automatically? When is the Judge skipped?

## G. Refinement and human-controlled editing

An author may have edited the generated draft before asking for a shorter version. Learn immutable editor snapshots, targeted intentions, preview ownership and stale-response guards.

### Read in order

1. [frontend/src/App.jsx](../../frontend/src/App.jsx) — generation, editor version and selectedId
2. [frontend/src/components/RefineDraft.jsx](../../frontend/src/components/RefineDraft.jsx) — start, matches and close
3. [backend/routes/posts.py](../../backend/routes/posts.py) — refine
4. [backend/workflows/refinement.py](../../backend/workflows/refinement.py) — RefinementRequest, prepare, route and write
5. [backend/services/refinement_prompt.py](../../backend/services/refinement_prompt.py) — build_refinement_prompt

**Trace.** The ticket records the editor, original brief, candidate and intention. The route resolves applicable references and voice. The graph analyzes and edits the current text with the selected writer. A preview can be accepted or discarded. An intervening edit invalidates the old ticket.

**Decision and limitation.** One explicit edit preserves human control. An automatic rewrite loop would spend extra calls and could undo manual edits. Cancelling a wait does not necessarily stop a running provider. Existing review feedback applies only to matching text and source.

**Practice.** Trace “Make it more concise” from the button to DIRECTIONS. Mark the fields that stay fixed when the user adds a sentence. Identify which callback actually changes the draft.

**Explain aloud.** Why send both source and editor? What happens to a late preview? Why is manual review a separate action?

## H. SSE progress and checkpointing

The author wants to know what is running and whether stopping is safe. Learn a streamed HTTP body, framed events, correlation IDs, sequence numbers and resumable graph state.

### Read in order

1. [backend/routes/posts.py](../../backend/routes/posts.py) — GenerationStreamResponse and generate_post_stream
2. [backend/workflows/generation/graph.py](../../backend/workflows/generation/graph.py) — stream_generation
3. [backend/workflows/generation/events.py](../../backend/workflows/generation/events.py) — Envelope, RetrievalCompleted and Completed
4. [frontend/src/lib/api.js](../../frontend/src/lib/api.js) — advance and streamPost
5. [backend/examples/day08_approval.py](../../backend/examples/day08_approval.py) — approval, build_graph and main

**Trace.** The route yields data frames ending in a blank line. The browser buffers arbitrary byte chunks and validates ID, sequence and allowed transitions. Only terminal success carries the comparison. The separate approval example uses interrupt, InMemorySaver, a thread identifier and Command to resume.

**Decision and limitation.** POST streaming carries the brief in the body. SSE shows progress without durable checkpoints. The approval example can resume only while its in-memory state survives. A production reconnect cannot recover an unfinished generation from the progress feed.

**Practice.** Write out the two retrieval frames between preparation events. Split one frame across two reads. Identify what pending contains. Then trace the separate approval example when the decision is reject.

**Explain aloud.** What is the difference between a request ID and a checkpoint thread ID? Why does sequence matter? Can Stop waiting undo a provider call?

## I. PostgreSQL, SQLAlchemy, Alembic and revisions

A saved draft must survive refreshes and two tabs must not silently overwrite one another. Learn engine, pool, session, transaction, row identity, JSONB, schema migration and optimistic concurrency.

### Read in order

1. [frontend/src/lib/useDraftStorage.js](../../frontend/src/lib/useDraftStorage.js) — adopt and save
2. [backend/routes/drafts.py](../../backend/routes/drafts.py) — create, change and restore
3. [backend/services/drafts.py](../../backend/services/drafts.py) — transaction, create, detail, change and restore
4. [backend/repositories/drafts.py](../../backend/repositories/drafts.py) — insert_once, conditional_update and add_revision
5. [backend/models/draft.py](../../backend/models/draft.py) — Draft, DraftCandidate, DraftReview and DraftRevision
6. [backend/migrations/versions/0001_initial_drafts.py](../../backend/migrations/versions/0001_initial_drafts.py) — upgrade

**Trace.** A new save includes a creation key. The service groups candidate, review and initial revision writes in one transaction. Later edits supply expected_version. Restore adds a new revision. The comparison metadata belongs to the generation. Alembic 0002 adds Brand DNA and 0003 adds the knowledge schema.

**Decision and limitation.** JSONB accommodates optional historical metadata without another migration. Relational tables preserve candidate and revision relationships. A version conflict needs a human choice. The database cannot automatically merge competing prose. Version numbers and revision numbers have different jobs.

**Practice.** Sketch the rows for first save, a text edit and restoring revision 1. Mark where the selected slot, generation brief and comparison references live. Trace a second tab still carrying version 1.

**Explain aloud.** Why is a session factory passed instead of sharing an open session? Which update checks expected_version? Why does restore append a revision?

## J. Brand DNA and preference resolution

A recurring preference for storytelling should not override a practical assignment or create a first-person success story. Learn explicit settings, approved suggestions, request overrides and applicability.

### Read in order

1. [backend/services/writing_style.py](../../backend/services/writing_style.py) — analyze_samples
2. [backend/services/brand_dna.py](../../backend/services/brand_dna.py) — project_suggestions, accept and resolve
3. [backend/services/brand_profiles.py](../../backend/services/brand_profiles.py) — retrieve and save
4. [backend/services/writing_context.py](../../backend/services/writing_context.py) — generation_style and select_style
5. [backend/schemas/brand_dna.py](../../backend/schemas/brand_dna.py) — AppliedStyle

**Trace.** Sample measurements can propose preferences. The author approves or edits them. The saved profile supplies eligible voice settings. Explicit Studio choices mask conflicts. Source analysis removes unsuitable personal or narrative cues. The generation stores the applied style version for later refinement.

**Decision and limitation.** Applying a small voice snapshot avoids forwarding a whole profile or sample library. Recommendations can oversimplify voice. Historical refinement checks that the original profile is still applicable instead of silently adopting a newer tone.

**Practice.** Compare the direct tone and technical detail in B_achievement with the explicit Practical requirement. Trace the rule that removes story guidance where the source has no asserted personal experience.

**Explain aloud.** Which fields influence voice? Which can establish an achievement? Why might a stored preference be omitted?

## K. Document extraction and chunking

A long PDF cannot be passed intact to a small embedding model. Learn bounded ingestion, Unicode normalization, heading structure, source offsets, overlap and token-aware chunk boundaries.

### Read in order

1. [backend/routes/knowledge.py](../../backend/routes/knowledge.py) — upload and search routes
2. [backend/services/document_loader.py](../../backend/services/document_loader.py) — load_file, load_note, _normalize and _pdf
3. [backend/services/pdf_worker.py](../../backend/services/pdf_worker.py) — isolated PDF extraction
4. [backend/services/document_chunker.py](../../backend/services/document_chunker.py) — ChunkSettings, _cuts, _windows and chunk_document
5. [backend/services/knowledge.py](../../backend/services/knowledge.py) — index_document

**Trace.** Authorized bytes become normalized text with page or heading boundaries. The chunker targets 192 WordPieces with up to 32 overlap. It records offsets and content hashes. Indexing embeds small batches before committing a document and its ordered chunks together.

**Decision and limitation.** Structure-aware chunks keep more context than arbitrary character cuts. Boundaries can still split long thoughts. Overlap can produce nearly identical matches. Scanned PDFs need OCR outside this pipeline. Raw file identity and normalized passage identity answer different questions.

**Practice.** Follow the FastAPI Markdown example in backend/examples/knowledge_demo.py from the heading hierarchy to its body. Draw two adjacent windows and shade the repeated region. Locate the code that computes start and end offsets.

**Explain aloud.** Why measure pieces rather than characters? What could go wrong if headings were prepended to every stored passage? Why embed before the write transaction?

## L. MiniLM, ONNX Runtime and vector mathematics

A question and a useful note can share meaning while using different words. Learn WordPiece tokenization, attention masks, mean pooling, vector norms and cosine similarity.

### Read in order

1. [backend/services/minilm_assets.py](../../backend/services/minilm_assets.py) — REVISION, FILES and verify
2. [backend/services/embeddings.py](../../backend/services/embeddings.py) — _tokenizer_once, _session_once, _inputs, _pool and embed_batch
3. [backend/services/knowledge.py](../../backend/services/knowledge.py) — _vectors
4. [backend/models/knowledge.py](../../backend/models/knowledge.py) — Vector384

**Trace.** The tokenizer adds boundary tokens. A sequence has room for 256 positions including them. The CPU model returns a 384-number representation per position. The mask removes padding from the mean. Dividing each mean by its Euclidean length makes it a unit vector. The process reuses the tokenizer and runtime under a lock.

**Decision and limitation.** For a vector x, its length is the square root of the sum of squared coordinates. Cosine similarity is the dot product divided by both lengths. For unit vectors the denominator is one. Local inference avoids sending search queries to a hosted embedding service. CPU serialization can queue work and the English-focused model can miss nuance.

**Practice.** Read _pool in order. For a batch of two passages padded to 12 positions, draw the hidden tensor as 2 × 12 × 384, mark padded positions and derive the 2 × 384 output. Locate the finite and nonzero norm checks.

**Explain aloud.** Why exclude padding? What changes when the same unit vector is compared with itself? Why must the embedding revision match even if both vectors have 384 numbers?

## M. pgvector and semantic retrieval

The closest note can be irrelevant. Learn document scope, compatible vector spaces, exact distance ordering, top-k, thresholds and duplicate suppression.

### Read in order

1. [backend/models/knowledge.py](../../backend/models/knowledge.py) — documents and chunks
2. [backend/migrations/versions/0003_knowledge.py](../../backend/migrations/versions/0003_knowledge.py) — upgrade
3. [backend/services/knowledge.py](../../backend/services/knowledge.py) — SEARCH, search and search_candidates
4. [backend/services/knowledge_context.py](../../backend/services/knowledge_context.py) — build_query, _overlaps and pack

**Trace.** The query preserves whole source statements within the character and token limits. A metadata preflight closes before embedding. SQL filters document IDs and model contract. The operator <=> returns cosine distance. One minus that distance gives similarity. Document UUID and ordinal break equal distances. Six candidates enter the selector.

**Decision and limitation.** Exact search avoids an approximate index in this bounded workspace. It still scans compatible rows. Standalone search is strict on incompatible revisions. Generation can filter stale ones. At most three strong results survive. If none reaches 0.40, only the best can qualify at 0.30. Either cutoff can be wrong.

**Practice.** Use the lock example in the Day 12 walkthrough. Convert 0.31584 similarity to 0.68416 distance. Compare its outcome with the FastAPI case where a stronger result exists. Identify why the weaker transaction result is excluded there.

**Explain aloud.** Why does six retrieved not mean six supplied? What happens with an empty ID list? Can semantic similarity resolve a contradiction?

## N. Context-aware RAG, historical evidence and grounding

Writers need background while preserving the author’s account. Later edits need the same evidence even when the library changes. Learn evidence authority, context budgets, indirect injection, provenance, integrity and deletion.

### Read in order

1. [backend/workflows/generation/nodes.py](../../backend/workflows/generation/nodes.py) — prepare and final_response
2. [backend/services/knowledge_context.py](../../backend/services/knowledge_context.py) — retrieve_snapshot, serialize_evidence and KnowledgeSnapshot
3. [backend/services/prompt_service.py](../../backend/services/prompt_service.py) — REFERENCE_RULES and build_prompts
4. [backend/services/score_service.py](../../backend/services/score_service.py) — ScoreService.review
5. [backend/services/historical_knowledge.py](../../backend/services/historical_knowledge.py) — seal_snapshot, verify, stored and resolve
6. [frontend/src/components/studio/StudioKnowledge.jsx](../../frontend/src/components/studio/StudioKnowledge.jsx) — KnowledgeControl and DraftSources

**Trace.** One preparation creates a bounded evidence string for both writers and the Judge. Personal claims remain grounded in source. The terminal response carries references. Saving verifies the receipt and stores hashes, locations and settings. Reopening uses exact IDs. Refinement and manual review revalidate the original rows before authorized reuse.

**Decision and limitation.** The 576-piece and 3,000-character limits include the serialized reference fields. The application stores bookmarks rather than duplicate passage bodies. Missing or changed evidence blocks the whole set. Structured fields reduce injection risk but cannot ensure obedience. Process-local receipts can expire on restart. Historical prose may outlive a document.

**Practice.** Trace Priya’s 42% claim in B_achievement and the hostile heading in F_injection. Identify what belongs in source, what belongs in K1 and what belongs in the trusted instructions. Draw the effect of deleting K1 before a later review.

**Explain aloud.** Which information leaves the machine? Why verify both a receipt and a content hash? Which actions run a semantic search? What should an author do with an unsaved draft after a signing-key restart?

## Finish the review

Redraw the application map from memory. Follow one normal generation, one unavailable retrieval and one historical edit. Mark every external call, session boundary and decision that still belongs to the author. Bring those notes to the [review register](../development/day-12.md#review-register). Feature development remains paused until the review is complete and explicitly approved.
