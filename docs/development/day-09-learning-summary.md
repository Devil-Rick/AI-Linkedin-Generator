# Day 9 learning · Batch 0

Today changes the design record only. Studio currently behaves like a notebook that disappears when the browser refreshes. The database gives the notebook a stable identity. A candidate is an original page; a revision records what the writer chose to keep at a particular save.

## Walk through the existing save inputs

Actual lines from frontend/src/App.jsx:

```js
const input = { learning_text: idea.trim(), style, audience: audience.trim() };
```

This captures the request before awaiting generation or review. The writer may later change the audience. Saving only the latest form would misdescribe the original generation.

```js
result.sourceKey = sourceKey;
result.brief = input;
```

The first assignment associates the response with the source context used by Studio. The second retains the actual submitted brief. Persist that structured brief so reopening does not require another model call.

```js
setPost(result.post); setComparison(result); setCurrentReview(null);
setSelectedId(result.selected_candidate_id);
```

The first line puts editable text and original output in separate React state and clears the previous manual review. The second selects a candidate within this comparison. Another generation can also return draft-a, so a database relationship must include the parent draft.

## From explicit Save to durable storage

Studio snapshot → validated CRUD request → service transaction → repository statements → commit → response with database version → React reconciles the acknowledged snapshot. A named Docker volume holds the database files across container replacements. An engine manages connections, a pool lends them, and a session groups work for one request. A commit makes the related writes durable together; rollback discards the failed unit. Alembic records how to evolve the schema.

Proposed SQL and ORM equivalents, not implemented:

```sql
UPDATE drafts SET title = :title, version = version + 1, updated_at = now()
WHERE id = :id AND version = :expected RETURNING version;
```

```python
stmt = (
    update(Draft)
    .where(Draft.id == draft_id, Draft.version == expected)
    .values(title=title, version=Draft.version + 1, updated_at=func.now())
    .returning(Draft.version)
)
```

update selects the table; where compares the identity and last observed version; values applies the rename and increments the stored version; returning supplies the new version within the transaction. With two tabs starting at version 4, only the first rename can advance it to 5. A primary key identifies a row; a foreign key prevents a revision from pointing to a missing draft. Child tables avoid repeating candidate text in every revision. JSONB suits a validated nested scorecard that is read together. The design record covers alternative storage and session choices.

1. Why save the original brief when the current audience also exists in Studio?
2. What should tab B display if tab A saves version 5 while B is editing version 4?
3. What should happen to the draft row if inserting its initial revision fails?

## Batch 1 · Follow one connection

Imagine saving two related changes: a draft and its first revision. A transaction lets the database accept them together. This batch practices with two synthetic labels and a temporary table before introducing real draft records.

| Concept | Example in PostWave |
|---|---|
| PostgreSQL server, database, schema, table | One running server manages databases. Inside the postwave database, schemas group named objects. A table holds rows with defined columns. The demo uses the connection-private temporary schema and a one-column table. |
| Container and volume | The db container runs the server process. The postgres_data volume holds its database files independently of the container identity. |
| Network and URL | From backend, db resolves on the shared internal network. localhost would reach backend itself. A URL identifies driver, user, password, host, port and database. URL.create receives these separately so characters such as @ stay part of the password. |
| Driver, engine, connection | Psycopg speaks the PostgreSQL protocol. An Engine manages access to the server. A connection is an actual conversation with PostgreSQL. |
| Pool | Returning a connection makes it available to the next request. Each backend process retains up to three idle connections and permits two extra concurrent checkouts. The pool starts empty. |
| Session and sessionmaker | A Session tracks one unit of database work. sessionmaker is the reusable constructor. Two requests get separate sessions even if they eventually reuse the same pooled connection. |
| Dependency injection | A future synchronous FastAPI handler can declare Depends(get_session). FastAPI runs the generator to yield a session, then resumes cleanup when the handler finishes or raises. |
| Sync and async | Psycopg calls here block their calling thread while waiting. Future synchronous CRUD handlers use the FastAPI worker pool. Existing async provider workflows continue separately. |

### Read the implementation in execution order

