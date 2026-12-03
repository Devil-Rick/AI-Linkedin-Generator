import { useState } from "react";
import { Link, useNavigate } from "react-router";
import { ArrowRight, Settings2 } from "lucide-react";
import Button from "../ui/Button";
import { Textarea } from "../ui/Field";
import Modal from "../layout/Modal";
import Honeycomb from "./Honeycomb";
import EnergizedSurface from "../ui/EnergizedSurface";

const startingPoints = [
  { name: "Project showcase", hint: "What did you build? Describe the problem, your contribution and a result you can support." },
  { name: "Learning insight", hint: "What changed your understanding? Explain the moment it clicked and how someone else could use it." },
  { name: "Technical explanation", hint: "Choose one concept. Explain how it works, give a concrete example and name a useful tradeoff." },
  { name: "Professional experience", hint: "Describe a real situation at work, the decision you made and what you would carry forward." },
  { name: "Industry observation", hint: "What are you noticing in your field? Separate your observation from opinion and explain why it matters." },
];

export default function Overview({ session }) {
  const [brief, setBrief] = useState("");
  const [selected, setSelected] = useState(0);
  const [touched, setTouched] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const navigate = useNavigate();
  const valid = brief.trim().length >= 10 && brief.trim().length <= 5000;
  const error = touched && !valid ? "Add 10 to 5,000 characters about a real experience or idea." : "";
  function transfer() {
    if (session.busy || !valid) return;
    session.setIdea(brief.trim());
    setConfirm(false);
    navigate("/studio");
  }
  function submit(event) {
    event.preventDefault();
    setTouched(true);
    if (!valid || session.busy) return;
    const hasWork = session.idea.trim() || session.post.trim() || session.images.length || session.comparison || session.currentReview || session.style !== "Practical" || session.audience !== "Founders and small teams";
    if (hasWork && brief.trim() !== session.idea.trim()) setConfirm(true);
    else transfer();
  }
  return <div className="overview">
    <div className="overview-heading"><div><h1 id="overview-title">Your writing workspace</h1><p>Make something of what you know.</p></div><Link className="appearance-link" to="/settings"><Settings2 size={16} aria-hidden="true" /><span>Appearance</span></Link></div>
    <div className="signature-workspace">
      <Honeycomb hasWork={Boolean(session.idea.trim() || session.post.trim() || session.busy)} />
      <div className="overview-writing">
        <section className="writing-sheet energized-surface" aria-labelledby="composer-title"><EnergizedSurface />
          <h2 id="composer-title">Start with the real story</h2><p className="composer-intro">A project, a lesson or a point of view from your work</p>
          <form className="quick-composer" onSubmit={submit} noValidate>
            <label htmlFor="quick-idea">Your idea</label>
            <Textarea id="quick-idea" value={brief} maxLength={5000} onChange={event => setBrief(event.target.value)} onBlur={() => setTouched(true)} error={error} aria-describedby="quick-help" placeholder="What happened? What did you learn? Why does it matter?" />
            <div className="composer-meta"><span id="quick-help">10–5,000 characters</span><span>{brief.length.toLocaleString()} / 5,000</span></div>
            <p id="quick-idea-error" className="composer-error" role="status">{error}</p>
            <div className="composer-bottom"><Button variant="primary" size="sm" type="submit" disabled={!valid || session.busy}>Continue in Studio<ArrowRight size={16} aria-hidden="true" /></Button></div>
            {session.busy && <p className="composer-busy" role="status">Studio has an active request. Your new idea can wait here.</p>}
          </form>
        </section>
        <section className="starting-points" aria-labelledby="starting-heading"><h2 id="starting-heading">A starting point</h2><p>Choose a lens for your experience</p>
          <div className="suggestion-list" role="group" aria-label="Writing starting points">{startingPoints.map(({ name }, index) => <button type="button" key={name} aria-pressed={selected === index} aria-controls="suggestion-guidance" onClick={() => setSelected(index)}>{name}</button>)}</div>
          <p id="suggestion-guidance" className="suggestion-guidance" aria-live="polite">{startingPoints[selected].hint}</p>
        </section>
      </div>
    </div>

    <Modal open={confirm} onClose={() => setConfirm(false)} label="Replace Studio brief?" className="command-dialog brief-dialog"><div className="brief-confirm"><h2>Replace Studio brief?</h2><p>Studio already contains work. Only its source brief will change. Your draft, images, tone and audience stay intact; previous feedback may become stale.</p><p className="caption-2">Current brief</p><blockquote>{session.idea || "No source brief yet."}</blockquote><div className="brief-actions"><Button size="sm" autoFocus onClick={() => setConfirm(false)}>Keep current work</Button><Button size="sm" variant="primary" disabled={session.busy} onClick={transfer}>Replace brief and continue</Button></div></div></Modal>
  </div>;
}
