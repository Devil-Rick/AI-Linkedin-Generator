import { useEffect, useRef, useState } from "react";
import { ArrowUpRight, Check, Copy, Feather, ImagePlus, Loader2, RotateCcw, Sparkles, X } from "lucide-react";
import { generatePost, reviewPost, validateInput } from "./lib/api";
import JudgePanel from "./components/JudgePanel";
import PostPreview from "./components/PostPreview";

const examples = [
  ["A lesson learned", "Share one thing you learned this week, what changed your perspective, and how others can apply it."],
  ["A project milestone", "Describe a recent project milestone, the challenge your team solved, and what comes next."],
  ["A fresh perspective", "Describe a common belief in your industry that you disagree with, and explain your perspective."],
];
export default function App() {
  const [idea, setIdea] = useState("");
  const [style, setStyle] = useState("Practical");
  const [audience, setAudience] = useState("Founders and small teams");
  const [post, setPost] = useState("");
  const [comparison, setComparison] = useState(null);
  const [currentReview, setCurrentReview] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [operation, setOperation] = useState("generate");
  const sourceKey = JSON.stringify([idea.trim(), style, audience.trim()]);
  const [images, setImages] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const request = useRef(null);
  const urls = useRef(new Set());
  const draftRef = useRef(null);
  useEffect(() => () => {
    request.current?.abort();
    urls.current.forEach(url => URL.revokeObjectURL(url));
  }, []);
  async function submit(event, reviewOnly = false) {
    event?.preventDefault();
    const validation = validateInput(idea, audience);
    if (validation) { setError(validation); return; }
    if (reviewOnly && (!post.trim() || post.length > 12000)) { setError("Keep the draft between 1 and 12,000 characters for review."); return; }
    if (request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setOperation(reviewOnly ? "review" : "generate");
    setBusy(true); setError(""); setNotice("");
    const timeout = setTimeout(() => controller.abort("timeout"), 120000);
    try {
      const input = { learning_text: idea.trim(), style, audience: audience.trim() };
      const result = await (reviewOnly ? reviewPost({ ...input, post: post.trim() }, controller.signal) : generatePost(input, controller.signal));
      result.sourceKey = sourceKey;
      if (request.current === controller) {
        if (reviewOnly) {
          // Keep the exact reviewed text aligned with the server's trimmed input.
          setPost(result.post); setCurrentReview(result);
          setNotice(result.judge_status === "reviewed" ? "Review ready. Check the suggested improvements." : "Draft kept. Judge review is unavailable.");
        } else {
          setPost(result.post); setComparison(result); setCurrentReview(null);
          setSelectedId(result.selected_candidate_id);
          setNotice(result.judge_status === "reviewed" ? "Drafts ready. Read the judge feedback before sharing." : "Drafts ready without a judge recommendation.");
          draftRef.current?.focus();
        }
      }
    } catch (err) {
      if (request.current === controller) setError(controller.signal.aborted ? "The request timed out. Please try again." : err.message || "Unable to connect. Please try again.");
    } finally {
      clearTimeout(timeout);
      if (request.current === controller) { request.current = null; setBusy(false); }
    }
  }
  function reset() {
    request.current?.abort(); request.current = null;
    urls.current.forEach(url => URL.revokeObjectURL(url)); urls.current.clear();
    setComparison(null); setCurrentReview(null); setSelectedId(null);
    setIdea(""); setPost(""); setImages([]); setStyle("Practical");
    setAudience("Founders and small teams"); setError(""); setNotice(""); setBusy(false);
  }
  function upload(event) {
    const files = Array.from(event.target.files || []); event.target.value = "";
    if (files.length + images.length > 4) { setError("You can preview up to four images."); return; }
    if (files.some(file => !["image/jpeg", "image/png", "image/webp"].includes(file.type) || file.size > 5 * 1024 * 1024)) {
      setError("Choose JPG, PNG, or WebP images up to 5 MB each."); return;
    }
    setImages(current => [...current, ...files.map(file => {
      const src = URL.createObjectURL(file); urls.current.add(src);
      return { id: src, name: file.name, src };
    })]); setError("");
  }
  function removeImage(image) {
    URL.revokeObjectURL(image.src); urls.current.delete(image.src);
    setImages(current => current.filter(item => item.id !== image.id));
  }
  async function copy() {
    try { await navigator.clipboard.writeText(post); setNotice("Draft copied to clipboard."); }
    catch { setError("Clipboard access failed. Select the draft text and copy it manually."); }
  }
  return <div className="app">
    <header className="topbar"><a className="brand" href="./"><span className="brand-icon"><Feather size={21} /></span>PostWave<span className="ai-badge">AI</span></a><span className="topbar-note">A little inspiration. Your own voice.</span><button className="button subtle" onClick={reset}><RotateCcw size={15} />Start fresh</button></header>
    <main>
      <div className="intro"><div><p className="eyebrow">YOUR CONTENT STUDIO</p><h1>Good ideas deserve<br /><span>great conversations.</span></h1><p>Turn what you know into a LinkedIn post worth sharing.</p></div><div className="workflow"><span className="step active">1</span> Write <span className="step-line" /><span className={post ? "step active" : "step"}>2</span> Refine <span className="step-line" /><span className="step">3</span> Share</div></div>
      <div className="workspace">
        <section className="panel">
          <div className="panel-heading"><div><p className="eyebrow">01 / THE STARTING POINT</p><h2>What's on your mind?</h2></div><Sparkles size={21} className="accent" /></div>
          <form onSubmit={submit}>
            <fieldset disabled={busy}>
              <label htmlFor="idea">Your idea <span className="label-hint">Be specific. Make it yours.</span></label>
              <textarea id="idea" className="idea-input" placeholder="A lesson you learned, something you built, or a perspective worth sharing..." value={idea} maxLength={5000} onChange={e => setIdea(e.target.value)} aria-describedby="idea-help" />
              <div className="field-meta" id="idea-help"><span>At least 10 characters</span><span>{idea.length.toLocaleString()} / 5,000</span></div>
              <div className="inspiration"><p>Need a starting point?</p><div className="example-list">{examples.map(([label,text]) => <button type="button" key={label} onClick={() => setIdea(text)}>{label}<ArrowUpRight size={12} /></button>)}</div></div>
              <div className="fields"><div><label htmlFor="style">Writing style</label><select id="style" value={style} onChange={e => setStyle(e.target.value)}>{["Practical","Storytelling","Thought leadership","Conversational"].map(value => <option key={value}>{value}</option>)}</select></div><div><label htmlFor="audience">Who is it for?</label><input id="audience" value={audience} maxLength={120} onChange={e => setAudience(e.target.value)} /></div></div>
              <div className="attachment-heading"><label htmlFor="images"><ImagePlus size={16} /> Add preview images</label><span>Optional</span></div>
              <input id="images" type="file" accept="image/jpeg,image/png,image/webp" multiple onChange={upload} />
              <p className="help">Up to 4 images, 5 MB each. Preview only; images are not sent to AI or copied with your draft.</p>
              {images.length > 0 && <div className="thumbnails">{images.map(image => <div key={image.id}><img src={image.src} alt={image.name} /><button type="button" onClick={() => removeImage(image)} aria-label={"Remove " + image.name}><X size={13} /></button></div>)}</div>}
            </fieldset>
            <button className="button primary generate" disabled={busy || idea.trim().length < 10 || audience.trim().length < 2}>{busy ? <Loader2 className="spin" size={17} /> : <Sparkles size={17} />}{busy ? (operation === "review" ? "Reviewing draft..." : "Generating and judging...") : post ? "Compare new drafts" : "Generate & compare"}<ArrowUpRight size={17} /></button>
            <p className="help centered">Your idea goes to Gemini and Groq. Gemini also reviews both drafts. Up to 3 AI calls per generation.</p>
          </form>
        </section>
        <section className="result-column" aria-busy={busy}>
          <div className="result-heading"><div><p className="eyebrow">02 / MAKE IT YOURS</p><h2>Your draft, in context.</h2></div><span className="status-dot">{busy ? (operation === "review" ? "Reviewing" : "Generating & judging") : post ? "Ready to edit" : "Awaiting your idea"}</span></div>
          <PostPreview post={post} images={images} />
          <div className="editor panel"><div className="editor-heading"><label htmlFor="draft">Refine your draft</label><span>{post.trim() ? post.trim().split(/\s+/).length : 0} words · {post.length} characters</span></div><textarea ref={draftRef} id="draft" readOnly={busy} maxLength={12000} value={post} placeholder="Your generated draft will appear here. You can also write your own." onChange={e => { setPost(e.target.value); setNotice(""); }} /><div className="editor-footer"><span><Check size={14} />{comparison || currentReview ? <a href="#judge-review">View judge feedback</a> : "Review facts and add your voice"}</span><button className="button dark" disabled={!post.trim()} onClick={copy}><Copy size={15} />Copy text</button></div></div>
          <p className="preview-note">An approximate feed preview. Nothing is published automatically.</p>
        </section>
      </div>
      <JudgePanel comparison={comparison} currentReview={currentReview} selectedId={selectedId} post={post} sourceKey={sourceKey} busy={busy}
        onReview={() => submit(null, true)}
        onSelect={candidate => { setPost(candidate.post); setSelectedId(candidate.id); setCurrentReview(null); setNotice("Draft selected. Review its feedback before sharing."); }} />
      {error && <div className="feedback error" role="alert">{error}<button aria-label="Dismiss error" onClick={() => setError("")}><X size={16} /></button></div>}
      <div className="feedback success" role="status">{notice}</div>
      <footer><span>Made for thoughtful sharing.</span><span>AI is your starting point. You are the editor.</span></footer>
    </main>
  </div>;
}