1. In core/config.py, database_url reads POSTGRES_PASSWORD on demand. The missing-password branch raises a configuration error without echoing input. URL.create builds a structured driver URL from individual fields.
2. In core/database.py, make_engine calls create_engine. pool_pre_ping checks reused connections before lending them out. connect_timeout bounds connection establishment. hide_parameters suppresses bound values in SQLAlchemy diagnostic output.
3. database_lifespan creates the process engine on startup and assigns sessionmaker(engine) to app.state.sessions. Neither operation opens a socket. The yield spans the application lifetime. The finally block calls dispose in a worker thread to close idle physical connections during shutdown.
4. get_session enters the Session context manager and yields that instance. Leaving the with statement closes it on success or failure, releases resources and rolls back unfinished work. The future write service chooses when to commit.
5. The example holds one physical connection across multiple transactions so PostgreSQL keeps the same temporary schema. Session(connection) binds its work to that connection.

Actual transaction body from backend/examples/database_session.py:

```python
with session.begin():
    session.execute(text("CREATE TEMP TABLE demo_entry (label text NOT NULL)"))
    insert = text("INSERT INTO pg_temp.demo_entry VALUES (:label)")
    session.execute(insert, {"label": "kept"})
session.execute(insert, {"label": "undone"})
session.rollback()
```

The first line opens a transaction. The second creates the private table. The third names a parameter; the fourth passes its value separately. Leaving begin normally commits both operations. The fifth starts new work in a second transaction. The final line cancels only that transaction. A subsequent SELECT sees kept. Closing the session and connection returns the checkout; disposing the pool ends the physical connection and PostgreSQL discards the temporary table.

1. Why can the backend reach db even though your laptop has no published PostgreSQL port?
2. If a handler raises after an INSERT and before commit, what do close and rollback do?
3. Why can one engine serve many simultaneous requests while each needs its own Session?

## Batch 2 · A draft and its history

Imagine a writer saves a generated paragraph and then rewrites the opening line. The current editor contains the rewrite; the original candidate still contains the paragraph the model produced. A review of the original can explain its strengths even after it stops applying to the editor. Each fact has its own row or snapshot.

| Ordinary example | Implementation |
|---|---|
| A catalog describes which records exist. | DeclarativeBase collects the four table mappings in Base.metadata. Alembic compares this description with PostgreSQL. |
| A stable receipt number identifies one purchase. | Each table has its own UUID primary key. A UUID identifies the row regardless of title, list order or provider. |
| A page belongs to a notebook. | A non-null child draft_id foreign key requires an existing draft. relationship lets Python traverse the objects. back_populates pairs the two directions. |
| Two notebooks can both have a page 1. | UNIQUE(draft_id, number) permits revision 1 in each draft, while rejecting a duplicate in the same draft. A CHECK rejects zero or negative numbers. |
| A sorted catalog makes the latest entries easy to find. | The (updated_at, id) B-tree can serve a descending library list. It adds storage and write cost, so there is no index for every editor field. |
| Keep a marked-up scorecard together. | JSONB stores the existing nested scores and feedback in one value. Scalar UUIDs, timestamps, slots and version remain individual SQL columns. |

### Read the model declarations

```python
class Base(DeclarativeBase):
    pass
```

The first line creates the registry and shared metadata. The empty body adds no inherited business fields. Pydantic validates data crossing an application boundary. An ORM model describes a stored row, its keys and relationships. DraftReview uses CandidateReview.model_validate(value).model_dump() to validate the existing scorecard and return JSON-compatible fields.

```python
id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
draft_id: Mapped[UUID] = mapped_column(ForeignKey("drafts.id", ondelete="CASCADE"))
draft: Mapped[Draft] = relationship(back_populates="candidates", foreign_keys=[draft_id])
```

Line 1 associates Python UUID with PostgreSQL uuid. mapped_column defines the primary key; SQLAlchemy calls uuid4 for each new row. Line 2 stores the parent UUID; PostgreSQL deletes the child when the parent is deleted. Line 3 provides candidate.draft and pairs it with draft.candidates. The explicit foreign_keys selects the ownership path because selection also connects these tables. passive_deletes="all" on the parent leaves child deletion to PostgreSQL even when children are loaded. A Python datetime maps explicitly to a timezone-aware column; dict maps explicitly to JSONB.

