import { useEffect, useState } from "react";
import { collection, originalPassages } from "../../lib/knowledge";
import { Select } from "../ui/Field";
import Button from "../ui/Button";
import "./studio-knowledge.css";

export const knowledgeOff = { enabled: false, ids: null };
export const invalidScope = scope => scope.enabled && scope.ids !== null &&
  (!scope.ids.length || scope.ids.length > 100 || !scope.ready);

export function KnowledgeControl({ scope, change }) {
  const [docs, setDocs] = useState(null);
  const [failed, setFailed] = useState(false);
  const selected = scope.ids !== null;
  useEffect(() => {
    if (!scope.enabled || !selected) return;
    const controller = new AbortController();
    setDocs(null);
    setFailed(false);
    change(old => ({ ...old, ready: false }));
    collection(controller.signal).then(items => {
      if (controller.signal.aborted) return;
      setDocs(items);
      change(old => ({ ...old, ready: true, ids: old.ids.filter(id => items.some(d => d.id === id)) }));
    }).catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, [scope.enabled, selected, change, scope.reload]);

  return <div className="dna-studio studio-knowledge">
    <label className="dna-check"><input type="checkbox" checked={scope.enabled} aria-describedby="knowledge-consent"
      onChange={e => change({ ...scope, enabled: e.target.checked, ready: false })}/>Use Knowledge Base</label>
    <p id="knowledge-consent">{!scope.enabled && "Off. "}Enabling sends matching passages to Gemini and Groq for writing and to Gemini for judging.</p>
    {scope.enabled && <>
      <Select aria-label="Knowledge sources" value={selected ? "some" : "all"}
        onChange={e => change({ enabled: true, ids: e.target.value === "all" ? null : [], ready: false })}>
        <option value="all">All documents</option><option value="some">Selected documents</option>
      </Select>
      {selected && <div role="group" aria-label="Choose documents" className="source-options">
        {failed ? "Collection unavailable. Reopen this selection to retry." : !docs ? "Loading documents…" :
          !docs.length ? "Your collection is empty." : docs.map(doc =>
            <label key={doc.id} className="dna-check"><input type="checkbox" checked={scope.ids.includes(doc.id)}
              disabled={scope.ids.length >= 100 && !scope.ids.includes(doc.id)}
              onChange={e => change({ ...scope, ids: e.target.checked ? [...scope.ids, doc.id] :
                scope.ids.filter(id => id !== doc.id) })}/>{doc.title}</label>)}
      </div>}
      {selected && docs?.length > 0 && !scope.ids.length && <p role="status">Select at least one document to generate.</p>}
    </>}
  </div>;
}

const outcomes = {
  empty: "No documents in this collection. Generated without sources.",
  no_relevant_context: "No relevant passages found. Generated without sources.",
  unavailable: "Knowledge Base unavailable. Generated without sources.",
};

export function DraftSources({ knowledge, consent, onConsent, changed, busy }) {
  const [rows, setRows] = useState(null);
  const [problem, setProblem] = useState("");
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    if (knowledge?.outcome !== "applied") return;
    let active;
    function load() {
      active?.abort();
      const controller = active = new AbortController();
      setRows(null);
      setProblem("");
      originalPassages(knowledge, controller.signal).then(({ data }) => {
        if (!controller.signal.aborted) setRows(data);
      }).catch(error => {
        if (!controller.signal.aborted) { setProblem(error.message); onConsent(false); }
      });
    }
    load();
    window.addEventListener("focus", load);
    return () => { active?.abort(); window.removeEventListener("focus", load); };
  }, [knowledge, retry, onConsent]);
  if (!knowledge) return <p className="help">Generated without Knowledge Base.</p>;
  if (knowledge.outcome !== "applied") return <p className="help" role="status">{outcomes[knowledge.outcome]}</p>;
  const n = knowledge.references.length;
  return <div className="draft-sources">
    <details>
      <summary>{n} supporting {n === 1 ? "passage" : "passages"} supplied to the writers</summary>
      {rows?.map((row, index) => <div key={row.chunk_id}>
        <strong>K{index + 1} · {row.title}{row.page && " · Page " + row.page}</strong>
        <p>{row.headings.join(" / ")}</p>
        <blockquote tabIndex={0}>{row.text}</blockquote>
      </div>)}
    </details>
    {problem ? <div role="alert">{problem} Deleted sources cannot be recovered here. Drafts and previous provider requests may still contain their information. <Button size="sm" onClick={() => setRetry(n => n + 1)}>Check again</Button></div> :
      !rows ? <p role="status">Checking original sources…</p> :
      <label className="dna-check"><input type="checkbox" disabled={busy} checked={consent}
        onChange={e => onConsent(e.target.checked)}/>Allow sending these passages again for refinement and Gemini review</label>}
    {changed && <p>Review uses the changed brief without the original sources. Refinement uses the original brief.</p>}
  </div>;
}
