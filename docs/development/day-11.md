# Day 11 — Knowledge ingestion and semantic retrieval

**Day 11 closed. Implementation and visual appearance approved.** Start with [Batch 5 and the complete file inventory](#batch-5--knowledge-workspace-and-closure). Earlier sections preserve the decisions at each approval gate. The active implementation supersedes the provisional proposals, especially the estimated Batch 2 tokenizer, pending migration and contemplated re-index route.

Final path: explicit file or note → local validation and extraction → normalized source spans → structure-v2, 192 WordPieces and up to 32 overlap → MiniLM FP32 ONNX on CPU → 384-dimensional unit vectors → atomic PostgreSQL 16.15 and pgvector 0.8.2 persistence. A separate question follows the same embedding contract and exact cosine search, returning original normalized passages with source metadata. No automatic writer integration.

## Batch 0 · Architecture audit for approval

29 December 2026. Audit only. No application, image, package, model, data or schema changes. Changes in this batch are this document and the [learning guide](day-11-learning-summary.md). All limits below are proposals unless identified as observed.

### Scope and existing contracts

Day 10 commit 3de8b117b3dc40301f3cbc45ff1afd8301c98b89 is an ancestor of a83065031a8dddc1d6939eb46ceb4c2e71064864 on feature/day-06-langgraph-integration. Initial Git status was clean. No remote action. AGENTS.md requires scoped approvals and a trusted local workspace. The [roadmap](../PostWave_AI_Master_Roadmap.md) assigns upload, parsing, indexing and lifecycle to Day 11. The approved task adds standalone semantic search preview now. Day 12 owns production retrieval, personalized context, historical comparison and generation references. No graph, Judge, refinement, Studio or Brand DNA ingestion changes now.

| Inspected area | Consequence |
| --- | --- |
| compose.yaml, backend/Dockerfile, requirements.txt, constraints-docker.txt, requirements-nlp.txt | Keep the loopback Vite proxy, internal database network, startup migration gate and non-root Python backend. The optional NLP list is outside the production install. No new training stack. |
| backend/core/database.py, core/config.py, models/draft.py, models/brand_dna.py, migrations/env.py and versions 0001, 0002 | Reuse Base.metadata, URL.create, hidden bind parameters, process engine, request sessions and short service transactions. Add a separate knowledge model module and register it in Alembic. |
| backend/routes/drafts.py, routes/brand_dna.py, services/brand_profiles.py, main.py | Reuse local host, origin and cross-site checks. Extract the shared guard without weakening existing routes. Sanitize validation errors and retain request IDs. |
| services/nlp_service.py, narrative_service.py, writing_style.py, writing_context.py, comparison_service.py and workflows/generation/nodes.py, workflows/refinement.py under backend | Shared surface spans can suggest boundaries. The current regex tokens cannot enforce a model token limit. Never index NLP case-folded text. Keep both writing graphs independent. |
| docs/ARCHITECTURE.md, docs/DESIGN.md, frontend/src/components/layout/navigation.js and AppLayout.jsx | /knowledge still uses PlannedPage. Reuse shell, controls, confirmation modal, Honeycomb and existing themes. Update planned indicators only when functional. |

### Observed resource baseline

Read Docker metadata and ran disposable, network-disabled image probes without mounting the data volume. Public repository and package JSON requests ran in a separate disposable Python container without workspace mounts. No weights, model configuration files or installation archives were acquired.

- Docker Engine reports x86_64, 16 logical CPUs and 15,445,139,456 bytes (14.38 GiB) of memory. The container overlay reported 835.3 GiB available. This is virtual filesystem availability, not guaranteed free Windows disk. Compose services had no explicit CPU or memory caps. All were stopped. Their running RSS, current CPU use and actual workload headroom are unknown.
- Docker-reported sizes were 395 MB backend, 534 MB frontend and 420 MB PostgreSQL Alpine. Shared layers mean these cannot be summed as unique usage. postwave_postgres_data was 81.98 MB and postwave_frontend_node_modules 116.8 MB.
- Installed backend image reported CPython 3.13.18, glibc 2.36, SQLAlchemy 2.1.10, Psycopg 3.3.10, Alembic 1.20.1 and packaging 26.4. Production requirements pin langchain-core 1.9.0. ONNX Runtime, NumPy, tokenizers, pgvector, pypdf and python-multipart were absent.
- Existing database image is postgres:16-alpine@sha256:721873c34ceb9f8d8fc265984940dc982404c105f19ad51be9fdc5970a6080ea. That exact image reported PostgreSQL 16.15, Alpine 3.24.2, PGXS and postgres.h present and no vector extension files. Actual volume mount is postwave_postgres_data at /var/lib/postgresql/data. The [Day 10 migration record](day-10.md) confirms 0002, also the latest source revision. Live alembic_version, extensions and row counts were deliberately left unread with the persistent service stopped.

### Vector database decision

| Choice | Advantages here | Cost or trigger to reconsider |
| --- | --- | --- |
| [pgvector 0.8.2](https://github.com/pgvector/pgvector/tree/v0.8.2) | One PostgreSQL transaction for document, chunks and vectors. SQL filters, exact cosine ordering, cascade deletion and existing backup workflow. Supports PostgreSQL 16. | Requires extension files in the image and privileged provisioning. Exhaustive scan cost grows with the filtered collection. |
| [Qdrant](https://qdrant.tech/documentation/quickstart/) | Specialized vector service and payload filters. Consider if search needs independent scaling. | Extra service, data path and recovery coordination with relational metadata. |
| [Milvus standalone](https://milvus.io/docs/install_standalone-docker-compose.md) | Specialized search infrastructure for larger collections. | Its documented Compose topology includes etcd and object storage. Extra operating cost is unjustified for one local writer. |

Choose pgvector. No separate vector server. At 384 dimensions a [vector](https://github.com/pgvector/pgvector#vector-type) occupies 1,544 bytes before row and index overhead. 10,000 vectors need about 14.7 MiB for values alone. Text, metadata, indexes, temporary files, WAL and backups add space.

### Embedding decision

English-first CPU inference. Sizes are repository file bytes from metadata, not measured RAM. Licenses are the model card declarations. They permit commercial use subject to their terms. Keep attribution, license and applicable notices, review distribution and upstream rights before release, and obtain permission for all documents.

| Official model and files | Dimensions and input budget | Encoding and pooling | Artifact and CPU trade-off |
| --- | --- | --- | --- |
| [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) · [ONNX](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/main/onnx) · Apache-2.0 | 384, published sentence-transformer limit 256 wordpieces including special tokens | Same encoding on both sides, no retrieval prefix. Attention-mask mean pooling then L2 normalization. | Six layers, plain model.onnx 90,405,214 bytes, tokenizer 466,247. Smallest plain export here. Shorter input requires more splits. |
| [BAAI/bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5) · [ONNX](https://huggingface.co/BAAI/bge-small-en-v1.5/tree/main/onnx) · MIT | 384, 512 tokens | Short query retrieval can prefix queries with the model's retrieval instruction. Documents unprefixed. CLS pooling and L2 normalization. | Twelve layers, plain model.onnx 133,093,490 bytes, tokenizer 711,396. More room for long sections and more expected CPU work. |
| [intfloat/e5-small-v2](https://huggingface.co/intfloat/e5-small-v2) · [ONNX](https://huggingface.co/intfloat/e5-small-v2/tree/main/onnx) · MIT | 384, 512 tokens | Prefix query and passage with `query: ` and `passage: ` respectively. Masked mean then L2 normalization. | Twelve layers, FP32 safetensors 133,466,304 bytes. Listed ONNX options were O4 66,578,744 bytes and AVX512 VNNI qint8 34,118,638. No plain ONNX file in that listing. Verify hardware and precision before comparing. |

All three need a matching tokenizer and model-specific tensor contract. The weights are independent of the Python ABI. CPU execution and output parity are unverified for all three. For FP32, plan roughly 86 MiB of MiniLM weight data versus 127 MiB for BGE or an equivalent uncompressed E5, before activations, runtime and process overhead. These are storage equivalents, not RSS limits. Longer attention sequences increase working memory. No comparative performance or accuracy claim.

**Recommended artifact** · [sentence-transformers/all-MiniLM-L6-v2 at 1110a243fdf4706b3f48f1d95db1a4f5529b4d41](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41). Use only onnx/model.onnx, tokenizer.json and the small matching tokenizer, pooling, sentence and model configuration records. [Hub metadata](https://huggingface.co/api/models/sentence-transformers/all-MiniLM-L6-v2?blobs=true) reports model SHA-256 6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452. This is publisher metadata, not local verification. Batch 3 must present the complete immutable manifest and dependency lock for separate approval, verify each downloaded file, retain license notices and mount assets read-only outside Git. No startup or request-time downloads.

### Dependency and resource gates

Proposed direct pins from actual PyPI metadata. Wheel sizes are compressed bytes. No installs or resolver run. Check the complete transitive lock against constraints-docker.txt before installation.

| Batch | Candidate | Compatibility and impact |
| --- | --- | --- |
| 1 | [pypdf 7.4.2](https://pypi.org/project/pypdf/7.4.2/) | Python ≥3.10, pure Python wheel 441,183 bytes. No mandatory additional requirement on 3.13. Only for bounded, isolated text PDF extraction. |
| 3 | [onnxruntime 1.26.0](https://pypi.org/project/onnxruntime/1.26.0/) | CPUExecutionProvider, CPython 3.13 x86_64 manylinux 2.27/2.28 wheel 18,185,632 bytes. Requires NumPy, packaging, protobuf and flatbuffers. |
| 3 | [tokenizers 0.22.2](https://pypi.org/project/tokenizers/0.22.2/) | cp39-abi3 Linux x86_64 wheel 3,274,982 bytes supports standard 3.13. Depends on huggingface-hub >=0.16.4,<2. Use Tokenizer.from_file only. Lock its dependencies and disable Hub network behavior. |
| 3 | [numpy 2.3.5](https://pypi.org/project/numpy/2.3.5/) | CPython 3.13 manylinux x86_64 wheel 16,597,430 bytes. Array pooling, norms and validation. |
| 4 | [pgvector 0.4.2](https://pypi.org/project/pgvector/0.4.2/) | Python ≥3.9, pure Python wheel 27,441 bytes, reuses NumPy. Distinct from the database extension. |

No PyTorch, Transformers, SentenceTransformers runtime, full LangChain bundle, OCR or hosted fallback. Use raw streaming HTTP file bodies to avoid a multipart dependency. If the proxy cannot enforce the contract, revisit before adding one.

Use one lazy, process-owned, lock-protected session with [two intra-op threads and sequential execution](https://onnxruntime.ai/docs/performance/tune-performance/threading.html), one active inference batch of up to eight passages, no unbounded queue and one ingestion at a time. Dispatch sync work away from the event loop. Disable tokenizer truncation and parallel oversubscription. Confirm input names, mask, dtype and output shape. Pool only valid positions once, reject nonfinite, zero-norm or wrong-size output and normalize. Release resources on shutdown. No session per request. Keep existing writing services usable when assets are absent.

Proposed disposable trial envelope only: two CPUs, 1 GiB backend container, ≤350 MiB incremental peak RSS for embeddings, ≤100 MiB model bundle, ≤300 MiB backend image growth. Record cold load, warm query, small batch latency, peak RSS and actual disk deltas. Stop for approval on material excess. The [Day 5 experiment](day-05-batch-4-report.md) involved a different model and cannot predict these figures.

### Extraction, chunking and privacy

- Accept one authorized UTF-8 TXT, Markdown, pasted note or text PDF. Synthetic examples until access controls exist. Defer DOCX because ZIP/XML expansion and parser isolation add a separate attack surface. Reject archives, scanned-only PDFs, encrypted PDFs and unsupported formats explicitly. No OCR or URL fetching.
- Start at 5 MiB uploaded bytes, 50 PDF pages, 100,000 extracted Unicode code points, 512 passages per document and 10,000 ready chunks per workspace. Reject overages, never truncate. Cap titles at 160 and queries at 1,000 characters plus the token limit. Enforce streamed byte count even without Content-Length. Sanitize path components and controls. Verify declared type, extension and content. Never use supplied paths for storage.
- Parse PDFs in a killable non-root subprocess with bounded input, decoded output, temporary storage, CPU, memory and wall time. Start with 10 CPU seconds, 15 seconds wall and 256 MiB address space in a clean parser process. Do not import the backend or credentials into that process. Disable external actions and link resolution. Reject malformed and over-budget streams. Confirm isolation on disposable fixtures before enabling PDF. No archive traversal, script execution or document-driven tools. Keep text and Markdown literal, preserve code, identifiers and numbers. Strip a leading BOM and normalize line endings only. No HTML rendering.
- Treat headings, fences and blank lines as structure. Keep page boundaries for PDF. Pack paragraphs toward 180–220 content wordpieces. Hard cap 254 content tokens for MiniLM if the pinned tokenizer confirms two special tokens. Count all added text and special tokens. If a long section cannot fit, split on sentences, then tokenizer offsets. Re-encode every final text and reject overflow or uncovered spans. Detect giant unknown tokens. Use up to 24 tokens of overlap only on forced splits. Do not cross unrelated sections. Batch 2 uses a deterministic tokenizer fixture contract until the approved tokenizer arrives in Batch 3.
- Keep page number, heading path, one-based visible passage number, zero-based index and half-open offsets into normalized extracted text. Record page-local offsets for PDFs. Never claim PDF byte coordinates. Deduplicate by SHA-256 of the original file bytes or UTF-8 note inside this workspace. Exclude filenames from identity. Keep a separate normalized text hash. Do not merge differently formatted sources silently.
- Discard upload bytes after extraction. Store normalized passage text and evidence metadata only. Reconstruct from ordered source spans where possible. Require re-upload for extraction changes when originals are needed. Exclude bodies, filenames, embedded text, vectors, queries and private identifiers from logs, traces and error details. Use no-store responses and no browser persistence. Deletion cascades to chunks and vectors. Backups and PostgreSQL recovery records may retain prior data. No automatic ingestion of drafts or Brand DNA examples.

### Storage and retrieval

Proposed 0003 schema, subject to Batch 4 approval. knowledge_documents has UUID id, bounded title, sanitized optional filename, format, unique original digest, extracted digest, size, parser and chunker versions, embedding contract, ready status, chunk count and timestamptz creation/update. knowledge_chunks has UUID id, document UUID foreign key ON DELETE CASCADE, nonnegative ordinal unique per document, nonempty text, text digest, page or heading, normalized start/end, token count and non-null vector(384). Enforce positive lengths and valid offsets. Use a compact model contract key including revision, artifact identity, tokenizer, pooling, normalization and dimension. Filter through the document on every query. Same dimension alone is insufficient.

Validate → short duplicate lookup → close session → bounded extraction and inference → single transaction inserting a ready parent and all children. Reserve capacity under a transaction-scoped workspace lock before committing. Database uniqueness handles racing copies. Return existing identity on exact repeats. No incomplete rows. Failure rolls back and reports a retryable error without retaining the upload. Processing is a live request state. Reindex in memory and swap chunks plus contract atomically after verifying the original identity. Keep old rows until success. Do not mix spaces. A dimension change requires a reviewed parallel column/table migration and an explicit cutover.

| FastAPI route | Proposed contract |
| --- | --- |
| POST /knowledge/documents | Raw file bytes or UTF-8 note, explicit permission, type and bounded title/filename metadata in validated headers. No private query parameters. 201 created or 200 existing. |
| GET /knowledge/documents | Paginated local summaries and actual status/count. |
| GET /knowledge/documents/{id} | Metadata, provenance and contract version. |
| DELETE /knowledge/documents/{id} | Confirmed conditional deletion by identity and version, 204. |
| POST /knowledge/documents/{id}/reindex | Authorized bounded replacement, no background queue. |
| POST /knowledge/search | JSON query, optional document IDs, top_k default 5, range 1–10. Return text, source, offsets, ordinal, cosine score and stable identifiers. |

Use exact cosine distance, then document UUID and ordinal for ties. Embed the query before opening the search transaction. Return an empty list for no eligible rows. Distinguish incompatible indexes or unavailable assets from no matches. Avoid invented confidence or relevance cutoffs. No hybrid search, query rewriting, reranking or approximate indexes. Assess a few synthetic professional questions for correct source, top-k coverage, unrelated distractors and duplicate overlap. Do not infer general accuracy.

### PostgreSQL safety gate

1. Before any persistent action, approve the backup and migration plan separately. Build and rehearse in disposable Docker first. Pin [pgvector server v0.8.2](https://github.com/pgvector/pgvector/tree/v0.8.2) by reviewed source digest and use a multi-stage build against the exact existing PostgreSQL 16.15 Alpine digest. Use its own PGXS, compatible compiler and portable CPU flags. Copy only extension runtime files to an identical clean base. Verify shared libraries, version, locale and extension availability on a scratch cluster. Do not swap the Alpine data directory into an untested Debian image.
2. After approval, freeze writes, record image digest, volume, database/role, locale, server and Alembic versions, extensions and counts for all four draft tables and brand_dna. Recheck free space. Make a [custom-format PostgreSQL dump](https://www.postgresql.org/docs/16/app-pgdump.html) with the matching client plus protected role/global recovery information. Keep sensitive backups outside Git with restricted access. Verify archive checksum, warnings and exit status. Avoid PowerShell binary redirection. Take a [cold volume copy](https://www.postgresql.org/docs/16/backup-file.html) only after a clean shutdown.
3. Restore the logical dump into a separate fresh PG16 container and volume using pg_restore --exit-on-error with roles prepared. Compare row counts and in-database integrity summaries, foreign keys, revisions and profile data without printing content. Rehearse the extension and 0003 on the restored copy. Verify Alembic check, search, deletion, restart persistence and unchanged Day 9/10 data. Verify the cold copy boots on a separate clone. Stop if either recovery path fails.
4. Only after successful rehearsal and cutover approval, recreate just db using the tested image and the existing named volume. Keep writers offline. A privileged migration role provisions CREATE EXTENSION vector at the pinned version. Verify extversion. Run the existing migrate job to create only the new schema. Keep the extension outside ordinary downgrade. Compare baseline data, health and migration checks before allowing writes. Never remove the existing volume or run compose down -v.
5. On failure, keep writes frozen. A failed schema transaction rolls back. For image or data recovery use the original digest and a verified pre-change copy restored to a separate recovery volume. Preserve the affected volume for review. Never blindly downgrade a volume containing extension-dependent objects. After writes resume, reconcile changes before any restore.

### UI and milestones

Activate /knowledge only in Batch 5. Use a compact editorial list with explicit file selection or paste, permission confirmation, title, actual processing state, metadata, chunk counts, source-linked search preview, confirmed delete and accessible failure recovery. Keep both themes, Quiet Dock, Precision Honeycomb, cursor, keyboard and reduced-motion behavior. No synthetic percentages or chatbot.

1. Extraction with synthetic examples, subject to parser approval. No model or persistent database changes.
2. Chunking, offsets, hashing and deterministic fixture cases.
3. Separate dependency and asset approval, verified acquisition, actual tokenizer limits and bounded CPU embedding checks.
4. Separate backup and database approval, disposable restore rehearsal, pgvector migration, API and exact search.
5. Knowledge UI, consolidated synthetic verification, documentation and closure review.

Stop after each batch. No commit, push, merge, Day 12 work or provider calls. Model timings, local integrity checks, extracted examples, actual vectors and retrieval results remain future evidence.

## Batch 1 · Document loading and extraction

Approved scope complete at service level. No route, storage, chunking, inference or UI. The earlier proposal remains the record of Batch 0. See the [walkthrough and actual normalized text](day-11-learning-summary.md#batch-1--reading-a-source-without-changing-its-claim).

- backend/requirements.txt adds only [pypdf 7.4.2](https://pypi.org/project/pypdf/7.4.2/). The Python 3.13.18 Docker trial used the existing backend image, constraints and a wheel pinned by SHA-256 50c057d2928b337757944aff50d9da4f72666381f9f94f3684f490f1380bd3f7. [Release metadata](https://pypi.org/pypi/pypdf/7.4.2/json) reported an unyanked wheel and an empty vulnerability list at acquisition. This check cannot guarantee parser safety. No other packages changed. Offline pip dry-run against both declarations and pip check passed.
- backend/schemas/knowledge.py defines immutable Pydantic results and source boundaries. backend/services/document_loader.py accepts a binary stream or explicit note and returns metadata plus normalized text. No filename is opened. It discards directory components, rejects controls and replaces unsafe punctuation. Titles and filenames are capped at 160 characters. Optional MIME declarations must match text/plain, text/markdown or application/pdf. Strict UTF-8, optional BOM, control checks and PDF signature checks catch obvious mismatches. Printable plain text and Markdown are intrinsically ambiguous.
- Read at most 5 MiB plus one overflow byte in 64 KiB reads. Cap notes and extracted text at 100,000 Unicode code points before normalization, including PDF separators. No truncation. Only strip an initial BOM per text unit and normalize CRLF/CR to LF. Preserve tabs, blank lines and literal HTML. Reject non-layout C0/C1 controls. Markdown recognizes ATX headings outside common fenced blocks. Setext headings, nested Markdown syntax and complex PDF reading order remain limitations.
- backend/services/pdf_worker.py runs strict pypdf in a fresh non-root Linux process with isolated Python imports, empty environment, piped input, suppressed diagnostics, no core dumps or regular-file output. One PDF at a time per process. Reject over 50 pages before text extraction and debit the text budget after each page. Page tree loading and one page’s expansion can precede those checks, so hard bounds apply before importing pypdf (256 MiB virtual address space, 10 CPU seconds). Parent kills and waits after 15 wall seconds. Strict validation can reject recoverable files. The worker is a resource boundary, not a full OS sandbox. Docker disabled network for checks. Keep future deployment isolated and bound incoming HTTP reads separately.
- No action execution, external link fetching, rendering, OCR or persistent binaries. Reject encrypted files, invalid PDFs and all-empty text layers. Preserve blank pages with warnings when other pages have text. Only return fixed DocumentError messages. Never log results, exception locals or uploads.
- tests/backend/test_document_loader.py creates all fixtures in memory. The synthetic demo intentionally prints only these fixtures. Six focused unittest cases passed offline, including an actual timed-out child, hard limit inspection, denied 257 MiB allocation, 51 pages, oversized text and stream, filename handling, encryption, empty layers, Unicode, code and hash stability. No broad regression run.

### Recorded synthetic output

Offsets are zero-based half-open Unicode positions. The original digest covers input bytes (UTF-8 for notes). It will identify exact duplicates. The second digest covers normalized UTF-8 and can flag equivalent extracted text without conflating sources. No persistent duplicate lookup yet.

| Source | Bytes | Boundaries | Raw SHA-256 | Normalized SHA-256 |
| --- | ---: | --- | --- | --- |
| staging.txt | 67 | [0,61) | 79feb38e39773a0c738ca3b8673d4e5cb7a09da45f7bfac8c555b36fb2f1d88c | 5c027e7f282ce009ffdfcc0b1b14f881991d71b71d2d27d2fa1415dcc9234fe4 |
| guide.md | 80 | Runbook [0,27), Retry [27,80) | e2d1a7908ab88bdb5e17c64ab88f0ab424aae4e3cd8f82f15f2b71d4c6410f4a | e2d1a7908ab88bdb5e17c64ab88f0ab424aae4e3cd8f82f15f2b71d4c6410f4a |
| report.pdf | 1078 | p1 [0,12), p2 [14,14), p3 [16,35) | 6a29bf05cb92b3e1c834e50d47ab37150baa04afa50a4ab55fed3a0928f79943 | ffb67c57b09d2b9bf11480fdb0963b9be3a0f93c249b1f39da552d63d16cc414 |
| Rollout (note) | 53 | [0,53) | 390105401765940fd48ce2a5ba1843c198c32f38a21bcf24909aac3699b76c8d | c46fb33df7deb132539bf86cb3a40c3dd42f80b3c2c0e48928a662b5d85bb459 |

Only warning was “Page 2 has no extractable text. OCR is unavailable.” Unsupported DOCX returned “Use .txt, .md or .pdf.” Malformed PDF returned “Invalid PDF. Export a new text-based PDF.”

### Reproduce from the repository root in PowerShell

The existing postwave-backend image is the base. Only the build needs package network access. The two runs below mount source and synthetic tests read-only.

```powershell
@'
FROM postwave-backend:latest
USER root
COPY requirements.txt constraints-docker.txt /tmp/
RUN echo 'pypdf==7.4.2 --hash=sha256:50c057d2928b337757944aff50d9da4f72666381f9f94f3684f490f1380bd3f7' > /tmp/pdf.txt && python -m pip install --only-binary=:all: --require-hashes -r /tmp/pdf.txt -c /tmp/constraints-docker.txt && python -m pip check
USER appuser
'@ | docker build -t postwave-day11-loader -f - backend
docker run --rm --network none --read-only --tmpfs /tmp:size=16m,noexec --cap-drop ALL --security-opt no-new-privileges --memory 512m --cpus 2 -v "${PWD}/backend:/app/backend:ro" -v "${PWD}/tests/backend:/app/tests/backend:ro" postwave-day11-loader python -m unittest discover -s tests/backend -p test_document_loader.py -v
docker run --rm --network none --read-only --tmpfs /tmp:size=16m,noexec --cap-drop ALL --security-opt no-new-privileges --memory 512m --cpus 2 -v "${PWD}/backend:/app/backend:ro" -v "${PWD}/tests/backend:/app/tests/backend:ro" postwave-day11-loader python -m tests.backend.test_document_loader
```

Stopped for Batch 1 review. Batch 2 requires approval.

## Batch 2 · Deterministic source passages

Implemented in backend/services/document_chunker.py with DocumentChunk added to backend/schemas/knowledge.py. tests/backend/test_document_chunker.py contains the focused checks and reproducible demo. Both Day 11 documents updated. No dependency, persistence, model, API or UI changes.

### Decisions and source contract

- Batch 1 retains normalized text and a raw SHA-256 digest. Original bytes and pre-normalization strings are transient. TXT and notes have one source region. Markdown has ATX section boundaries, with lists, paragraphs and fences in the literal text. PDF regions carry actual page numbers. Only nonblank regions produce passages. Empty page warnings remain on the parent.
- Every passage is an exact Python slice of that normalized text. Positions count Unicode code points with an excluded end. They are neither PDF byte positions nor browser UTF-16 offsets. No title or heading is prepended. Heading levels come from the original ATX markers at loader boundaries. Page and section boundaries are hard stops, including for overlap.
- Fixed character windows split identifiers. Word windows ignore punctuation and long identifiers. Exact model tokens provide the necessary embedding budget once the tokenizer is available. Recursive splitting prioritizes natural breaks but requires careful source mapping. This implementation ranks candidate cuts in a single region instead of recursively copying strings. Heading paths preserve topic context. Semantic segmentation adds model work and another reproducibility dependency, deferred.
- ChunkSettings defaults to 192 estimated units and up to 32 shared units, about one sixth of the target. This replaces the earlier 24-unit proposal under the Batch 2 approval. The estimator counts groups of up to five Unicode word characters and individual non-whitespace symbols. It ignores whitespace. These are estimates only. The settings ceiling of 254 reserves two provisional special-token slots but cannot guarantee a fit.
- Prefer intact fences, paragraphs, sentence endings, lines, whitespace and finally smaller units. Keep fitting fences intact. Oversized code favors lines, with no generated closing fence. Avoid overlap across paragraphs and fences. At detected sentence breaks only repeat complete sentence spans that fit. The initial demo exposed a dropped negation in a partial overlap. A regression check now skips that overlap if the budget is too narrow.
- Every iteration consumes new units. Overlap is capped at one third. The extraction contract bounds input to 100,000 characters. The 512-passage limit accommodates about 81,952 estimated units at default full windows, bounding later inference and storage. Dense punctuation or many short sections can exceed it. Reject the entire result and request a smaller document. No truncation.
- Document identity is the original SHA-256. Content SHA-256 covers only the exact passage as UTF-8. Chunk identity hashes the document digest, source type, strategy ID, index, start, end and content digest. Repeated passages retain distinct location IDs. Renaming identical bytes within a format preserves IDs. Different documents can share content digests. Persistent deduplication remains deferred.
- Batch 3 must version the tokenizer and settings, tokenize the complete embedding input including special tokens and any context with truncation disabled, split oversized spans again using source offsets, and verify every final input fits 256 tokens. Recheck coverage, unknown tokens and the count limit. Reject unrepresentable input. Re-index under a new strategy ID when behavior changes.

### Actual offline demonstration

Synthetic normalized sources shown as Python string representations. The compact Locks demonstration uses 12 units to make boundary choices visible. The other examples use defaults.

````text
Pilot  'May: 12% ↓ in staging.'
api    '# API\n- Log ids\n## Retry\n- No retry\n```python\n# private\nsend(job_id)\n```\n'
test   'Stage one\n\n\n\nNo launch'
Locks  'We cut lock time. No data loss. We kept logs. May was slow. No SLA claim.'
````

ID prefixes below abbreviate full SHA-256 values. Size and shared columns are estimated units. Text uses escaped newlines and preserves trailing spaces inside quotes.

````text
source   i  [start,end)  reference   size shared  ID            text
Pilot    0  [0,22)       —              9   0     eb0067950904  'May: 12% ↓ in staging.'
api      0  [0,16)       API            5   0     f04631462c4c  '# API\n- Log ids\n'
api      1  [16,73)      API > Retry   22   0     ecc4fd256e8a  '## Retry\n- No retry\n```python\n# private\nsend(job_id)\n```\n'
test     0  [0,9)        page 1         2   0     9611bd24efc2  'Stage one'
test     1  [13,22)      page 3         3   0     afad636d23c1  'No launch'
Locks    0  [0,32)       overlap off    9   0     868349dfefb9  'We cut lock time. No data loss. '
Locks    1  [32,73)      overlap off   12   0     e10a49449b57  'We kept logs. May was slow. No SLA claim.'
Locks    0  [0,32)       overlap on     9   0     37518ffbcf83  'We cut lock time. No data loss. '
Locks    1  [18,60)      overlap on    12   4     63bca04ea731  'No data loss. We kept logs. May was slow. '
Locks    2  [46,73)      overlap on     8   4     9c82c3850919  'May was slow. No SLA claim.'
````

Five focused tests passed in network-isolated Docker. A 400-word PDF page produced three passages with the default settings, followed by a separate page with zero overlap. Checked exact slices, IDs, hashes, retained nonblank content, Unicode, blank pages, oversize fences and identifiers, invalid settings, 512 accepted and 513 rejected. Reuse the Batch 1 image from the repository root.

```powershell
docker run --rm --network none --read-only --tmpfs /tmp:size=16m,noexec --cap-drop ALL --security-opt no-new-privileges --memory 512m --cpus 2 -v "${PWD}/backend:/app/backend:ro" -v "${PWD}/tests/backend:/app/tests/backend:ro" postwave-day11-loader python -m unittest tests.backend.test_document_chunker -v
docker run --rm --network none --read-only --tmpfs /tmp:size=16m,noexec --cap-drop ALL --security-opt no-new-privileges --memory 512m --cpus 2 -v "${PWD}/backend:/app/backend:ro" -v "${PWD}/tests/backend:/app/tests/backend:ro" postwave-day11-loader python -m tests.backend.test_document_chunker
```

Limitations include heuristic punctuation, abbreviations, Unicode grapheme clusters, non-ATX Markdown and unusually long words. Forced cuts can divide a claim. No retrieval-quality or embedding-fit claim. Stopped for Batch 2 review.

## Batch 3 · Acquisition checkpoint only

Awaiting approval. No new wheels or model files fetched, no application changes. The following inventory is a proposal for the existing Linux amd64 postwave-day11-loader image. CPython 3.13.18, glibc 2.36 and pip check verified. Docker reports 402 MB disk usage and 90.6 MB content size. Compare like metrics on the same engine after installation.

### Exact wheel inventory

Docker queried [PyPI release JSON](https://docs.pypi.org/api/json/) for the dependency graph starting at [onnxruntime](https://pypi.org/project/onnxruntime/1.26.0/), [tokenizers](https://pypi.org/project/tokenizers/0.22.2/) and [NumPy](https://pypi.org/project/numpy/2.3.5/). Checked Requires-Python, active platform markers without extras, version constraints, installed versions and supported wheel tags against the target interpreter. All selected wheels were unyanked and release vulnerability lists were empty at lookup. This is metadata evidence only. Verify hashes before installation and run offline pip check and imports afterward. Stop on drift. No source builds or upgrades.

First three are direct. Sizes in bytes. SHA-256 identifies the exact proposed wheel.

```text
onnxruntime==1.26.0     18185632 c07af6fc6d5557835f2b6ee7a96d8b3235d0c57a8e230efdedaee106a8a3cbc6
tokenizers==0.22.2       3274982 369cc9fc8cc10cb24143873a0d95438bb8ee257bb80c71989e3ee290e8d72c67
numpy==2.3.5            16597430 11e06aa0af8c0f05104d56450d6093ee639e15f24ecf62d417329d06e522e017
flatbuffers==26.12.11      30962 d66fbef33012bcb895eed8254f91ced8c3d5ef4ed6019ae3fe96195edd53e6b3
protobuf==7.37.1          360691 bd78ca54d30a0569dafd4230d20891906145c06a98343e83bf71b186fca81417
huggingface-hub==0.36.2   566395 48f0c8eac16145dfce371e9d2d7772854a4f591bcb56c9cf548accf531d54270
filelock==4.7.0           250968 4683ff145006a0a568ae9ebcacedab5b7c36974ff1852beb8d24eb543b68769b
fsspec==2026.9.0          221738 8dd6e646e99ea382bd85f97a45e6b526a442d79423a7dc673f1e2756d05fcb5f
hf-xet==1.8.2            4416444 37ca99065226ae1795d51108603d3b7822e2f95b6e643aa10a10ab59d0704802
tqdm==4.70.2               80326 5420da0446299e28e4ffacbf567e78f76c304202c830ce2d8333284137ec592e
```

Total new wheels 43,985,568 bytes. ONNX Runtime requires flatbuffers, NumPy, packaging and protobuf. Tokenizers requires huggingface-hub. Its 0.36.2 release uses existing requests and adds filelock, fsspec, hf-xet and tqdm. Disable Hub networking and telemetry. Load tokenizer.json directly. No training frameworks, GPU stacks or optional extras.

Already installed transitive dependencies with matching wheel sizes in bytes, zero new downloads. packaging 26.4 (140049), PyYAML 6.0.4 (838459), requests 2.34.2 (73075), typing-extensions 4.16.0 (45571). Requests uses charset-normalizer 3.5.3 (256179), idna 3.20 (69583), urllib3 2.8.0 (135717) and certifi 2026.11.20 (127913).

### Pinned model allowlist

[Publisher inventory](https://huggingface.co/api/models/sentence-transformers/all-MiniLM-L6-v2/revision/1110a243fdf4706b3f48f1d95db1a4f5529b4d41?blobs=true) for sentence-transformers/all-MiniLM-L6-v2 revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41. Only the first two files feed inference directly. The other six verify the contract at acquisition. Total 90,873,127 bytes.

```text
onnx/model.onnx          90405214 SHA256 6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452
tokenizer.json             466247 GitBlob cb202bfe2e3c98645018a6d12f182a434c9d3e02
tokenizer_config.json         350 GitBlob c79f2b6a0cea6f4b564fed1938984bace9d30ff0
special_tokens_map.json       112 GitBlob e7b0375001f109a6b8873d756ad4f7bbb15fbaa5
sentence_bert_config.json      53 GitBlob 59d594003bf59880a884c574bf88ef7555bb0202
config.json                   612 GitBlob 72b987fd805cfa2b58c4c8c952b274a11bfd5a00
modules.json                  349 GitBlob 952a9b81c0bfd99800fabf352f69c7ccd46c5e43
1_Pooling/config.json         190 GitBlob d1514c3162bbe87b343f565fadc62e6c06f04f03
```

For ordinary Git files compare SHA-1 over the Git blob header (blob, space, decimal byte count, NUL) plus file bytes. These IDs are not raw SHA-256 values. Verify size and published digest, then record local SHA-256 for every file before promoting to a dedicated Docker volume mounted read-only during inference. Reject mismatches. The serialized tokenizer should contain its vocabulary. No separate vocab.txt, alternative graphs, remote code or checkpoint files. Stop if the manifest proves insufficient.

The [model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) describes 384 dimensions, 256 wordpieces, masked mean pooling and L2 normalization. Inspect modules and graph before assuming token-level output. Do not pool twice. Count special tokens and any added context without truncation. No heading prefix planned. Reject oversized queries and re-split oversized passages with traceable offsets.

Model license [Apache-2.0 section 4](https://www.apache.org/licenses/LICENSE-2.0). Preserve upstream attribution and notices, include the license when redistributing, identify modified files and reproduce applicable upstream NOTICE material. No standalone NOTICE or LICENSE appeared in this revision’s root listing. Record source and revision, retain wheel licenses and review bundled third-party notices before distribution.

### Proposed operating envelope

Expect roughly 130–220 MiB additional unpacked dependencies based on compressed wheel sizes and native libraries, with a 300 MiB growth gate. Assets separate, under 100 MiB. Expect roughly 150–300 MiB incremental process memory for weights, runtime and short batches. These are planning estimates. Test with 2 CPUs, 1 GiB container, one shared process session, 2 intra-op threads, 1 inter-op thread, sequential execution, one inference at a time and at most 4 inputs per batch. Limit other thread pools to one. Stop for review above 350 MiB incremental peak RSS, container budget, asset or image gates. Measure cold load, warm query, one passage and one small batch offline. No timings, graph signatures or similarity scores yet.

## Batch 3 · Local MiniLM implementation

The acquisition checkpoint above was approved. Implemented local embeddings and exact source chunking. The roadmap header still describes Day 10 closure. Day 11 remains in progress, with storage and UI awaiting separate approvals.

### Acquisition evidence

Installed the ten locked wheels in a derived Docker image with pip --require-hashes, --only-binary=:all: and --no-deps. All ten approved SHA-256 digests passed and pip check found no broken requirements. The eight previously installed transitives were reused. No existing pins changed. Local Linux amd64 CPython 3.13.18 only. The lock deliberately rejects other wheel builds.

All eight files matched approved sizes and the publisher LFS SHA-256 or Git blob IDs above before publication. Verified again at first use. Local SHA-256 values from the acquisition run follow.

```text
onnx/model.onnx           6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452
tokenizer.json            be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037
tokenizer_config.json     acb92769e8195aabd29b7b2137a9e6d6e25c476a4f15aa4355c233426c61576b
special_tokens_map.json   303df45a03609e4ead04bc3dc1536d0ab19b5358db685b6f3da123d05ec200e3
sentence_bert_config.json fc1993fde0a95c24ec6c022539d41cf6e2f7c9721e5415d6fb6897472a9cd4b7
config.json               953f9c0d463486b10a6871cc2fd59f223b2c70184f49815e7efbcab5d8908b41
modules.json              84e40c8e006c9b1d6c122e02cba9b02458120b5fb0c87b746c41e0207cf642cf
1_Pooling/config.json     4be450dde3b0273bb9787637cfbd28fe04a7ba6ab9d36ac48e92b11e350ffc23
```

Attribution applies to the unmodified [Sentence Transformers all-MiniLM-L6-v2 snapshot](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41), based on MiniLM-L6-H384-uncased. Apache License 2.0. Follow the redistribution and notice requirements in the checkpoint above. Local assets reside only in Docker volume postwave_minilm_1110a243 and are mounted read-only at /models/minilm. No weights in source control or runtime downloads.

### Runtime and source contract

- backend/requirements-embeddings.lock and backend/Dockerfile install the approved CPU stack separately from the existing pinned requirements. .gitignore and .dockerignore guard local assets. compose.yaml mounts the volume only for backend. scripts/acquire_minilm.py provisions the allowlist explicitly. backend/services/minilm_assets.py checks lengths and hashes.
- backend/services/embeddings.py owns one lazy tokenizer and one lazy CPU session per process. A reentrant lock protects construction, use and release. The async adapter runs a query or batch in a worker thread. backend/core/config.py accepts POSTWAVE_EMBEDDING_THREADS of 1 or 2 with default 2. backend/main.py releases both references on lifespan exit. No SQL or provider access. Failures raise sanitized errors. There is no substitute vector.
- The saved tokenizer had fixed padding and truncation at 128. Both disabled. The base encoder has 512 positions but sentence_bert_config.json sets 256. Inputs input_ids, attention_mask and token_type_ids are int64 [B,S]. Output last_hidden_state is float32 [B,S,384]. Verified mean pooling and normalization modules separately. Pad to the longest actual row and include both special tokens. Return ordered float32 [B,384] or [384] for one item.
- backend/services/document_chunker.py and backend/schemas/knowledge.py now use structure-v2 with the full revision and limits in the identity. token_count excludes the two special tokens. Default target 192 content pieces, overlap_tokens at most 32. Re-encode slices after cutting. No heading prefix, so the only additional tokens are CLS and SEP. Metadata retains headings and pages. Previous strategy IDs require re-indexing. Reject queries above 1,000 characters or 256 encoded tokens and passages above 256 encoded tokens. Reject giant unknown words, empty or all-unknown model inputs. Ordinary mixed text can contain unknown pieces. Original text remains available for citation.
- backend/examples/minilm_demo.py provides seven synthetic passages and four queries. tests/backend/test_embeddings.py covers service behavior. tests/backend/test_document_chunker.py uses exact counts and rejection of giant unknown words. Both Day 11 documents updated.

### Measured results

Single representative offline run, 2 CPUs, 1 GiB memory, sequential ONNX CPU provider, 2 intra-op threads, 1 inter-op thread, one inference at a time. Four rows maximum. One warm-up query before warm timings. No sustained-load or retrieval-quality claim.

| Metric | Observed |
| --- | ---: |
| Docker disk usage, loader → derived embedding image | 402 → 620 MB, approximately +208 MiB |
| Docker content size | 90,555,463 → 142,033,361 bytes |
| Model volume file bytes | 90,873,127 (86.66 MiB) |
| Fresh process tokenizer and session including file verification | 538.29 ms |
| Warm query | 7.80 ms |
| Warm single passage | 14.92 ms |
| Four passages in one call | 34.77 ms |
| Process peak RSS before load → final peak | 37,680 → 236,724 KiB |
| Incremental peak RSS | 194.38 MiB |
| Container memory.peak | 201,994,240 bytes (192.64 MiB) |

The peak includes a final 4 × 256 input check. Linux process RSS and cgroup charged memory account for shared and file-backed pages differently. The container measurement is for the isolated demo, excluding the rest of a running API stack. Image growth compares the same loader base before and after the hashed install. The full Compose application was not rebuilt or started.

The first synthetic query ranked asynchronous HTTP work first (0.51477), followed by parallel LangGraph branches (0.23913) and Compose (0.19038). Other top matches were transactions (0.51144), provider failure handling (0.49242) and rose gardening (0.65073). See the [learning walkthrough](day-11-learning-summary.md#batch-3--from-a-question-to-a-ranked-passage) for actual tensor values and math.

### Reproduction and verification

Use PowerShell at repository root after the Batch 1 image exists. The first build and explicit provisioning command need network access on first acquisition. Existing verified files are reused. Remaining commands use no network for inference or tests.

```powershell
@'
FROM postwave-day11-loader
USER root
COPY requirements-embeddings.lock /tmp/
RUN python -m pip install --no-cache-dir --no-deps --only-binary=:all: --require-hashes -r /tmp/requirements-embeddings.lock && python -m pip check
USER appuser
'@ | docker build -t postwave-day11-embed -f - backend
docker run --rm --read-only --user 0 --cpus 2 --memory 1g -v "${PWD}/backend/services/minilm_assets.py:/app/backend/services/minilm_assets.py:ro" -v "${PWD}/scripts/acquire_minilm.py:/app/acquire_minilm.py:ro" -v postwave_minilm_1110a243:/models/minilm postwave-day11-embed python -m acquire_minilm
docker run --rm --network none --read-only --tmpfs /tmp:size=16m,noexec --cap-drop ALL --security-opt no-new-privileges --memory 1g --cpus 2 -v "${PWD}/backend:/app/backend:ro" -v "${PWD}/tests/backend:/app/tests/backend:ro" -e OPENBLAS_NUM_THREADS=1 -e TOKENIZERS_PARALLELISM=false -e HF_HUB_OFFLINE=1 -v postwave_minilm_1110a243:/models/minilm:ro postwave-day11-embed python -m backend.examples.minilm_demo
docker run --rm --network none --read-only --tmpfs /tmp:size=16m,noexec --cap-drop ALL --security-opt no-new-privileges --memory 1g --cpus 2 -v "${PWD}/backend:/app/backend:ro" -v "${PWD}/tests/backend:/app/tests/backend:ro" -e OPENBLAS_NUM_THREADS=1 -e TOKENIZERS_PARALLELISM=false -e HF_HUB_OFFLINE=1 -v postwave_minilm_1110a243:/models/minilm:ro postwave-day11-embed python -m unittest tests.backend.test_embeddings tests.backend.test_document_chunker tests.backend.test_document_loader
docker compose config --quiet
```

16 focused tests passed offline. Verified tokenizer limits through 254 content tokens plus two special tokens, no silent truncation, source preservation, bounded overlap, Markdown, PDF, Unicode, deterministic identities, padding, order, normalization, ranked examples, concurrent reuse, lifespan cleanup, missing files, injected initialization, memory and inference errors, wrong shapes and invalid numerical values. Compose configuration validated. No database connection or persistent action. CPU-only English model, heuristic sentence boundaries, local single-process concurrency and no storage or production writing integration. Stopped for review.

## Batch 4 · Persistent migration approval gate

December 29, 2026. Preparation only. Live Compose still uses postgres:16-alpine@sha256:721873c34ceb9f8d8fc265984940dc982404c105f19ad51be9fdc5970a6080ea. postwave-db-1 was already stopped. No active volume writer. PostgreSQL 16.15 Alpine, cluster cleanly shut down, no external tablespaces. The source volume postwave_postgres_data was only mounted read-only. Recovered copy confirmed database and role postwave, en_US.utf8, plpgsql 1.0 and Alembic 0002 after 0001. Existing startup migration path remains unchanged.

### Recovery evidence

- Docker volume pw11_safe_20261229, directory /protected (0700), files 0600, owned by postgres. Local access controls only. These are sensitive data including role recovery information. No encryption or off-host redundancy claimed. Restrict Docker administrator access. Keep outside Git.
- cold.tar is a complete stopped-cluster tar, 83,011,072 bytes. SHA-256 063ace82cf2a037db237433e9cdbb4b37ad0f3373c066e7e7f59be4321216c08. A final independent tar stream of the original volume matched the same digest. Extracted into pw11_cold_20261229, compared files before startup and booted on the original digest without TCP.
- From that isolated clone before synthetic inserts, made custom-format dumps and globals.sql. app.dump (postwave) 14,863 bytes, SHA-256 648dfc3abbd3bfafe54e446e72f5d4b809f3841f113ad489dbeea41e470854fe. Also backed up postgres and both older lab databases. cold.sha256 and cluster.sha256 verified at the end. Restore globals first in a new isolated PG16 cluster with a different bootstrap role. Create postwave owned by postwave. Restore app.dump directly into postwave and postgres.dump directly into the pre-existing postgres database. Use pg_restore --create from template1 for the two lab archives. Use --exit-on-error throughout. The first --create attempt on postgres found that database already present. Direct restore succeeded.
- Independent logical restore in pw11_logical_20261229 on the candidate image succeeded. Aggregate SHA-256 of sorted pg_dump --data-only --inserts output excluding random restrict markers matched across all four databases. This compares data separately from owners and schema. Both older lab databases were at 0001 and remain outside migration scope. The visual lab contained 43 drafts. No private rows were displayed.
- Configured postwave contained zero drafts, candidates, revisions, reviews or Brand DNA profiles. Compared ordered JSON row digests and counts on both restores. Added one synthetic row per table on the cold clone only, including linked candidate, revision and review. Compared all five ordered digests before image replacement, after replacement, after upgrade, after downgrade and after re-upgrade. All matched. This proves populated fixture preservation at the database level only.
- Stopped disposable containers pw11-original, pw11-vector and pw11-logical remain for review. The first two share the same disposable cold restore volume. Never run them simultaneously. Only start the vector image against the upgraded clone. The clones are sensitive. The original backup archive is separate and unchanged.

### Image and dependency decision

docker/pgvector/Dockerfile uses the same PG16.15 digest twice. [pgvector 0.8.2](https://github.com/pgvector/pgvector/tree/v0.8.2) tag resolved to cab9da72c04353f143bb06b42ab70a403daac64a. Source archive checksum 69f4019389af05dc1c9548deb8628e62878e6e207c03907f2b8af2016472cdaa enforced by Docker. Alpine build-base stays in the builder. PGXS portable flags, LLVM bitcode disabled. Runtime contains installed extension files and license. Built postwave-pgvector:16.15-0.8.2, local manifest list sha256:9e08cf4cde7b5369284f16e2798e57c930aff103fde9b00dd066919975e9d2fb. Rehearsal used this local build. Recheck digest before cutover.

No Python installation. [pgvector 0.4.2 on PyPI](https://pypi.org/project/pgvector/0.4.2/) offers a 27,441-byte pure Python wheel requiring NumPy, already pinned at 2.3.5. Optional adapter would add one package and zero new transitives. Current proposal uses SQLAlchemy UserDefinedType for DDL and parameterized PostgreSQL casts for vectors. No adapter needed for the rehearsal.

### Disposable migration

backend/models/knowledge.py defines SQLAlchemy Core tables on shared metadata. backend/migrations/pending/0003_knowledge.py is a frozen migration outside versions. No active Alembic registration yet. Only the rehearsal runner copied it into a temporary migrations/versions tree, imported the knowledge metadata and registered ischema_names["vector"] = knowledge.Vector384 in the isolated Python process. Initial reflection passed a dimension argument. Updated the type to validate 384 and repeated Alembic check successfully. The first embedding fixture invocation lacked the model mount and stopped before writes. Repeated with approved read-only volume.

- Parent UUID, unique raw digest, normalized digest, source, title, filename, extraction warnings and version, counts, timestamps, model revision, contract and strategy. No redundant full-text column. Only completed sets should be committed. No background status table.
- Chunk UUID, cascading document FK, unique per-document ordinal, normalized spans, text, headings, page, digest, token count and non-null unit vector(384). No approximate index. Model and revision compatibility will be enforced in service filters after approval.
- Ran 0002 → 0003, restart, 0003 → 0002 → 0003 over an isolated Unix socket with Docker networking disabled. PostgreSQL reported vector 0.8.2 in public, vector(384), zero unvalidated knowledge constraints, and Alembic reported “No new upgrade operations detected.” Real MiniLM fixture returned 384 dimensions and zero self-distance. Duplicate position rejected (23505), wrong width rejected (22000). The committed row survived restart and deleting its parent removed the child. Downgrade removed only the two new tables and retained the shared extension.
- Original container still exited at the same digest, original data hash unchanged. No live migration, service implementation, ranking demonstration, latency measurements, frontend, writing or provider changes in this phase.

### Proposed next authorized step

Freeze writes and compare cold checksum and image IDs again. If changed, repeat backups and rehearsal. After explicit approval only, activate the candidate in versions, register metadata and reflection, target the tested database image, keep the same named volume, start only db and run the migration job. Verify extension, revision, constraints, metadata and existing row digests before releasing writers. On failure keep writers offline, preserve the affected volume, and restore the verified pre-change archive to a separate volume on the original image. Never start the old image over a vector-dependent database. No automatic destructive downgrade.

Review commands from the repository root, using Docker only.

```powershell
docker build -t postwave-pgvector:16.15-0.8.2 docker/pgvector
docker run --rm --network none --user postgres -v pw11_safe_20261229:/vault:ro postgres:16-alpine@sha256:721873c34ceb9f8d8fc265984940dc982404c105f19ad51be9fdc5970a6080ea sh -ec 'cd /vault/protected; sha256sum -c cold.sha256; sha256sum -c cluster.sha256'
docker inspect postwave-db-1 --format '{{.State.Status}} {{.Image}}'
```

## Batch 4 · Approved cutover and implementation

The previous gate was approved. Before cutover the original server was stopped, the data volume had no writer, all logical and cold checksums passed, and a fresh read-only tar stream matched the recorded SHA-256. Rechecked the candidate image ID against the rehearsal. Recreated only db with --no-build --pull never on postwave_postgres_data. No host port published.

The replacement came up healthy on the expected image. Before migration, sorted data-only dump checksums matched the restored baseline for all four databases, including the revision markers. Compose migrate connected at 0002. Applied 0003 and ran Alembic check with no new upgrade operations. The initial post-upgrade comparison included new empty table headers, so the application dump changed as expected. Repeating the comparison for the original tables only, excluding alembic_version and the two new tables, matched all four pre-upgrade digests. Confirmed 43 visual lab drafts, PostgreSQL 16.15, vector 0.8.2, vector(384), revision 0003, zero live knowledge documents. No synthetic content was written to the persistent workspace.

Retained pw11_safe_20261229 and the original postgres image. Recovery instructions above still apply. The active db is running. Backend and frontend remained stopped. Existing unrelated Compose orphan postwave-b4-fixture was left untouched.

### Files and operations

- compose.yaml selects the local rehearsed db tag with the docker/pgvector/Dockerfile build context. backend/migrations/versions/0003_knowledge.py moved from pending. backend/migrations/env.py registers backend/models/knowledge.py and the dimension-checking reflection type.
- backend/services/knowledge.py takes the existing SQLAlchemy session factory. It checks duplicates, closes the session, chunks and embeds up to four passages at once, checks shape, float type, finiteness and unit length, then writes the parent and all children together. A process lock avoids repeated computation for simultaneous identical submissions. A PostgreSQL transaction advisory lock coordinates capacity and duplicate checks across workers. Separate processes can still perform redundant inference before the database recheck. The unique digest constraint prevents duplicate commits. Capacity is 10,000 passages per workspace. An incompatible model, revision or embedding contract fails explicitly. Re-indexing is not automatic.
- backend/routes/knowledge.py and backend/main.py expose local-only endpoints. POST /knowledge/documents requires X-Knowledge-Authorized set to 1 and either X-Source-Filename or X-Note-Title (percent-encoded UTF-8) with a raw body and matching Content-Type. New sources return 201, byte-identical repeats of the same format return the original metadata with 200. GET /knowledge/documents lists metadata, GET /knowledge/documents/{id} reads one record, DELETE on the same path removes it and associated chunks. POST /knowledge/search accepts query, top_k (1–10, default 5), document_ids (up to 100) and optional min_similarity (−1 to 1). No default cutoff has been calibrated. An empty ID list selects nothing. No direct external access, authentication, tenant isolation or automatic writing integration.
- backend/examples/knowledge_demo.py holds the synthetic demonstration. tests/backend/test_knowledge.py exercises the disposable database. Both Day 11 documents were updated. No new dependency or approximate index.

### Observations

Run in network-disabled Docker using the existing CPU image, 2 CPUs, 1 GiB application limit and a separate PostgreSQL container connected through a private Unix socket. These are individual elapsed observations including extraction, tokenization, inference and persistence for indexing, or lookup, query embedding and SQL for search.

| Source | Passages | Index time |
| --- | ---: | ---: |
| api.md, including first model load | 2 | 448.34 ms |
| Transactions | 1 | 13.68 ms |
| Workflow | 1 | 12.32 ms |
| Recovery | 1 | 12.58 ms |
| Containers | 1 | 11.91 ms |

Duplicate Containers returned the same UUID in 1.07 ms. Six stored vectors had dimension 384. The network question took 10.83 ms, database locks 8.40 ms and gardening 7.53 ms. The [learning walkthrough](day-11-learning-summary.md#batch-4--from-source-to-search-result) records the actual SQL and passages. After deletion of Containers and ordinary fixture database restart, four parents and five chunks remained. pg_column_size summed to 7,720 bytes for the five embedding values, excluding other columns and table overhead. Docker reported 21.12 MiB for the fixture database just after restart, a snapshot rather than peak usage.

Four focused integration tests passed. Three simultaneous same-process calls returned one parent and invoked the embedding batch once. Forced child insert failure rolled back the parent. Invalid outputs, incompatible revisions, empty selection, metadata, ordering of the relevant passages, threshold behavior in the demo, cascade, local permission checks, API operations and sanitized inference failure were covered. No full UI run or authenticated deployment claim.

### Reproduce on fresh disposable volumes only

Run from PowerShell at repository root with the approved model volume and images. The commands assume unused fixture names and empty data. The existing stopped fixture retains synthetic examples. Use a fresh pair of volume names and container name for a new run. Do not run the demo against application data.

```powershell
docker run -d --name pw11test-db --network none -e POSTGRES_USER=postwave -e POSTGRES_DB=pw11test -e POSTGRES_HOST_AUTH_METHOD=trust -v pw11test_socket:/var/run/postgresql -v pw11test_data:/var/lib/postgresql/data postwave-pgvector:16.15-0.8.2 postgres -c listen_addresses=
docker exec -u postgres pw11test-db pg_isready -U postwave -d pw11test
docker run --rm -i --network none --cpus 2 --memory 1g -e OPENBLAS_NUM_THREADS=1 -e TOKENIZERS_PARALLELISM=false -v postwave_minilm_1110a243:/models/minilm:ro --read-only --tmpfs /tmp:size=16m,noexec -v "${PWD}/backend:/app/backend:ro" -v pw11test_socket:/var/run/postgresql:ro -e POSTGRES_HOST=/var/run/postgresql -e POSTGRES_PASSWORD=socket-only -v "${PWD}/tests:/app/tests:ro" -e POSTGRES_DB=pw11test -e POSTWAVE_LOCAL_DRAFTS=1 postwave-day11-embed python -m alembic -c backend/alembic.ini upgrade head
docker run --rm -i --network none --cpus 2 --memory 1g -e OPENBLAS_NUM_THREADS=1 -e TOKENIZERS_PARALLELISM=false -v postwave_minilm_1110a243:/models/minilm:ro --read-only --tmpfs /tmp:size=16m,noexec -v "${PWD}/backend:/app/backend:ro" -v pw11test_socket:/var/run/postgresql:ro -e POSTGRES_HOST=/var/run/postgresql -e POSTGRES_PASSWORD=socket-only -v "${PWD}/tests:/app/tests:ro" -e POSTGRES_DB=pw11test -e POSTWAVE_LOCAL_DRAFTS=1 postwave-day11-embed python -m backend.examples.knowledge_demo
docker restart pw11test-db
docker exec -u postgres pw11test-db pg_isready -U postwave -d pw11test
docker run --rm -i --network none --cpus 2 --memory 1g -e OPENBLAS_NUM_THREADS=1 -e TOKENIZERS_PARALLELISM=false -v postwave_minilm_1110a243:/models/minilm:ro --read-only --tmpfs /tmp:size=16m,noexec -v "${PWD}/backend:/app/backend:ro" -v pw11test_socket:/var/run/postgresql:ro -e POSTGRES_HOST=/var/run/postgresql -e POSTGRES_PASSWORD=socket-only -v "${PWD}/tests:/app/tests:ro" -e POSTGRES_DB=pw11test -e POSTWAVE_LOCAL_DRAFTS=1 postwave-day11-embed python -m unittest tests.backend.test_knowledge -v
docker stop pw11test-db
```

Wait for readiness before each client phase. The disposable cluster uses local trust only with networking disabled and no TCP listener. Cutover used the existing Compose database credentials. Batch 4 complete, awaiting review.

## Batch 5 · Knowledge workspace and closure

The user approved the implementation and visual appearance for local commit. Day 12 remains out of scope.

### Interaction and architecture

The activated /knowledge route reuses the main layout, dock, existing geometric illustration, Geist typography, theme tokens, EnergizedSurface, native Modal and Button. The page shows one compact document list, local search and literal quoted passages. Phone layouts reserve a separate scroll area above the fixed dock. Controls remain available without animation. The command palette, mobile navigation and honeycomb now identify the destination as available. Unslop review favored the existing editorial hierarchy. The Day 2 Impeccable, Emil, Motion Primitives and React references in DESIGN.md informed the restrained transitions and shared modal. The Watermelon upload catalog served as a comparison. No component or package was installed.

Only Upload file opens the picker. Paste notes opens the native dialog. File metadata and custom titles are separate. Permission, byte and extraction limits remain server-enforced. The loader’s safe DocumentError and tokenizer InputError messages reach the dialog. Scans require external OCR. Users can cancel before submitting. During synchronous processing no percentage is shown and leaving the page may leave indexing running. The UI confirms success or identifies an existing document from the actual response. A failed deletion keeps the document and confirmation dialog. Details use the collection metadata, including source filename and extraction warnings.

Search is explicit and optional by document. The UI supplies the existing Batch 4 example value 0.30 through min_similarity. The API has no default threshold. The cutoff is a heuristic. The backend default top_k is five. No embeddings, scores or inferred confidence appear in the interface. Editing a query aborts stale browser reads. A source passage displays its original normalized syntax, including Markdown. No HTML interpretation, automatic library access or Studio integration.

### Integrated evidence

A separate Compose project pw11ui used the existing pgvector image, disposable pw11ui_postgres_data, successful application migration, CPU image with mounted backend source and read-only model, and Vite frontend with the installed dependencies. Keys were blank and networks internal. Playwright ran in the frontend network namespace using the existing postwave-day06-browser image. No package installation. The first browser pass needed a narrower locator because both an option and document row contained the same title. The phone inspection also identified a row behind the fixed dock. After correction the complete focused script passed with the overlap assertion.

- Uploaded api.md, confirmed indexing of two passages, repeated the upload without duplication, added a pasted note and TXT, searched with different wording, opened the source, restored focus, refreshed, scoped search and deleted the synthetic rows. Verified empty state before and after. Invalid extension and malformed PDF rejected. The gardening question yielded no match. Browser-intercepted 503 responses exercised search retry and failed deletion without hiding the row. Normal ingestion, retrieval and removal used the real API, local MiniLM and PostgreSQL. No writer or Judge requests.
- Seven directly affected backend tests passed (six loader tests and the local Knowledge endpoint case). The fixture used a private Docker socket. Vite production build passed with 1,630 modules, 339.33 kB JavaScript and 57.21 kB CSS before gzip. Existing Browserslist freshness warning left unchanged.
- Actual screenshots kept locally under docs/development/day-11-screenshots, excluded from Git. Both midnight-steel and warm-obsidian have desktop (1440 × 960) and mobile (390 × 844) PNGs. Chromium viewport evidence only. No physical phone or cross-browser claim.
- Integrated collection listing showed zero ONNX runtime mappings in the API worker. The same worker mapped the library after inference. Batch 3 concurrency checks established session identity reuse. Batch 4 checked zero checked-out connections during inference. No writer, Judge, refinement or Brand DNA behavior changed.

| Docker snapshot | Backend | Frontend | PostgreSQL | Combined |
| --- | ---: | ---: | ---: | ---: |
| Disposable stack, empty page | 124.2 MiB | 228.4 MiB | 44.75 MiB | 397.35 MiB |
| Disposable stack, after workflow | 268.3 MiB | 240.3 MiB | 49.27 MiB | 557.87 MiB |
| Normal stack, list only | 128.1 MiB | 275.3 MiB | 61.49 MiB | 464.89 MiB |

Post-workflow snapshot CPU was 0.15%, 5.85% and 1.93% respectively. These are point samples, excluding Chromium and one-shot migration. The largest observed backend cgroup peak was 462,053,376 bytes (440.65 MiB) across the integrated runs. The 1 GiB backend and 2 CPU limits applied to the verification and preview containers. The incremental process RSS gate uses the separate fresh-process measurement in Batch 3. No new system-wide capacity claim.

The disposable services were stopped with zero remaining fixture documents and chunks. The normal stack was started on 127.0.0.1:5173 using an invocation-only Compose override for the prebuilt CPU image, no reload, thread limits and existing frontend modules. All three services reported healthy. Listing returned 200 with zero documents and no model load. No production data writes in the browser workflow. Existing backup volume and original image retained.

### Reproduction

Use a fresh disposable stack with an empty collection for this script. It deletes its own three synthetic records. Never point it at the normal workspace. PowerShell at repository root, with the existing approved images and local environment:

```powershell
@'
services:
  backend:
    image: postwave-day11-embed
    cpus: 2
    mem_limit: 1g
    environment:
      OPENBLAS_NUM_THREADS: "1"
      TOKENIZERS_PARALLELISM: "false"
      HF_HUB_OFFLINE: "1"
      GEMINI_API_KEY: ""
      Gemini_API_Key: ""
      GROQ_API_KEY: ""
    command: ["python","-m","uvicorn","backend.main:app","--host","0.0.0.0","--port","8000","--no-access-log"]
  frontend:
    image: postwave-frontend
    command: ["npm","run","dev","--","--host","0.0.0.0","--port","5173","--strictPort"]
networks:
  default:
    internal: true
'@ | docker compose -p pw11ui -f compose.yaml -f - up -d --no-build --pull never --wait
docker run --rm --network container:pw11ui-frontend-1 -v "${PWD}/tests:/work/tests:ro" -v "${PWD}/docs/development/day-11-screenshots:/shots" postwave-day06-browser node /work/tests/browser/day11-knowledge.mjs
docker exec pw11ui-frontend-1 npm run build -- --outDir /tmp/knowledge-final
docker stop pw11ui-frontend-1 pw11ui-backend-1 pw11ui-db-1
```

### Limits and proposed scope

Local shared workspace only. Use synthetic sources until access controls exist. English-focused embeddings, extraction dependent on PDF text layers, bounded synchronous indexing, no editing, automatic re-index, folders or tags. The list fetches metadata in pages of 50 and paginates locally. A disconnected upload can finish server-side. Automatic RAG and factual verification remain outside this milestone.

Proposed commit: `feat: add local Knowledge Base ingestion and semantic search with MiniLM and pgvector`

Approved Day 11 inventory (42 paths, including this record). Excludes screenshots, model assets, environment files, credentials, database backups and temporary outputs.

```text
.dockerignore
.gitignore
README.md
backend/Dockerfile
backend/core/config.py
backend/examples/knowledge_demo.py
backend/examples/minilm_demo.py
backend/main.py
backend/migrations/env.py
backend/migrations/versions/0003_knowledge.py
backend/models/knowledge.py
backend/requirements-embeddings.lock
backend/requirements.txt
backend/routes/knowledge.py
backend/schemas/knowledge.py
backend/services/document_chunker.py
backend/services/document_loader.py
backend/services/embeddings.py
backend/services/knowledge.py
backend/services/minilm_assets.py
backend/services/pdf_worker.py
compose.yaml
docker/pgvector/Dockerfile
docs/ARCHITECTURE.md
docs/DESIGN.md
docs/PostWave_AI_Master_Roadmap.md
docs/development/day-11-learning-summary.md
docs/development/day-11.md
frontend/src/components/Knowledge.jsx
frontend/src/components/knowledge.css
frontend/src/components/layout/AppLayout.jsx
frontend/src/components/layout/CommandPalette.jsx
frontend/src/components/layout/MobileNavigation.jsx
frontend/src/components/layout/navigation.js
frontend/src/components/overview/Honeycomb.jsx
frontend/src/lib/knowledge.js
scripts/acquire_minilm.py
tests/backend/test_document_chunker.py
tests/backend/test_document_loader.py
tests/backend/test_embeddings.py
tests/backend/test_knowledge.py
tests/browser/day11-knowledge.mjs
```
