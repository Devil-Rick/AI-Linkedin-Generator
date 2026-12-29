# Day 11 learning notes

Imagine keeping a shelf of technical notebooks. You remember the problem and want the words you used when you solved it. PostWave takes an authorized source, locates meaningful passages, represents their topics numerically and returns the original text when a question points in a similar direction.

Read the early examples as a progression. Batch 1 explains extraction and normalized offsets. Batch 2 establishes structure and uses an early estimate. Batch 3 replaces that estimate with real WordPiece counts and explains the encoder math. Batch 4 follows the SQL from a document to a ranked passage. [Batch 5](#batch-5--from-a-browser-action-to-source-evidence) connects those operations to the local workspace. The final target is 192 content tokens with up to 32 shared tokens and a maximum of 256 including special markers.

## Batch 0 · Finding evidence for a post

Imagine looking for a notebook entry about database contention. You remember the outcome but wrote “lock waits”. Keyword search can miss that wording. Semantic search compares representations of meaning. It can also mistake a similar topic for the right evidence, so every result needs a readable passage and a source.

This batch added the [architecture proposal](day-11.md) and this lesson. The Knowledge page is still a placeholder. Retrieval-augmented generation (RAG) would give selected passages to a writer as evidence. Day 11 ends at a standalone search preview. Generation and refinement remain independent.

### Follow one synthetic note

Suppose a user deliberately supplies staging.txt containing these two paragraphs with LF line endings and no final newline.

```text
I moved the request outside the transaction.

Lock waits fell in staging.
```

For UTF-8 plain text the expected extracted text is identical. A loader validates and opens the input. An extractor produces readable text and page or heading references. Preserve “in staging” because dropping it could turn a limited observation into a production claim. A PDF’s extracted character positions cannot generally locate the original bytes.

Keep this entire note as chunk 0, spanning [0, 73) in normalized Unicode characters. The second paragraph starts at 46. The end offset is excluded. Store the document ID, title, chunk ID, ordinal, offsets and digest alongside the passage. Hashing the original bytes detects an identical re-upload even when renamed. A paraphrase has a different hash.

For a longer note, imagine six sentence fragments A B C D E F and a teaching limit of four fragments. Without overlap the chunks are [A B C D] and [E F]. With one shared fragment they become [A B C D] and [D E F]. D can supply missing context, but also duplicates evidence. Prefer natural sections and reserve overlap for forced splits. Fixed characters are cheap but can break identifiers and cannot guarantee a token budget. Recursively try paragraphs, sentences and finally tokenizer boundaries.

### From words to numbers

A tokenizer breaks text into model vocabulary pieces. An identifier may take several pieces. The existing NLP service’s word spans cannot certify MiniLM’s 256-token limit. Count the exact encoded sequence including special tokens before inference. A target of 180–220 content tokens leaves room to finish a thought. Recheck every final chunk.

A transformer encoder lets each piece use context from the others. For example “lock” near “transaction” carries a different sense from “lock” near “door”. MiniLM returns contextual features. For token-level output, average the vectors of positions marked present by the attention mask, excluding padding. This pooling produces one 384-coordinate vector per passage. Divide by its length to get a unit vector. Reject zero length, non-finite values and incorrect shapes.

For a hand calculation, imagine a query (1, 0), a passage (3, 4) and another (0, 2). Normalizing gives (1, 0), (0.6, 0.8) and (0, 1). Their dot products with the query are 0.6 and 0. Cosine distance is one minus similarity, so the first passage ranks closer. These are illustrative two-dimensional numbers. A score of 0.6 does not mean a 60% chance of truth.

Load verified local weights and tokenizer once per backend process. Use a bounded CPU worker so other requests can proceed. Share the same revision, pooling and normalization between query and document. Two models with 384 coordinates can assign completely different meanings to those coordinates.

### Existing implementation walkthrough

From `backend/core/database.py` today, with intervening lifecycle code omitted.

```python
def make_engine():
    return create_engine(
        database_url(), pool_size=3, max_overflow=2, pool_pre_ping=True,
        hide_parameters=True, connect_args={"connect_timeout": 5},
    )

def get_session(request: Request) -> Iterator[Session]:
    with request.app.state.sessions() as session:
        yield session
```

1. `make_engine` defines the factory called at application startup.
2. `create_engine` builds the SQLAlchemy connection manager.
3. The URL selects PostgreSQL. The pool keeps up to three connections, permits two additional checkouts and checks connection health on checkout.
4. Parameter hiding limits disclosure in SQLAlchemy diagnostics. The five-second timeout applies to connecting. Application logs still need independent privacy controls.
5. `get_session` is a request dependency. It looks up the session factory on the running app.
6. The context manager creates a session and closes it on exit. A session may acquire a connection when SQL first runs.
7. `yield` lends the session to the handler. It does not commit changes. End the duplicate lookup transaction before CPU work or a handful of uploads could occupy the pool.

Proposed ingestion flow starts with a local permission check → bounded input → digest lookup → release database resources → extract → split → embed → atomically commit document and chunks. A duplicate race is settled by the unique digest. A failed insert rolls back everything. Deleting the parent cascades to its chunks and vectors. Protected backups have a separate lifetime.

### How a search would run

Ask “How did we reduce database contention?” Encode the query locally, select eligible documents, rank passages and display text with source references. This is illustrative SQL for the proposed schema, with optional document filtering omitted.

```sql
SELECT c.document_id, d.title, c.ordinal, c.text,
       1 - (c.embedding <=> CAST(:query AS vector(384))) AS similarity
FROM knowledge_chunks AS c
JOIN knowledge_documents AS d ON d.id = c.document_id
WHERE d.status = 'ready' AND d.embedding_contract = :contract
ORDER BY c.embedding <=> CAST(:query AS vector(384)), c.document_id, c.ordinal
LIMIT :k;
```

The join recovers provenance. The filter excludes incompatible representations. pgvector’s cosine distance operator sorts closest first, with stable tie breakers. Limit the requested count to 1–10. Exact search evaluates every eligible vector. HNSW traverses a graph from coarse layers to nearby points, costing memory and build time. IVFFlat groups vectors around learned centers and probes selected groups. Both can miss neighbors. Measure exact latency and recall before considering either.

For the first evaluation, label staging.txt chunk 0 as the intended evidence and add an unrelated note about onboarding. Record the returned order, scores, source offsets and whether the intended passage appears in the first k results. Inspect repeated overlap and unrelated queries too. A nearest result can still be irrelevant. No extraction, model inference or database search ran in Batch 0. Replace expectations with measured examples as those batches land.

### Understanding questions

1. What claim becomes unsafe if a split removes “in staging”?
2. Why could two 384-dimensional embeddings be incompatible?
3. Why should a duplicate lookup finish before embedding starts, and what protects against two simultaneous uploads?

## Batch 1 · Reading a source without changing its claim

Think of a librarian copying a report. Removing “No” from “No production claim” reverses the meaning. Skipping a blank page moves a citation from page 3 to page 2. A useful document loader must preserve both the words and their location.

A loader takes an authorized stream or pasted note and returns a common record. An extractor finds text inside a format. A PDF can contain instructions for placing letters on a page, or just a photograph of a page. pypdf reads available text. OCR would guess characters from pixels and introduces separate accuracy and resource concerns. A blank layer does not prove a scan.

### Actual synthetic examples

These are normalized strings from the offline demonstration. JSON escapes make spaces and newlines visible. See the [complete digests, source offsets and commands](day-11.md#recorded-synthetic-output).

````json
{
  "staging.txt": "Moved I/O outside the transaction.\nStaging: 12% fewer waits ✓",
  "guide.md": "# Runbook\n\n- Keep job_id.\n\n## Retry\n\n```python\n# internal\n    retry(job_id)\n```\n",
  "report.pdf": "Pilot in May\n\n\n\nNo production claim",
  "Rollout": "I led the rollout in May.\nResults may not generalize."
}
````

The TXT input started with a byte order mark and used Windows CRLF. The note used a lone carriage return. Both now use LF. Markdown stayed byte-for-byte identical. The comment inside the code fence did not create a third section. The PDF worker extracted three strings, “Pilot in May”, an empty string and “No production claim”. Two newlines between each pair account for the four consecutive line feeds. Only page 2 raised a warning. Its zero-length span keeps the following page numbered 3.

### Follow the implementation

In backend/services/document_loader.py, load_file sanitizes the filename and checks its extension and optional declared media type. Renaming a PDF to notes.txt cannot turn its bytes into reliable text. The loader checks the signature and rejects invalid UTF-8 or forbidden controls. A stream is read incrementally so even a missing length header cannot bypass its byte budget.

```python
data = bytearray()
while part := stream.read(min(65536, MAX_BYTES + 1 - len(data))):
    data.extend(part)
    if len(data) > MAX_BYTES:
        raise DocumentError("Upload a file of at most 5 MiB.")
return bytes(data)
```

1. Start an expandable buffer.
2. Read up to 64 KiB or the remaining allowance plus one byte. The assignment expression saves the bytes and stops on empty input.
3. Append each read, including short reads.
4. Check the accumulated length. One extra byte distinguishes exactly full from oversized.
5. Raise a fixed message without the filename or contents.
6. Freeze the bytes for the parser and digest.

Unicode assigns code points to characters. UTF-8 is a way to store those points as bytes. The check mark takes three bytes but one Python string position. Decoding strictly keeps corrupt identifiers from being silently replaced. load_note starts with Unicode, validates the title and length, then encodes UTF-8 for raw identity.

```python
return text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
```

After checking length and controls, remove only a leading BOM, convert paired line endings first, then convert remaining carriage returns. Reversing the two replacements would double Windows line breaks. Keep indentation, repeated spaces, uncertainty and negations. Future offsets address this normalized string. They cannot be interpreted as file bytes or PDF coordinates.

In backend/services/pdf_worker.py the child sets resource limits before loading the parser. The parent sends bytes through stdin, disables stderr output and enforces a deadline. The child checks encryption and page count before this loop.

```python
for page in reader.pages:
    text = page.extract_text()
    remaining -= len(text) + (2 if pages else 0)
    if remaining < 0:
        return 4
    pages.append(text)
```

1. Visit pages in source order.
2. Extract a single text layer under process limits. The parser can expand compressed data here.
3. Subtract the page length plus two separator characters after the first page.
4. Detect budget exhaustion before proceeding to another page.
5. Exit with a fixed code that the parent maps to a safe error.
6. Preserve even empty strings so page indices stay stable.

The parent’s _document function normalizes each page and records start and end positions before adding separator space. _sections tracks Markdown fences and records heading spans. These are source boundaries. Splitting for a model comes later.

```python
byte_count=len(raw), raw_sha256=hashlib.sha256(raw).hexdigest(),
normalized_sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
```

The first line measures the input and computes a 64-digit hexadecimal SHA-256 fingerprint. The second hashes the normalized text encoded consistently. Identical files under different names share a raw digest. Changing only CRLF to LF can change the first digest while keeping the second. Hashes provide identity, not secrecy or proof of authorship. Treat them as private metadata.

The immutable ExtractedDocument in backend/schemas/knowledge.py carries text, source, title, filename if supplied, extractor, boundaries, digests, byte count and warnings. Standard library parsing plus one PDF dependency keeps this record independent of databases and model libraries. It is returned in memory. Later ingestion can split, embed and store the passages. Only a separately approved writing workflow could use retrieved evidence.

### Understanding questions

1. Why does the blank second page need a boundary even though there is nothing to quote?
2. Which digest changes when the same note is saved with different line endings?
3. Why do we need a memory cap when the uploaded file already has a size limit?

## Batch 2 · Keeping evidence in context

Imagine searching a project diary for a rollout outcome. Returning the entire diary buries the answer. Returning “data loss” without the preceding “No” reverses the claim. A useful passage is small enough to focus on one topic and large enough to keep its qualifications. RAG later uses retrieval to select evidence for a writer. This batch stops at creating those passages.

### Read a real example

In the [offline demonstration](day-11.md#actual-offline-demonstration), the Locks note starts with “We cut lock time. No data loss.” With overlap disabled, the next passage begins “We kept logs.” With four shared units, the next passage starts “No data loss. We kept logs.” The repeated source interval [18,32) covers 14 characters including a trailing space. The complete note grows from two passages to three. That extra context costs storage and may make neighboring results repetitive.

A fixed-size splitter cuts wherever its ruler ends. A recursive splitter tries a paragraph first and descends into sentences and smaller pieces only as needed. PostWave uses ranked positions to get similar behavior while retaining original indices. A PDF page remains a hard boundary. A Markdown heading gives structure even if the heading itself lies outside a later passage. For example, api.md passage 1 retains API → Retry as metadata. The line “# private” is inside a code fence and stays code. A later search could filter by document or page without inserting either label into the evidence.

### Count before choosing boundaries

A character is a text position in Python. A word is a language unit. A model tokenizer may encode one word as several pieces. The context window counts the model’s pieces, including special markers. MiniLM allows 256. The provisional counter in backend/services/document_chunker.py is independent of the NLP tokenizer.

```python
_UNIT = re.compile(r"\w{1,5}|[^\w\s]")
```

The first alternative groups one to five word characters. The second counts an individual symbol or punctuation mark. Whitespace stays in the text but adds no estimated units. “staging” takes two estimated units. Only the approved model tokenizer can establish the real count. A shorter target leaves room for differences but provides no guarantee.

### Walk through the code

The flow is ExtractedDocument → source regions → ranked cut positions → windows → exact slices → immutable DocumentChunk records. No execution or rendering occurs.

```python
level = len(marker[1])
while hierarchy and hierarchy[-1][0] >= level:
    hierarchy.pop()
hierarchy.append((level, boundary.heading))
```

1. Count the opening hash marks at a loader-confirmed heading.
2. Check the most recent heading against the new depth.
3. Remove siblings and deeper branches until only ancestors remain.
4. Add the current heading. A new level-two heading replaces Retry while keeping API.

_cuts records possible start offsets and priorities. _fences marks code ranges. A negative rank protects the inside of a fitting block. A blank line outranks an ordinary sentence break. When the remaining region exceeds the estimated budget, _windows uses this line.

```python
end = max(range(fresh + 1, limit + 1), key=lambda i: (ranks[i], i))
```

1. fresh is the first unseen unit. Starting at fresh + 1 requires new material.
2. limit is the smaller of the region end and the current start plus the target.
3. The lambda returns a pair for each possible end. Python compares priority first and then position. The latest equally good break wins deterministically.

```python
minimum_rank = max(1, ranks[fresh])
while start < fresh and start != 0 and ranks[start] < minimum_rank:
    start += 1
```

1. Require a suitable start for the shared text. A sentence end calls for a sentence-quality start.
2. Check whether the tentative start falls inside a weaker unit.
3. Move forward until a suitable boundary appears or no overlap remains. A three-unit allowance cannot repeat all of “No data loss.” so the regression case skips that overlap.

```python
start, end = left + begin, left + stop
text = document.text[start:end]
digest = _digest(text)
```

1. Add the page or section start to both local positions.
2. Slice normalized text directly. The first position is included and the last is excluded. The blank PDF page contributes separators but no fabricated passage.
3. Compute a SHA-256 content fingerprint. Two occurrences of the same text share this digest. Their separate source locations produce different chunk IDs.

The strategy ID structure-v1:word5-v1:192:32 identifies the algorithm, estimator, target and overlap. Changing the settings can move boundaries and changes identities even for an unchanged first passage. Re-index from the source under the new settings and replace the old set together after successful validation. Database replacement is future work.

### Understanding questions

1. Why might a four-unit overlap preserve a claim better than a three-unit overlap?
2. Why should equal content hashes on pages 1 and 3 still yield two chunk IDs?
3. What must Batch 3 check before passing a 192-unit estimate to MiniLM?

## Batch 3 · Before acquisition

Think of a translator and a dictionary. The runtime runs the translator, the model contains learned parameters and the tokenizer maps text to the numbered vocabulary the model expects. A different dictionary could produce valid numbers with the wrong meanings. Pinning all three makes the translation reproducible.

A wheel is a packaged Python distribution. The proposed three direct dependencies bring seven new indirect dependencies and reuse eight installed ones. Compressed download bytes differ from extracted disk usage and from memory while processing. A matching wheel tag establishes platform compatibility at the packaging level. Only a later offline import and real inference can verify execution.

The [approval inventory](day-11.md#batch-3--acquisition-checkpoint-only) records the exact inputs and resource gates. A revision names a snapshot. A file digest checks its bytes. The repository reports different digest formats for the large model and the smaller files, so the verifier must use the matching method for each.

After approval, compare token IDs and masks for a short and a longer sentence. Padding fills the shorter row. The mask tells pooling which positions to exclude. Inspect whether the graph already combines token rows before averaging. Real tensors, code walkthrough, timings and similarity examples await acquisition.

### Understanding questions

1. Why must the tokenizer come from the same snapshot as the weights?
2. Why can a 44 MB wheel download require substantially more disk and memory?
3. Why inspect the graph output before implementing mean pooling?

## Batch 3 · From a question to a ranked passage

Imagine searching your notebook for “How can I execute multiple network requests concurrently?” Your entry says “I used asyncio.gather to run independent HTTP calls in parallel.” An exact keyword search can miss the connection between “concurrently” and “in parallel”. A semantic search can connect them. If the entry were wrong about what the program did, it could still rank first. Check the source before making a claim.

### An embedding is a list of coordinates

A sparse keyword representation might allocate one position per vocabulary entry and leave almost every position zero. MiniLM instead produces 384 dense coordinates. Meaning is distributed across their pattern. There is no designated “database” coordinate. Imagine two arrows on a map. We compare their directions to see whether the texts point toward similar topics.

The synthetic notebook in backend/examples/minilm_demo.py has seven entries. A describes asynchronous API calls, B PostgreSQL rollback, C local Docker Compose, D parallel LangGraph branches, E temporary LLM provider failures, F a leadership lesson and G rose gardening. The processing path is authorized note → normalized text → source passage → token IDs → contextual vectors → pooled, normalized vector → comparison to the query. No text generation is involved.

### Tokenization and context windows

Think of a dictionary with numbered entries. WordPiece can split unfamiliar words into several pieces. The numbers identify vocabulary entries. Their numerical distance carries no semantic meaning. In backend/services/embeddings.py the tokenizer is created from the verified local file.

```python
tokenizer = Tokenizer.from_file(str(ROOT / "tokenizer.json"))
tokenizer.no_truncation()
tokenizer.no_padding()
```

1. Load the pinned vocabulary, normalization rules and special-token processor from disk.
2. Disable the serialized 128-token cutoff. Otherwise a long input could lose its ending before we count it.
3. Remove fixed padding to 128 positions. Later we pad only the rows that need it.

The actual network query above produced these IDs.

```text
[101, 2129, 2064, 1045, 15389, 3674, 2897, 11186, 15442, 1029, 102]
```

101 opens the sequence and 102 ends it. The 11 positions already include these two markers. MiniLM’s sentence configuration limits the total to 256 even though the underlying encoder supports 512 positions. Document headings remain separate metadata. A default full passage uses 192 content pieces plus two markers. A query longer than the limit is rejected so the user can shorten it explicitly.

In backend/services/document_chunker.py the relevant lines are shown separately from their surrounding loops.

```python
offsets = encode(text, special=False).offsets
overlap = len(encode(text[cuts[start]:cuts[fresh]], special=False).ids)
size = len(encode(text[cuts[start]:cuts[end]]).ids) - 2
```

1. Get actual WordPiece spans without artificial start and end markers. Candidate cuts still use the source paragraph, sentence and fence rules.
2. Measure the repeated slice independently. If it exceeds the overlap allowance, start at fresh content.
3. Encode the final source slice again and subtract the two special tokens for its stored content count. A piece formerly inside a word may be encoded differently when it becomes the first piece. Shrink an oversized slice or fail explicitly. The model boundary independently checks the complete input.

### Batches, padding and attention masks

Suppose two readers share a worksheet with four boxes per line. The shorter line needs an unused box. Here are the actual arrays for “network” and “network requests”.

```text
input_ids       [[101, 2897,   102,   0],
                 [101, 2897, 11186, 102]]
attention_mask  [[1, 1, 1, 0],
                 [1, 1, 1, 1]]
token_type_ids  [[0, 0, 0, 0],
                 [0, 0, 0, 0]]
```

The mask distinguishes a real position from padding. Type IDs are zero because each row is a single text. The two examples are independent, even though the model processes them together.

```python
rows = [encode(text) for text in texts]
width = max(len(row.ids) for row in rows)
```

The first line encodes each input in caller order. The second chooses the longest row. After validation, row.pad(width, pad_id=0) appends padding and updates the mask. NumPy converts the three rectangular arrays to int64 tensors. A tensor is a numerical array with a shape. Here [2,4] means two examples and four positions.

### What MiniLM and ONNX Runtime do

Read “request” next to “HTTP” and then next to “vacation”. Surrounding words help you interpret it. A transformer encoder uses attention to combine information from other positions. This MiniLM has six encoder layers and twelve attention heads per layer. Each position ends up with 384 contextual features.

ONNX stores a computation graph and learned weights. ONNX Runtime executes it on the CPU. Inference applies the fixed weights to new text. Training would adjust those weights. PostWave only performs inference.

```python
hidden, = _session_once().run(["last_hidden_state"], inputs)
return _pool(hidden, inputs["attention_mask"])
```

1. Request the graph’s sole output. The trailing comma unpacks a one-item result list. For our two rows the [2,4] inputs produce [2,4,384] float32 features. The network query alone produces [1,11,384].
2. Pass the features and mask to pooling. Since the graph still has a position axis, it has not produced one sentence vector per row.

### Mean pooling and L2 normalization

Suppose three valid positions have two-dimensional vectors (1,0), (2,0) and (0,4). Ignore the padded position. Their sum is (3,4), and their mean is (1,4/3). Its Euclidean length is √(1² + (4/3)²) = 5/3. Dividing by that length gives (0.6,0.8), a unit vector.

```python
weights = mask[:, :, None].astype(np.float32)
with np.errstate(over="raise", divide="raise", invalid="raise"):
    means = (hidden * weights).sum(axis=1) / weights.sum(axis=1)
    norms = np.linalg.norm(means, axis=1, keepdims=True)
    if not np.isfinite(norms).all() or (norms <= 0).any():
        raise EmbeddingError("Invalid embedding norm.")
    vectors = means / norms
```

1. Add a final axis to make the mask [2,4,1]. Broadcasting applies each weight to all 384 features at its position.
2. Treat invalid arithmetic as an error.
3. Multiply padding by zero. Sum across positions and divide by the number of present positions, including CLS and SEP. The result is [2,384].
4. Compute each row’s length, keeping shape [2,1] for division.
5. Reject non-finite or zero lengths because they cannot define a reliable direction.
6. Raise a fixed message without the source text.
7. Divide each row by its length. The result stays [2,384]. Validate numerical values and unit length before returning.

### Cosine similarity in PostWave

The actual first six coordinates of each 384-dimensional vector were as follows.

```text
query  [ 0.00440931, -0.03499031, -0.02881898, 0.00196375, -0.12512030, -0.06859145]
A      [-0.14073765,  0.01464793, -0.10663182, 0.09608244, -0.09059151, -0.14699750]
norms  query 0.99999994    A 1.00000000
```

The demo uses all 384 values in each row.

```python
dots = docs @ vector
cosine = dots / (np.linalg.norm(docs, axis=1) * np.linalg.norm(vector))
```

The first line multiplies matching coordinates and sums them. A [7,384] matrix times a [384] vector gives seven dot products. The second divides each dot product by both lengths. For unit vectors the denominator is one. Across the four example questions the largest observed difference was about 0.00000006 from floating-point rounding.

| Rank for the network question | Passage | Similarity |
| ---: | --- | ---: |
| 1 | A · asynchronous HTTP | 0.51477 |
| 2 | D · parallel workflow branches | 0.23913 |
| 3 | C · Docker Compose | 0.19038 |
| 4 | E · provider failures | 0.13219 |
| 5 | F · leadership | 0.07590 |
| 6 | G · gardening | 0.04906 |
| 7 | B · transactions | 0.01866 |

“How do I undo database changes before commit?” ranked B first at 0.51144. “How should I handle a temporary model API outage?” ranked E first at 0.49242. “What do roses need to grow?” ranked G first at 0.65073. A similarity of 0.51477 is neither a probability nor a factual accuracy score. These examples illustrate the mechanism on seven passages.

### Who owns the model?

Imagine sharing a heavy reference book. Open it when someone first needs it, then reuse it. The tokenizer can plan passages before the ONNX session is needed. _session_once creates the session only on the first valid inference. One reentrant lock serializes calls and lets the same thread safely enter encode while preparing a batch. A batch contains one to four rows. Two intra-op threads let one operation use two CPU cores. Inter-op execution stays sequential.

```python
return await run_in_threadpool(embed_query if isinstance(value, str) else embed_batch, value)
```

The async adapter selects a query function for a string or the batch function for a list. The thread pool performs blocking work while the event loop remains available. No database session is needed. During shutdown close_embeddings takes the same lock and drops both references after active work finishes. Additional backend processes would each own another model and require their own memory budget.

### Understanding questions

1. Why could counting tokens after automatic truncation hide a missing conclusion?
2. What would happen if padded positions contributed to the pooled mean?
3. Why can a unit-vector dot product rank a passage highly even when its claim is false?

## Batch 4 · Storing evidence beside its coordinates

Imagine keeping one notebook catalog card and several index cards for passages. Each passage card points to the notebook, page and exact lines. You can find a promising passage by topic and still check the original words. If you remove the notebook from the collection, its passage cards should leave with it.

### PostgreSQL and pgvector

A vector database stores numerical representations and can rank them by distance. PostgreSQL already manages PostWave’s related records and transactions. An extension adds types, operators and functions to that server. Installing the extension files makes them available. Enabling the extension in one database registers its SQL objects there.

The candidate in backend/migrations/pending/0003_knowledge.py uses this operation.

```python
op.execute("CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public VERSION '0.8.2'")
```

Alembic sends SQL to PostgreSQL. IF NOT EXISTS avoids recreating an installed extension. VERSION selects the release on first installation. The following block in the migration checks pg_extension because an existing installation could have a different version or schema. Downgrading removes the two knowledge tables while leaving the shared extension available.

### From a notebook to rows

These lines come from backend/models/knowledge.py.

```python
sa.Column("document_id", sa.Uuid(), sa.ForeignKey("knowledge_documents.id", ondelete="CASCADE"),
          nullable=False),
```

The UUID links a passage to one document. The foreign key requires that parent to exist. CASCADE deletes its children when the parent is deleted. A non-null reference prevents orphan passages.

```python
sa.UniqueConstraint("document_id", "ordinal", name="uq_knowledge_position"),
```

Document A can have passage 0 and document B can also have passage 0. A second passage 0 inside A would make the reference ambiguous. Repeated wording at different positions remains valid.

```python
sa.Column("embedding", Vector384(), nullable=False),
```

Vector384 emits vector(384) in PostgreSQL. Every stored passage needs exactly 384 coordinates. A separate constraint checks that its length is close to one. The table also retains exact text, offsets into normalized Unicode text, page when present and heading path. The parent records the model and revision. Equal width alone cannot establish compatibility. Two models can use different coordinate systems just as two maps can use different origins.

### Reading distance

The actual SQL expression used on the disposable copy was:

```sql
SELECT vector_dims(embedding), embedding <=> embedding
FROM knowledge_chunks;
```

The first expression counts coordinates. The second compares the vector with itself. The result was (384, 0.0). Cosine distance is one minus cosine similarity, so zero distance gives similarity one. This establishes a self-comparison only.

The planned retrieval statement below illustrates the next phase. It has not yet been wired into the application.

```sql
SELECT d.id, d.title, c.ordinal, c.page, c.headings, c.text,
       1 - (c.embedding <=> CAST(:query AS vector(384))) AS similarity
FROM knowledge_chunks AS c
JOIN knowledge_documents AS d ON d.id = c.document_id
WHERE d.model = :model AND d.model_revision = :revision
  AND d.embedding_contract = :contract
ORDER BY c.embedding <=> CAST(:query AS vector(384)), d.id, c.ordinal
LIMIT :k;
```

1. Select the source information needed to inspect a passage.
2. Bind a validated query vector and subtract distance from one to display similarity.
3. Join each passage to its parent document.
4. Restrict the candidates to a compatible embedding space.
5. Order by smallest distance first, with stable identifiers for ties.
6. Return only the requested bounded number of passages. Even a completely unrelated question has a nearest neighbor in a nonempty collection.

Exact search compares every eligible passage. Approximate indexes can save time by skipping candidates at the cost of potentially missing useful evidence. Consider them only when measured search time on real collections warrants that trade-off.

### Where a transaction belongs

Think of assembling the notebook and its index cards before handing them to the librarian. The planned service closes the duplicate lookup before running expensive local inference. It then opens one short write transaction, inserts the parent and all validated children, and commits them together. If one child fails, roll back the complete set. A unique raw content hash resolves simultaneous attempts to insert the same upload. The schema is ready for this workflow. Application indexing and retrieval await migration approval.

### Understanding questions

1. Why keep a page and source offset if an embedding already represents the passage?
2. Why can two 384-dimensional vectors be unsafe to compare?
3. What could a search return if the parent and only half its passages were committed separately?

## Batch 4 · From source to search result

Imagine filing a notebook at a library. You first check whether it is already catalogued. Then you prepare its passage cards away from the checkout desk. Only when the cards are complete do you reserve the desk and file everything together. A reader should see either a complete notebook or no entry for it.

PostWave follows the same sequence. A user supplies a note or file. The loader normalizes its text, the chunker preserves source intervals, and MiniLM converts each passage to a direction in 384 dimensions. PostgreSQL stores those numbers alongside the passage. They let us search by meaning. We keep the words separately because a direction cannot recover the exact quotation.

### Indexing a document once

The following excerpts are from backend/services/knowledge.py.

```python
with _index_lock:
    with sessions() as session:
        existing = _existing(session, doc)
        if existing is not None:
            return dict(existing), False

    passages = chunk_document(doc)
```

1. One worker per process prepares an index at a time. Two local uploads of the same file cannot both start encoding at once.
2. Open a short-lived session from the application factory.
3. Find the raw SHA-256 digest and check the format, extracted digest, strategy and model contract. Renaming a file leaves its raw bytes unchanged.
4. If already present, return that document with the creation flag set to false.
5. The lower indentation ends the session before tokenization. The connection returns to the pool and inference holds no database transaction.

```python
for offset in range(0, len(passages), embeddings.MAX_BATCH):
    batch = passages[offset:offset + embeddings.MAX_BATCH]
    vectors = _vectors(embeddings.embed_batch([p.text for p in batch]), len(batch))
    for p, vector in zip(batch, vectors, strict=True):
```

The loop advances four passages at a time. The slice permits a shorter final group. Each passage contributes only its actual text. The validator requires exactly one finite unit vector of width 384 per row. Strict pairing prevents a missing result from quietly dropping a passage. The stored record also carries its ordinal, headings, page, character offsets and content digest.

### One transaction for a complete document

```python
with sessions.begin() as session:
    session.execute(sa.text("SELECT pg_advisory_xact_lock(110004)"))
    existing = _existing(session, doc)
```

The first line starts a transaction that commits on normal completion and rolls back on failure. The second asks PostgreSQL for a shared coordination point among cooperating index writers. Only one holds this exclusive lock at a time. PostgreSQL releases it when the transaction ends. The third line checks again because another process may have committed while this process was calculating vectors.

The remaining code checks available passage capacity and inserts the document with its UUID. Then it runs:

```python
session.execute(chunks.insert(), records)
```

All child rows participate in that same transaction. A failed insertion cancels the parent too. The unique raw digest is a final database safeguard. Deleting a document by UUID uses its foreign key cascade to remove the dependent passages and vectors. Older backups can still contain deleted information.

### Read the actual search query

Suppose you ask “How can I execute multiple network requests concurrently?” The query must use the same model, immutable revision and encoding conventions as the passages. If the requested scope contains incompatible records, the service reports a conflict. For an empty selection it returns an empty list. It releases the lookup session before embedding the question.

```sql
    SELECT d.id AS document_id, d.title, d.filename, d.source,
           c.id AS chunk_id, c.ordinal, c.text, c.headings, c.page,
           c.start_offset, c.end_offset, c.token_count, c.content_sha256,
           1 - (c.embedding <=> CAST(:query AS vector(384))) AS similarity
    FROM knowledge_chunks c JOIN knowledge_documents d ON d.id = c.document_id
    WHERE d.model = :model AND d.model_revision = :revision
      AND d.embedding_contract = :contract
      AND (CAST(:ids AS uuid[]) IS NULL OR d.id = ANY(CAST(:ids AS uuid[])))
    ORDER BY c.embedding <=> CAST(:query AS vector(384)), d.id, c.ordinal
    LIMIT :limit
```

1. SELECT returns the source identity, exact passage and its position. The UI can show evidence without exposing a vector.
2. CAST converts the bound vector input to the database type. The operator <=> measures cosine distance. Subtracting it from one produces cosine similarity.
3. JOIN attaches the parent title and filename through the document UUID.
4. WHERE restricts the comparison to the correct embedding space. Width alone cannot establish compatibility.
5. The optional UUID array limits the search to selected documents. A null filter allows every compatible source. Values are bound separately from SQL.
6. ORDER BY places the smallest distance first. The document UUID and ordinal settle equal distances consistently. Exact search considers every eligible vector.
7. LIMIT sets the maximum number of results. Five is the default and ten the maximum. Filtering the ordered results by minimum similarity can return fewer, including zero. Since the scores are already descending, no lower-ranked result can beat a rejected score.

### What the scores mean

The first result for the network question was api.md, passage 1, headings FastAPI → Concurrent calls, range [10,118). The returned text was:

> ## Concurrent calls
> I used asyncio.gather in an async endpoint to run independent HTTP requests in parallel.

The similarity was 0.55256, or distance 0.44744. The second match, Transactions, scored 0.20542. The heading comes from the file and is part of that passage. Its parent heading remains separate metadata. The offsets describe normalized text, with character 118 excluded.

“How did we shorten the time database locks were held?” returned Transactions, passage 0, range [0,80), at 0.31584.

> I moved a slow API call outside the PostgreSQL transaction to reduce lock waits.

“What soil is best for growing roses?” returned Containers at 0.18235.

> I deployed my application with Docker Compose and mounted a volume for local persistence.

That last answer is unrelated. Top-k answers “Which passages are closest?” A threshold asks “Are any close enough?” With min_similarity set to 0.30 the gardening question returned nothing. The transaction example only narrowly cleared that threshold. A higher value could lose useful material. No cutoff by itself proves a passage is accurate or relevant.

### Understanding questions

1. Why does the service repeat the duplicate lookup inside the write transaction?
2. If a candidate has cosine distance 0.72, would it pass a minimum similarity of 0.30?
3. What information lets you check a retrieved claim against the exact passage after a document is split?

## Batch 5 · From a browser action to source evidence

Imagine asking a librarian for a passage from a particular notebook. You can browse titles without opening every notebook. Only when you ask a question does the librarian look for matching passages. Choosing a notebook narrows the search. Removing it requires a separate decision.

### Open the collection

AppLayout connects /knowledge to Knowledge.jsx. The component keeps the collection, question, selected document and returned passages in separate React state. On opening the page it requests metadata. React uses the document UUID as the row key, so adding or removing another row does not change a document’s identity.

In frontend/src/lib/knowledge.js:

```js
const { data } = await request("documents?limit=50&offset=" + offset, { signal });
docs.push(...data);
if (data.length < 50) break;
```

1. Ask the local API for up to 50 records starting at the current position. The signal lets the component stop waiting when it leaves the page.
2. Append those individual records to the collection.
3. A short page marks the end. No embedding work is needed to read a title, date or passage count.

### Add a source

Choosing a file is like putting a document on the desk. It has not been filed yet. Only the upload button opens the picker. The dialog collects a title and permission. Pasted notes use the same form with a text field instead of a file.

```js
headers["X-Source-Filename"] = encodeURIComponent(file.name);
headers["X-Document-Title"] = encodeURIComponent(title);
```

The first header carries the source name for validation and citation. The second carries the reader-friendly label. Encoding preserves Unicode in header-safe form. The body contains the original file bytes. Notes use X-Note-Title and UTF-8 text. Permission is explicit. The flag records user intent for the request and does not authenticate the person.

In backend/routes/knowledge.py:

```python
metadata, created = await run_in_threadpool(process)
response.status_code = 201 if created else 200
return metadata
```

1. Let a worker handle extraction, chunking, inference and persistence while the event loop remains available.
2. Use 201 for a new committed document and 200 for a duplicate already in storage.
3. Send metadata back to React. The interface can say “indexed” only after the response arrives. If the connection is interrupted, reload the collection before assuming the source was lost.

For api.md the title was “Async patterns in FastAPI”. Its heading and nested section produced two indexed passages. Uploading the same bytes again returned the existing document. The list still showed one row for that source.

### Search and inspect a quotation

A keyword search might look for the literal word “concurrently”. The notebook used “in parallel”. The local semantic request in knowledge.js is:

```js
export const findPassages = (query, id, signal) => request("search", {
  method: "POST", signal, headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ query, document_ids: id ? [id] : null, min_similarity: 0.30 })
});
```

1. The function receives the question, optional document choice and cancellation signal.
2. POST places the question in the JSON body. Editing the question cancels a stale read in the browser.
3. A selected UUID becomes a one-element list. Null allows the entire collection. The interface requests a 0.30 minimum and relies on the server’s default maximum of five passages.

The question “How do I run requests concurrently?” returned the FastAPI / Concurrent calls source. Its quoted words included “I used asyncio.gather in an async endpoint to run independent HTTP requests in parallel.” The result points back to the document details. A PDF can instead include the page number. React displays the passage as text, so a code snippet remains something to read.

A response with no matches is different from a service failure. The former suggests changing the wording or scope. The latter needs a retry once the service is available. Neither should be turned into a generated answer.

### Delete deliberately

```js
await removeDocument(doc.id);
deleted(doc);
```

The first line waits for the server to commit the deletion and cascade. Only then does the second line remove the row from React state and clear stale results. If the operation fails, the dialog and row remain available. Deleting a source does not erase a separately retained database backup.

### Understanding questions

1. Why can browsing document titles work without loading MiniLM?
2. Why does a duplicate upload return an existing document instead of adding a second row?
3. Why should the interface distinguish an empty result from an unavailable embedding service?