Equivalent SQL fragments from the candidate and selection definitions:

```sql
draft_id uuid NOT NULL REFERENCES drafts(id) ON DELETE CASCADE,
UNIQUE (draft_id, slot),
UNIQUE (draft_id, ordinal)
```

```sql
ALTER TABLE drafts ADD CONSTRAINT fk_draft_selection
FOREIGN KEY (id, selected_slot) REFERENCES draft_candidates(draft_id, slot)
DEFERRABLE INITIALLY DEFERRED;
```

Checking the pair prevents draft A from selecting a slot that exists only on draft B. Deferral lets the parent row and selected candidate be inserted during the same transaction; commit requires both to agree.

### Read the migration lifecycle

1. env.py imports Base from the module defining all four classes. create_engine(database_url(), poolclass=pool.NullPool) uses the same settings as the backend and opens a short-lived migration connection.
2. context.configure supplies the live connection and target_metadata=Base.metadata. context.begin_transaction wraps execution; context.run_migrations applies pending revision functions.
3. Revision 0001 has down_revision=None. This identifies the first step in the migration chain. Alembic records the installed step in alembic_version.
4. upgrade creates drafts and their modified-time index, creates candidates, then adds the circular selection key explicitly. It creates revisions before reviews, then the review lookup index. A failed PostgreSQL migration rolls back its transactional DDL.
5. downgrade reverses those dependencies, removing reviews and revisions before candidates, and removing the selection key before either end disappears. A downgrade that drops tables loses their rows. Use the lab commands in the implementation record to practice.
6. Autogeneration proposes operations from schema differences. A clean check after migration supplies drift evidence; the synthetic exercise separately verifies behavior such as rejection at a deferred constraint boundary.

1. Why does selecting a candidate require two columns in the foreign key?
2. If the audience changes while the paragraph stays identical, which stored fields determine whether a review applies?
3. Why must the downgrade remove the selection constraint before dropping candidates?

## Batch 3 · Saving a complete writing session

Imagine pressing Save twice because the first response disappeared. Both requests describe the same notebook entry. A creation key identifies that one save intention. Now imagine editing the entry from two tabs: a version number tells the second tab that the stored entry has changed since it was opened. These solve different problems.

**Follow a save.** FastAPI validates the JSON against CreateDraft. Pydantic represents what the caller may send, including a partly completed manual form. Depends(get_session) supplies a fresh SQLAlchemy Session. The route delegates to the service, which decides what the save means. The repository expresses database queries in terms of mapped rows. The service returns a Detail contract, keeping internal digests and ownership machinery out of the response.

Actual insert logic from repositories/drafts.py:

```python
statement = insert(Draft).values(**values).on_conflict_do_nothing(index_elements=[Draft.create_key])
return session.scalar(statement.returning(Draft.id))
```

The first line builds a parameterized PostgreSQL insert and names the unique retry key as its conflict target. The second executes the statement and receives the new UUID, or None when an existing row won. Two simultaneous requests cannot both win. The service compares a stable digest of the validated initial payload with the stored digest. It returns the existing detail for a match and 409 for conflicting content, even if the draft has been edited since creation.

Equivalent SQL, showing the key clauses:

```sql
INSERT INTO drafts (...) VALUES (...) ON CONFLICT (create_key) DO NOTHING RETURNING id;
UPDATE drafts SET title = :title, version = version + 1, updated_at = now()
WHERE id = :id AND version = :expected RETURNING id;
DELETE FROM drafts WHERE id = :id AND version = :expected RETURNING id;
```

**Read the transaction.** In services/drafts.py, with session.begin() opens one transaction. session.add queues child objects. session.flush() sends pending SQL so later child foreign keys can reference those rows. A flush can still be undone. Exiting begin normally calls commit; an exception calls rollback, including after an earlier successful flush. Python exits the context before delivering a return value. This is why the repository never commits the parent separately.

