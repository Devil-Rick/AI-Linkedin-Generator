import { useEffect, useRef, useState } from "react";
import Modal from "./layout/Modal";
import Button from "./ui/Button";
import { revisionRequest } from "../lib/drafts";

export default function DraftHistory({ record, dirty, close, apply }) {
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState(null);
  const [selected, setSelected] = useState(null);
  const [preview, setPreview] = useState(null);
  const [problem, setProblem] = useState("");
  const [pending, setPending] = useState(false);
  const [retry, setRetry] = useState(0);
  const write = useRef(null);

  useEffect(() => {
    const controller = new AbortController();
    setProblem("");
    const suffix = selected ? "/" + selected.id : "?limit=8&offset=" + offset;
    const receive = selected ? setPreview : setPage;
    receive(null);
    revisionRequest(record.id, suffix, controller.signal)
      .then(data => { if (!controller.signal.aborted) receive(data); })
      .catch(error => { if (!controller.signal.aborted) setProblem(error.message); });
    return () => controller.abort();
  }, [offset, selected, retry, record.id]);

  useEffect(() => () => write.current?.abort(), []);
  async function restore() {
    if (write.current) return;
    const controller = new AbortController();
    write.current = controller;
    setPending(true);
    try {
      const result = await revisionRequest(record.id, "/" + selected.id + "/restore", controller.signal, record.version);
      if (!controller.signal.aborted) apply(result);
    } catch (error) {
      if (!controller.signal.aborted) setProblem(error.message);
    } finally {
      write.current = null;
      setPending(false);
    }
  }

  return <Modal open label="Version history" className="command-dialog brief-dialog" onClose={() => !pending && close()}>
    <div className="brief-confirm draft-history">
      <h2>Version history</h2>
      {problem ? <p role="alert">{problem} <Button onClick={() => setRetry(value => value + 1)}>Retry</Button></p>
        : selected ? preview && <>
          <h3>Revision {preview.number}</h3>
          <p>{preview.form.style} · {preview.form.audience}</p>
          <p>{preview.form.learning_text}</p>
          <blockquote>{preview.editor_text}</blockquote>
          {selected.number !== page.current_number && <>
            <p>Restore this text, brief and candidate selection? {dirty && "Your unsaved changes will be discarded."}</p>
            <Button variant="primary" disabled={pending} onClick={restore}>{pending ? "Restoring…" : "Confirm restore"}</Button>
          </>}
        </> : page && <>
          {!page.items.length && <p>No saved revisions yet.</p>}
          {page.items.map(item => <Button key={item.id} variant="ghost" onClick={() => setSelected(item)}>
            Revision {item.number} {item.number === page.current_number && "(current)"} · {item.origin} · {new Date(item.created_at).toLocaleString()}
          </Button>)}
          <div className="brief-actions">
            {offset > 0 && <Button onClick={() => setOffset(offset - 8)}>Newer</Button>}
            {page.has_more && <Button onClick={() => setOffset(offset + 8)}>Older</Button>}
          </div>
        </>}
      {!problem && !(selected ? preview : page) && <p role="status">Loading history…</p>}
      <div className="brief-actions">
        {selected && <Button disabled={pending} onClick={() => setSelected(null)}>Back</Button>}
        <Button disabled={pending} onClick={close}>Close</Button>
      </div>
    </div>
  </Modal>;
}
