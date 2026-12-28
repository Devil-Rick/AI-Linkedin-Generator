import { useEffect, useRef, useState } from "react";
import { Search } from "lucide-react";
import Button from "./ui/Button";
import { Input } from "./ui/Field";
import Modal from "./layout/Modal";
import { deleteDraft, listDrafts, updateDraft } from "../lib/drafts";
import "./draft-library.css";

const limit = 8;
const statuses = { reviewed: "Reviewed", unreviewed: "Unreviewed", stale: "Review outdated", unavailable: "Review unavailable" };
const date = new Intl.DateTimeFormat(undefined, { dateStyle:"medium", timeStyle:"short" });

export default function DraftLibrary({ onOpen, onChanged, opening, openError }) {
  const [query, setQuery] = useState("");
  const [offset, setOffset] = useState(0);
  const [reload, setReload] = useState(0);
  const [page, setPage] = useState(null);
  const [error, setError] = useState("");
  const [action, setAction] = useState(null);
  const [title, setTitle] = useState("");
  const [problem, setProblem] = useState("");
  const saving = useRef(false);
  const [pending, setPending] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    setPage(null); setError("");
    const timer = setTimeout(async () => {
      try {
        const result = await listDrafts(query, offset, limit, controller.signal);
        if (!controller.signal.aborted) {
          if (offset && !result.items.length) setOffset(Math.max(0,offset-limit));
          else setPage(result);
        }
      } catch (err) { if (!controller.signal.aborted) setError(err.message); }
    }, 180);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [query, offset, reload]);
  function choose(kind, item) { setTitle(item.title); setProblem(""); setAction({kind,item}); }
  async function commit(e) {
    e.preventDefault();
    if (saving.current) return;
    saving.current = true; setPending(true);
    const {kind,item} = action;
    try {
      const result = kind === "Rename" ? await updateDraft(item.id,{expected_version:item.version,title:title.trim()})
        : await deleteDraft(item.id,item.version);
      onChanged(item, result); setAction(null); setReload(i=>i+1);
    } catch (err) { setProblem(err.message); setReload(i=>i+1); }
    finally { saving.current=false; setPending(false); }
  }
  return <section className="draft-library">
    <h1>Draft Library</h1>
    <label className="library-search"><Search size={18}/><input type="search" aria-label="Search drafts" placeholder="Search titles and draft text" maxLength={160}
      value={query} onChange={e=>{setQuery(e.target.value);setOffset(0);}}/></label>
    {(openError || error) && <p role="alert">{openError || error} {error && <Button onClick={()=>setReload(i=>i+1)}>Retry</Button>}</p>}
    {opening && <p role="status">Opening draft…</p>}
    {!page && !error && <p role="status">Loading drafts…</p>}
    {page && !page.items.length && <p>{query ? "No drafts match your search." : "Your library is empty. Save a draft in Studio to find it here."}</p>}
    {page?.items.map(item=><article key={item.id} className="library-row">
      <div><h2>{item.title}</h2><p>{item.preview}</p><small><time dateTime={item.updated_at}>{date.format(new Date(item.updated_at))}</time> · {statuses[item.review_state]}</small></div>
      <div className="library-actions"><Button size="sm" onClick={()=>onOpen(item.id)}>Open in Studio</Button><Button size="sm" variant="ghost" onClick={()=>choose("Rename",item)}>Rename</Button><Button size="sm" variant="ghost" onClick={()=>choose("Delete",item)}>Delete</Button></div>
    </article>)}
    {page && (offset>0 || page.has_more) && <nav aria-label="Draft pages"><Button disabled={!offset} onClick={()=>setOffset(offset-limit)}>Previous</Button> <span>Page {offset/limit+1}</span> <Button disabled={!page.has_more} onClick={()=>setOffset(offset+limit)}>Next</Button></nav>}
    <Modal open={!!action} label={action?.kind+" draft"} onClose={()=>!pending&&setAction(null)} className="command-dialog brief-dialog">
      {action && <form className="brief-confirm" onSubmit={commit}><h2>{action.kind} draft</h2>
        {action.kind==="Rename" ? <label>Draft title<Input autoFocus value={title} maxLength={160} onChange={e=>setTitle(e.target.value)}/></label>
          : <p>Delete “{action.item.title}” and its saved history?</p>}
        {problem && <p role="alert">{problem}</p>}
        <div className="brief-actions"><Button autoFocus={action.kind==="Delete"} disabled={pending} onClick={()=>setAction(null)}>Cancel</Button>
          <Button variant="primary" type="submit" disabled={pending || !title.trim()}>{action.kind}</Button></div></form>}
    </Modal>
  </section>;
}