**Read an edit.** change first obtains the parent row for update. It compares the expected version and computes actually changed fields so repeated saves can return the existing state. conditional_update uses update(Draft).where(Draft.id == draft_id, Draft.version == version); both conditions are part of the database write. values applies only the changes and increments Draft.version. returning(Draft.id) reports whether a row changed. The same transaction reads the highest revision and appends the next number for content, form or selection changes. A rename skips that append. On conflict the caller keeps its local text and gets the current saved version.

**Read a page.** list_page selects summary columns and the applicable review status. A bound substring filter checks title or editor text; autoescape makes a typed percent sign literal. ORDER BY updated_at DESC, id DESC resolves ties. OFFSET skips earlier rows; LIMIT requests one extra row to determine has_more. One SQL statement serves the whole page. Detail reads fetch candidates and original feedback separately for the single requested draft.

**Read the review.** matching_reviews filters on draft identity, exact text and a JSONB brief built from the current source, style and audience. The newest matching snapshot can be shown. If only older, nonmatching reviews exist, the response reports stale and current_review is null. The complete original comparison remains available for inspecting candidates.

**Read the HTTP result.** A 201 means a new draft committed, 200 carries a successful read/update/retry, and 204 confirms deletion. A 409 asks the caller to resolve conflicting state. A 422 identifies invalid input, 404 a missing resource, and 503 a storage failure. A request ID ties the response to payload-free request logs. See the implementation record for complete example requests.

1. Why is a SELECT for the retry key followed by a plain INSERT insufficient when two clients save simultaneously?
2. If a candidate INSERT succeeds and the revision write fails, what determines whether the candidate survives?
3. A writer edits only the audience. Which version, revision and review fields should change?

## Batch 4 · Keeping the editor and database in sync

Imagine handing an editor a printed page, then adding a sentence to your notebook while they file the page. Their confirmation covers the printed page. Your notebook still has one unsaved sentence. Studio models that distinction with a submitted snapshot and the live React session.

**Local and server state.** The textarea needs an immediate local value for typing. PostgreSQL owns the last committed version. capture in drafts.js builds a persistence payload from current form and editor, original generation brief/comparison, selection and manual review. Temporary image URLs are omitted. The stable database UUID identifies the document through renames. The version identifies which committed state the writer last saw.

**Read the save path.** Actual lines from useDraftStorage.js:

```js
const signature = JSON.stringify(snapshot);
latest.current = signature;
```

The first line captures the values for this render. The second makes the latest render visible to the completion of an earlier async request. save stores a controller synchronously, closing the window where a second click could send another create. The first POST freezes its full body and create_key. If the response disappears, retry sends that same body. Once the ID is known, any subsequent edits can be PATCHed with expected_version. The signature comparison detects a newer local edit without copying the server response into the editor.

```js
target.version = detail.version; target.saved = signature;
```

After a successful update the first assignment records the version for the next conditional write. The second records exactly which snapshot committed. A 409 leaves the editor untouched. The user can inspect the latest saved version after deciding what to do with unsaved work.

**Read the Library path.** listDrafts sends GET with q, offset and limit. A 180ms pause coalesces fast typing. The effect cleanup cancels the timer and aborts the old request, so a slow previous search cannot replace the latest list. Rename sends a versioned PATCH. Delete shows a native confirmation dialog before sending the versioned DELETE. Only the server acknowledgment updates the displayed results.

**Read restoration.** open starts a new AbortController and cancels the preceding lookup. After readDraft completes, it checks the controller and originating route. It resets previous generation tickets and preview URLs, then fills the existing Studio setters from the stored fields. adopt records the saved ID, version and signature. Rehydrating a candidate uses its original generation brief; the live form may now describe another audience. The feedback selector compares exact text and brief before using a saved assessment.

**Protecting work.** guard runs before replacing a session. Cancel keeps it in place. Continue without saving runs the requested replacement. Save changes waits for the committed snapshot and proceeds only if the current editor still matches. Navigation to another page that keeps the Studio mounted needs no prompt.

