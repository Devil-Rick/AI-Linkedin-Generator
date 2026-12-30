import { useEffect, useRef, useState } from "react";
import { ArrowRight, ChevronRight, FileCode2, FileText, NotebookPen, Search, Trash2, Upload, X } from "lucide-react";
import { addDocument, collection, findPassages, removeDocument, validateFile } from "../lib/knowledge";
import Modal from "./layout/Modal";
import Button from "./ui/Button";
import EnergizedSurface from "./ui/EnergizedSurface";
import GeometricIllustration from "./overview/GeometricIllustration";
import "./knowledge.css";

const formats = { md: "Markdown", note: "Note", pdf: "PDF", txt: "TXT" };
const date = new Intl.DateTimeFormat(undefined, { dateStyle: "medium" });
const count = n => n + (n === 1 ? " passage" : " passages");

function DocumentDialog({ item, close, saved, deleted }) {
  const [title, setTitle] = useState(item.file?.name.replace(/\.[^.]+$/, "") || "");
  const [note, setNote] = useState("");
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const { file, doc } = item;
  const label = doc ? (confirm ? "Delete document?" : "Document details") : file ? "Add document" : "Paste notes";

  async function submit(event) {
    event.preventDefault();
    if (busy) return;
    if (!doc && (!title.trim() || (!file && !note.trim()))) return setError("Add a title and usable text.");
    if (!file && [...note].length > 100000) return setError("Shorten your note to 100,000 characters.");
    setBusy(true);
    setError("");
    try {
      if (doc) {
        await removeDocument(doc.id);
        deleted(doc);
      } else {
        saved(await addDocument(file, title.trim(), note));
      }
    } catch (failure) {
      setError(failure.message);
      setBusy(false);
    }
  }

  return <Modal open label={label} className="command-dialog brief-dialog kb-dialog" onClose={() => !busy && close()}>
    <div className="kb-body">
      <header><h2>{label}</h2><Button size="icon" variant="ghost" aria-label="Close" disabled={busy} onClick={close}><X size={18}/></Button></header>
      {doc && <><strong>{doc.title}</strong>
        {confirm ? <p>This permanently removes the document and its passages. Saved drafts and revisions remain, but their original sources may become unavailable. Deletion does not erase generated text or information already sent to providers.</p> :
          <><dl>{[["Format", formats[doc.source]], ["File", doc.filename], ["Added", date.format(new Date(doc.created_at))],
            ["Indexed", count(doc.chunk_count)], ["Size", doc.byte_count.toLocaleString() + " bytes"]].map(([name,value]) =>
              value && <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>
          {doc.warnings.map(message => <p key={message}>{message}</p>)}
          <Button className="kb-danger" onClick={() => setConfirm(true)}><Trash2 size={16}/>Delete document</Button></>}
      </>}
      {(!doc || confirm) && <form onSubmit={submit}>
        {!doc && <>
          {file && <p>{file.name} · {file.size.toLocaleString()} bytes</p>}
          <label>Document title<input required maxLength={160} value={title} disabled={busy} onChange={e => setTitle(e.target.value)}/></label>
          {!file && <label>Notes<textarea required rows={7} value={note} disabled={busy} onChange={e => setNote(e.target.value)} placeholder="Paste your notes here…"/></label>}
          <p>Up to 100,000 characters. Stored and searched locally.</p>
          <label className="kb-check"><input type="checkbox" required disabled={busy}/>I have permission to use this content.</label>
        </>}
        {error && <p role="alert">{error}</p>}
        {busy && <p role="status">{doc ? "Deleting…" : "Adding and indexing… Leaving this page may not stop indexing."}</p>}
        <footer><Button disabled={busy} onClick={close}>Cancel</Button>
          <Button type="submit" disabled={busy} variant={doc ? "secondary" : "primary"} className={doc ? "kb-danger" : ""}>
            {doc ? "Confirm deletion" : "Add to collection"}
          </Button></footer>
      </form>}
    </div>
  </Modal>;
}

export default function Knowledge() {
  const picker = useRef(null);
  const search = useRef(null);
  const [docs, setDocs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [retry, setRetry] = useState(0);
  const [failed, setFailed] = useState("");
  const [message, setMessage] = useState("");
  const [dialog, setDialog] = useState(null);
  const [query, setQuery] = useState("");
  const [scope, setScope] = useState("");
  const [results, setResults] = useState(null);
  const [searchError, setSearchError] = useState("");
  const [pending, setPending] = useState(false);
  const [page, setPage] = useState(0);
  const limit = 8;

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setFailed("");
    collection(controller.signal).then(rows => {
      if (!controller.signal.aborted) setDocs(rows);
    }).catch(error => {
      if (!controller.signal.aborted) setFailed(error.message);
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => { controller.abort(); search.current?.abort(); };
  }, [retry]);

  function clearSearch() {
    search.current?.abort();
    setPending(false);
    setResults(null);
    setSearchError("");
    setMessage("");
  }

  async function submit(event) {
    event.preventDefault();
    if (!query.trim() || pending) return;
    clearSearch();
    const controller = new AbortController();
    search.current = controller;
    setPending(true);
    try {
      const { data } = await findPassages(query.trim(), scope, controller.signal);
      if (!controller.signal.aborted) setResults(data);
    } catch (error) {
      if (!controller.signal.aborted) setSearchError(error.message);
    } finally {
      if (!controller.signal.aborted) setPending(false);
    }
  }

  function saved({ data, created }) {
    clearSearch();
    setDocs(rows => [data, ...rows.filter(row => row.id !== data.id)]);
    setPage(0);
    setMessage(created ? data.title + " indexed · " + count(data.chunk_count) : data.title + " is already in your collection.");
    setDialog(null);
  }

  function deleted(doc) {
    clearSearch();
    if (scope === doc.id) setScope("");
    setDocs(rows => rows.filter(row => row.id !== doc.id));
    setPage(0);
    setMessage(doc.title + " deleted.");
    setDialog(null);
  }

  const disabled = loading || Boolean(failed);
  return <section className="kb" aria-labelledby="kb-title">
    <header className="kb-head">
      <div><h1 id="kb-title">Knowledge Base</h1><p>Find passages in your local documents and notes.</p></div>
      <div className="kb-actions">
        <input hidden type="file" accept=".txt,.md,.pdf" ref={picker} onChange={event => {
          const file = event.target.files[0];
          event.target.value = "";
          if (!file) return;
          const warning = validateFile(file);
          setMessage(warning);
          if (!warning) setDialog({ file });
        }}/>
        <Button disabled={disabled} onClick={() => setDialog({})}><NotebookPen size={17}/>Paste notes</Button>
        <Button variant="primary" disabled={disabled} onClick={() => picker.current.click()}><Upload size={17}/>Upload file</Button>
      </div>
    </header>
    <p className="kb-hint">TXT, Markdown or text-based PDF · 5 MiB per file · 50 PDF pages · 100,000 characters</p>
    {message && <p className="kb-message" role="status">{message}</p>}
    {failed && <div role="alert">{failed} <Button onClick={() => setRetry(n => n+1)}>Retry</Button></div>}
    {loading && <p role="status">Loading documents…</p>}
    {!disabled && !docs.length && <div className="kb-empty">
      <GeometricIllustration kind="knowledge"/><h2>Your collection is empty</h2>
      <p>Upload a project document or paste a note to search it by meaning.</p>
    </div>}
    {!!docs.length && <>
      <form className="kb-search energized-surface" onSubmit={submit} role="search">
        <EnergizedSurface/>
        <label><Search size={21}/><input aria-label="Search passages" placeholder="Ask about your documents" value={query}
          maxLength={1000} onChange={e => { clearSearch(); setQuery(e.target.value); }}/></label>
        <select aria-label="Search within" value={scope} onChange={e => { clearSearch(); setScope(e.target.value); }}>
          <option value="">All documents</option>
          {docs.map(doc => <option key={doc.id} value={doc.id}>{doc.title}</option>)}
        </select>
        <Button type="submit" disabled={pending || !query.trim()}>{pending ? "Searching…" : "Search"}<ArrowRight size={16}/></Button>
      </form>
      {searchError && <p role="alert">{searchError}</p>}
      {results && <section className="kb-results" aria-live="polite">
        <header><h2>{results.length ? "Matching passages" : "No relevant passages"}</h2>
          <Button variant="ghost" size="sm" onClick={() => { clearSearch(); setQuery(""); }}>Clear search</Button></header>
        {!results.length && <p>Try different wording or search all documents.</p>}
        {results.map(hit => <article key={hit.chunk_id}>
          <button onClick={() => {
            const doc = docs.find(row => row.id === hit.document_id);
            if (doc) setDialog({ doc });
            else setSearchError("The collection changed. Refresh this page to see current documents.");
          }}>
            {hit.title}<ChevronRight size={15}/></button>
          <small>{[...hit.headings, hit.page && "Page " + hit.page].filter(Boolean).join(" / ")}</small>
          <blockquote>{hit.text}</blockquote>
        </article>)}
      </section>}
      <section className="kb-list"><h2>Documents</h2>
        <div className="kb-columns" aria-hidden="true"><span>Title</span><span>Format</span><span>Added</span><span>Passages</span></div>
        {docs.slice(page*limit, (page+1)*limit).map(doc => {
          const Icon = doc.source === "note" ? NotebookPen : doc.source === "md" ? FileCode2 : FileText;
          return <button key={doc.id} className="kb-row" onClick={() => setDialog({ doc })}>
            <strong><Icon size={19}/>{doc.title}</strong><span>{formats[doc.source]}</span>
            <span>{date.format(new Date(doc.created_at))}</span><span>{doc.chunk_count}<i>{doc.chunk_count === 1 ? " passage" : " passages"}</i></span>
            <ChevronRight size={17}/>
          </button>;
        })}
        {docs.length > limit && <footer><Button disabled={!page} onClick={() => setPage(page-1)}>Previous</Button>
          <span>{page+1} / {Math.ceil(docs.length/limit)}</span><Button disabled={(page+1)*limit >= docs.length} onClick={() => setPage(page+1)}>Next</Button></footer>}
      </section>
    </>}
    {dialog && <DocumentDialog item={dialog} close={() => setDialog(null)} saved={saved} deleted={deleted}/>}
  </section>;
}
