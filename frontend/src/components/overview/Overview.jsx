import { useState } from "react";
import { Link, useNavigate } from "react-router";
import { ArrowRight, ArrowUpRight, Lightbulb, Layers, Code2, BriefcaseBusiness, ScanEye, FilePenLine } from "lucide-react";
import Button from "../ui/Button";
import { Textarea } from "../ui/Field";
import Modal from "../layout/Modal";
import { navigation } from "../layout/navigation";

const startingPoints = [
  { name: "Project showcase", icon: Layers, hint: "What did you build? Describe the problem, your contribution and a result you can support." },
  { name: "Learning insight", icon: Lightbulb, hint: "What changed your understanding? Explain the moment it clicked and how someone else could use it." },
  { name: "Technical explanation", icon: Code2, hint: "Choose one concept. Explain how it works, give a concrete example and name a useful tradeoff." },
  { name: "Professional experience", icon: BriefcaseBusiness, hint: "Describe a real situation at work, the decision you made and what you would carry forward." },
  { name: "Industry observation", icon: ScanEye, hint: "What are you noticing in your field? Separate your observation from opinion and explain why it matters." },
];

function VoiceIllustration() {
  return <svg className="voice-illustration" viewBox="0 0 240 120" fill="none" aria-hidden="true">
    <path d="M16 88h40m-20-16h40m-60-16h60" stroke="currentColor" strokeWidth="2" strokeLinecap="round" opacity=".45" />
    <path d="M88 72h24l16-24 24 48 16-36h24" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
    <path d="M204 28v64m12-48v32m12-20v8" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    <circle cx="88" cy="72" r="4" fill="currentColor" />
  </svg>;
}

const featureCopy = {
  studio: ["From an idea to a post worth sharing.", "Compare drafts. Refine your voice. Make it yours."],
  brand: ["A voice that feels like you.", "Your experience, perspective and writing preferences."],
  knowledge: ["Give your writing roots.", "Bring the sources behind your expertise together."],
  planner: ["Make room for your next idea.", "A future home for your content calendar."],
  library: ["Keep your best work close.", "A collection for drafts and published posts."],
  analytics: ["Learn what resonates.", "Insights when real audience data is connected."],
};

function FeatureLink({ item }) {
  const Icon = item.icon;
  const [headline, detail] = featureCopy[item.color];
  return <Link to={item.path} className={`feature-link feature-${item.color}`} style={{ "--feature-color": `var(--feature-${item.color})` }}>
    <div className="feature-top"><Icon size={24} aria-hidden="true" /><span className="caption-4">{item.path === "/studio" ? "Available" : "Planned"}</span><ArrowUpRight className="feature-arrow" size={18} aria-hidden="true" /></div>
    <h3 className="title-2">{item.label}</h3><p className="feature-headline body-3">{headline}</p>
    <p className="feature-detail caption-2">{detail}</p>
    {item.color === "studio" && <VoiceIllustration />}
    {item.color === "brand" && <svg className="brand-lines" viewBox="0 0 120 60" fill="none" aria-hidden="true"><path d="M20 46c0-42 80-42 80 0M32 46c0-26 56-26 56 0M44 46c0-10 32-10 32 0" stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></svg>}
  </Link>;
}

function SessionActivity({ session }) {
  const { post, idea, busy, comparison } = session;
  return <section className="session-activity" aria-labelledby="session-heading">
    <div className="overview-section-heading"><h2 id="session-heading">In this session</h2><span className="caption-5">Not saved across refreshes</span></div>
    <div className="session-row"><FilePenLine size={24} aria-hidden="true" /><div>
      <h3>{busy ? "Studio is working on your draft" : post.trim() ? "Your current Studio draft" : idea.trim() ? "An idea is waiting in Studio" : "Your next post starts with one idea"}</h3>
      <p className="body-6 session-excerpt">{busy ? "You can return to Studio while the request completes." : post.trim() ? post : idea.trim() ? idea : "Capture a project, a lesson or a perspective above. Your current work will appear here."}</p>
      {post.trim() && <p className="caption-5">{comparison ? "Generated in this tab; may include your edits." : "Written in this tab."} Copy your draft before leaving.</p>}
    </div><Link to="/studio" className="session-link button-sm">{post.trim() || idea.trim() || busy ? "Resume in Studio" : "Open Studio"}<ArrowRight size={18} aria-hidden="true" /></Link></div>
  </section>;
}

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
    <section className="overview-hero" aria-labelledby="overview-title">
      <div className="overview-welcome"><h1 id="overview-title" className="heading-3">Your expertise.<br /><span>Your voice.</span></h1><p className="body-3">Share the work, experiences and ideas that define your professional journey.</p><VoiceIllustration /></div>
      <form className="quick-composer" onSubmit={submit} noValidate>
        <label htmlFor="quick-idea" className="title-2">What’s worth sharing today?</label>
        <Textarea id="quick-idea" value={brief} maxLength={5000} onChange={event => setBrief(event.target.value)} onBlur={() => setTouched(true)} error={error} aria-describedby="quick-help" placeholder="A challenge you solved. A lesson that stayed with you. Start with the details only you know." />
        <div className="composer-meta caption-5"><span id="quick-help">Your source brief · 10–5,000 characters</span><span>{brief.length.toLocaleString()} / 5,000</span></div>
        <p id="quick-idea-error" className="composer-error caption-2" role="status">{error}</p>
        <div className="composer-bottom"><p className="caption-5">Nothing is generated until you choose to in Studio.</p><Button variant="primary" size="sm" type="submit" disabled={!valid || session.busy}>Continue in AI Studio<ArrowRight size={18} aria-hidden="true" /></Button></div>
        {session.busy && <p className="caption-2 composer-busy" role="status">Studio has an active request. Your new idea can wait here.</p>}
      </form>
    </section>
    <section className="starting-points" aria-labelledby="starting-heading"><div className="overview-section-heading"><h2 id="starting-heading">Find your starting point</h2><span className="caption-5">A prompt for your thinking, not a template for your voice</span></div>
      <div className="suggestion-list" role="group" aria-label="Writing starting points">{startingPoints.map(({ name, icon: Icon }, index) => <Button key={name} size="sm" variant="ghost" aria-pressed={selected === index} aria-controls="suggestion-guidance" onClick={() => setSelected(index)}><Icon size={18} aria-hidden="true" />{name}</Button>)}</div>
      <p id="suggestion-guidance" className="suggestion-guidance body-6" aria-live="polite">{startingPoints[selected].hint}</p>
    </section>
    <section className="workspace-features" aria-labelledby="features-heading"><div className="overview-section-heading"><h2 id="features-heading">Build your presence, one idea at a time</h2></div><div className="feature-grid">{navigation.filter(item => featureCopy[item.color] && item.path !== "/" && item.path !== "/settings").map(item => <FeatureLink key={item.path} item={item} />)}</div></section>
    <SessionActivity session={session} />
    <Modal open={confirm} onClose={() => setConfirm(false)} label="Replace Studio brief?" className="command-dialog brief-dialog"><div className="brief-confirm"><h2>Replace Studio brief?</h2><p>Studio already contains work. Only its source brief will change. Your draft, images, tone and audience stay intact; previous feedback may become stale.</p><p className="caption-2">Current brief</p><blockquote>{session.idea || "No source brief yet."}</blockquote><div className="brief-actions"><Button size="sm" autoFocus onClick={() => setConfirm(false)}>Keep current work</Button><Button size="sm" variant="primary" disabled={session.busy} onClick={transfer}>Replace brief and continue</Button></div></div></Modal>
  </div>;
}