1. Why must a retry after a lost creation response reuse both the key and its original payload?
2. A save finishes after the writer adds another sentence. Which version should the next PATCH send, and what should the status say?
3. Why does opening a generated draft need both the stored generation brief and the current form?

## Day 9 consolidated walkthrough · Restoring a saved page

Imagine revising a paragraph three times, then deciding the first opening was stronger. Copying page one onto a fourth page keeps the second and third attempts available. Renaming the notebook is separate. This explains why the database version can advance while the revision number stays the same.

```mermaid
erDiagram
    drafts ||--o{ draft_candidates : owns
    drafts ||--o{ draft_reviews : owns
    drafts ||--o{ draft_revisions : owns
    draft_candidates o|--o| drafts : selected_by
    draft_candidates o|--o{ draft_revisions : selected_in
    draft_candidates o|--o{ draft_reviews : evaluated_in
    draft_revisions o|--o{ draft_reviews : evaluated_in
```

The earlier sections build this diagram from PostgreSQL rows, Docker volumes and networking, engine pooling, Sessions, ORM metadata, JSONB snapshots, constraints, indexes and Alembic. Follow one action through all those layers:

1. DraftHistory requests a page of metadata. Selecting an ID fetches one read-only snapshot. The live textarea still belongs to React. Confirm restore sends the current database version.
2. Vite forwards the request to FastAPI. UUID parsing and RestoreRequest validate identity and version. Depends(get_session) supplies a fresh Session. The service enters transaction(session), which commits on normal exit and rolls back on failure.
3. The repository borrows a pooled connection when the first query runs. PostgreSQL locates the draft by primary key and holds a row lock. A competing writer must wait. The expected version still matters because the other tab may have committed before the lock was acquired.
4. The composite ownership check uses both IDs. The equivalent SQL for the read and write sequence is shown below.
5. PostgreSQL stores the transaction on the named volume. The service builds detail while the session is open. The transaction commits before FastAPI sends the response. Session cleanup releases the connection. Studio hydrates the returned values and records the new clean snapshot.

```sql
SELECT * FROM drafts WHERE id = :draft_id FOR UPDATE;
SELECT * FROM draft_revisions WHERE draft_id = :draft_id AND id = :revision_id;
UPDATE drafts SET editor_text = :text, current_source = :source, audience = :audience,
  style = :style, selected_slot = :slot, version = version + 1, updated_at = now()
WHERE id = :draft_id AND version = :expected RETURNING id;
INSERT INTO draft_revisions (id, draft_id, number, editor_text, form_snapshot, selected_slot, origin)
VALUES (:id, :draft_id, :next_number, :text, :form, :slot, 'restore');
SELECT * FROM draft_reviews WHERE draft_id = :draft_id AND reviewed_text = :text
  AND reviewed_brief = CAST(:brief AS jsonb) ORDER BY created_at DESC LIMIT 1;
```

The last query illustrates the applicability filter. The repository also breaks timestamp ties by manual review, selected candidate and UUID. A score for founders becomes stale when the audience changes to students, even when the words are identical.

From backend/services/drafts.py:

```python
old = snapshot(session, draft_id, revision_id)
values = dict(editor_text=old.editor_text, selected_slot=old.selected_slot, **form_values(old.form))
if any(getattr(draft, key) != value for key, value in values.items()):
    if repo.conditional_update(session, draft_id, version, values) is None:
        conflict(draft)
    number = repo.latest_revision(session, draft_id).number + 1
    repo.add_revision(session, draft, saved_form(draft), number, "restore")
    session.flush()
return detail(session, draft)
```

The first line checks membership and validates the stored form. The second enumerates exactly what can be restored. The third skips duplicate state. The next two require a matching version at write time. The sixth allocates the next number under the parent lock. The seventh queues a fresh immutable snapshot. The eighth sends the INSERT inside the transaction. The last line reads the complete state and recomputes feedback applicability. The surrounding transaction owns the final commit.

1. Why can revision 4 belong to draft version 7?
2. What happens if a second tab renames the draft between preview and confirmation?
3. Why must the service compare both the stored brief and text before returning feedback?
