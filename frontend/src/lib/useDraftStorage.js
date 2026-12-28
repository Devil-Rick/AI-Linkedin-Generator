import { useEffect, useRef, useState } from "react";
import { createDraft, updateDraft } from "./drafts";

export default function useDraftStorage(snapshot, refined) {
  const record = useRef({});
  const latest = useRef("");
  const signature = JSON.stringify(snapshot);
  latest.current = signature;
  const [status, setStatus] = useState("");
  const [message, setMessage] = useState("");
  const dirty = record.current.saved !== undefined ? signature !== record.current.saved :
    Boolean(snapshot.editor_text || snapshot.form.learning_text || snapshot.form.style !== "Practical" ||
      snapshot.form.audience !== "Founders and small teams");
  useEffect(() => {
    if (!dirty) return;
    const warn = e => { e.preventDefault(); e.returnValue = ""; };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);
  function adopt(detail, saved) {
    record.current.controller?.abort();
    record.current = detail ? { id: detail.id, version: detail.version, title: detail.title, saved } : {};
    setStatus(""); setMessage("");
  }
  async function save() {
    const target = record.current;
    if (target.controller || !snapshot.editor_text.trim()) return false;
    const controller = new AbortController();
    target.controller = controller;
    const timeout = setTimeout(() => controller.abort(), 30000);
    setStatus("Saving"); setMessage("");
    try {
      if (!target.id) {
        target.pending ??= { signature, body: { ...snapshot, create_key: crypto.randomUUID(),
          title: snapshot.editor_text.trim().split("\n")[0].slice(0, 100) } };
        const detail = await createDraft(target.pending.body, controller.signal);
        if (record.current !== target) return false;
        target.id = detail.id; target.version = detail.version; target.title = detail.title;
        target.saved = target.pending.signature;
        delete target.pending;
        if (detail.version !== 1) throw Object.assign(new Error("The saved draft changed after creation. Open the latest version to compare."), {status:409});
      }
      if (target.saved !== signature) {
        const body = { expected_version: target.version, editor_text: snapshot.editor_text, form: snapshot.form,
          selected_slot: snapshot.selected_slot, origin: refined ? "refinement" : "edit" };
        if (snapshot.review) body.review = snapshot.review;
        const detail = await updateDraft(target.id, body, controller.signal);
        if (record.current !== target) return false;
        target.version = detail.version; target.saved = signature;
      }
      setStatus(""); return latest.current === signature;
    } catch (error) {
      if (record.current !== target) return false;
      if (error.status === 422) delete target.pending;
      setStatus(error.status === 409 ? "Version conflict" : "Save failed");
      setMessage(controller.signal.aborted ? "Save confirmation timed out. Retry to confirm your changes." : error.message); return false;
    } finally { clearTimeout(timeout); delete target.controller; }
  }
  return { record, dirty, save, adopt, message, status: status || (dirty || !record.current.id ? "Unsaved" : "Saved") };
}
