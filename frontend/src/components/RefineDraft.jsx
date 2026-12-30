import { useLayoutEffect, useRef, useState } from "react";
import { refinePost } from "../lib/api";
import Modal from "./layout/Modal";
import Button from "./ui/Button";

const intentions = ["Make it more natural", "Make it more concise", "Improve the opening",
  "Improve clarity", "Strengthen the personal perspective", "Remove generic wording"];

export default function RefineDraft({ snapshot, reviewed, onAccept, notify }) {
  const [phase, setPhase] = useState("idle");
  const [revision, setRevision] = useState(null);
  const active = useRef(null);
  const trigger = useRef(null);
  // The parent keys this component by generation, candidate and editor revision.
  useLayoutEffect(() => () => {
    active.current?.controller.abort();
    active.current = null;
  }, []);

  function matches(ticket) {
    return active.current === ticket && ticket.generation === snapshot.generation &&
      ticket.version === snapshot.version && ticket.candidate_id === snapshot.candidate_id &&
      ticket.editor === snapshot.editor;
  }

  function close() {
    active.current?.controller.abort();
    active.current = null;
    setPhase("idle");
    setRevision(null);
    trigger.current?.focus();
  }

  async function start(intention) {
    if (active.current) return;
    const ticket = { ...snapshot, intention, controller: new AbortController() };
    active.current = ticket;
    setPhase("waiting");
    const timeout = setTimeout(() => ticket.controller.abort(), 60000);
    try {
      const result = await refinePost({ brief: ticket.brief, editor: ticket.editor,
        candidate_id: ticket.candidate_id, intention, reviewed, applied_style: ticket.applied_style,
        knowledge: ticket.knowledge }, ticket.controller.signal);
      if (!matches(ticket)) return;
      if (result.status === "preview_available") {
        setRevision({ ticket, result });
        setPhase("preview");
      } else {
        close();
        notify(result.status === "no_change" ? "No change suggested." : "Revision unavailable. Your draft is unchanged.");
      }
    } catch (error) {
      if (matches(ticket)) {
        close();
        notify(error.brandUnavailable ? "Brand DNA is unavailable. Turn it off to refine. Your draft is unchanged."
          : ticket.knowledge ? error.message : "Revision unavailable. Your draft is unchanged.");
      }
    } finally {
      clearTimeout(timeout);
    }
  }

  return <>
    <Button ref={trigger} size="sm" aria-haspopup="dialog" disabled={!snapshot.editor.trim() || (snapshot.knowledge && !snapshot.reuse)}
      onClick={() => phase === "waiting" ? (close(), notify("Stopped waiting. The writer may still finish its request.")) : setPhase("choose")}>
      {phase === "waiting" ? "Cancel refinement" : "Refine"}
    </Button>
    {phase === "waiting" && <span role="status">Refining draft...</span>}
    {(phase === "choose" || phase === "preview") && <Modal open label={phase === "choose" ? "Refine draft" : "Revision preview"}
      onClose={close} className="command-dialog brief-dialog refine-dialog">
      {phase === "choose" ? <div className="brief-confirm"><h2>Refine draft</h2><div className="refine-choices">
        {intentions.map(intent => <Button key={intent} size="sm" onClick={() => start(intent)}>{intent}</Button>)}
        </div><Button size="sm" variant="ghost" onClick={close}>Cancel</Button></div> :
        <div className="brief-confirm"><h2>Revision preview</h2><p>{revision.ticket.intention}</p>
          <div className="revision-copy">{revision.result.preview}</div>
          {revision.result.warnings.map((w,i) => <p className="judge-warning" key={i}>Check against your brief: {w.draft_evidence.map(s => s.text).join(", ")}. {w.observation}</p>)}
          <div className="brief-actions"><Button size="sm" variant="primary" onClick={() => {
            if (matches(revision.ticket)) onAccept(revision.result.preview);
          }}>Accept revision</Button><Button size="sm" onClick={close}>Discard</Button></div></div>}
    </Modal>}
  </>;
}
