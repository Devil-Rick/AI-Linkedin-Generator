import { useEffect, useRef, useState } from "react";
import { ArrowUpRight, Check, Copy, Feather, ImagePlus, Loader2, RotateCcw, Sparkles, X } from "lucide-react";
import { generatePost, validateInput } from "./lib/api";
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
  async function submit(event) {
    event.preventDefault();
    const validation = validateInput(idea, audience);
    if (validation) { setError(validation); return; }
    if (request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setBusy(true); setError(""); setNotice("");
    const timeout = setTimeout(() => controller.abort("timeout"), 60000);
    try {
      const result = await generatePost({ learning_text: idea.trim(), style, audience: audience.trim() }, controller.signal);
      if (request.current === controller) {
        setPost(result); setNotice("Draft ready. Review and edit before sharing.");
        draftRef.current?.focus();
      }
    } catch (err) {
      if (request.current === controller) setError(controller.signal.aborted ? "Generation timed out. Please try again." : err.message || "Unable to connect. Please try again.");
    } finally {
      clearTimeout(timeout);
      if (request.current === controller) { request.current = null; setBusy(false); }
    }
  }
  function reset() {
    request.current?.abort(); request.current = null;
    urls.current.forEach(url => URL.revokeObjectURL(url)); urls.current.clear();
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
            <button className="button primary generate" disabled={busy || idea.trim().length < 10 || audience.trim().length < 2}>{busy ? <Loader2 className="spin" size={17} /> : <Sparkles size={17} />}{busy ? "Writing your draft…" : post ? "Generate another draft" : "Generate draft"}<ArrowUpRight size={17} /></button>
            <p className="help centered">Your idea is sent to the AI provider when you generate.</p>
          </form>
        </section>
        <section className="result-column" aria-busy={busy}>
          <div className="result-heading"><div><p className="eyebrow">02 / MAKE IT YOURS</p><h2>Your draft, in context.</h2></div><span className="status-dot">{busy ? "Writing" : post ? "Ready to edit" : "Awaiting your idea"}</span></div>
          <PostPreview post={post} images={images} />
          <div className="editor panel"><div className="editor-heading"><label htmlFor="draft">Refine your draft</label><span>{post.trim() ? post.trim().split(/\s+/).length : 0} words · {post.length} characters</span></div><textarea ref={draftRef} id="draft" value={post} placeholder="Your generated draft will appear here. You can also write your own." onChange={e => { setPost(e.target.value); setNotice(""); }} /><div className="editor-footer"><span><Check size={14} /> Review facts and add your voice</span><button className="button dark" disabled={!post.trim()} onClick={copy}><Copy size={15} />Copy text</button></div></div>
          <p className="preview-note">An approximate feed preview. Nothing is published automatically.</p>
        </section>
      </div>
      {error && <div className="feedback error" role="alert">{error}<button aria-label="Dismiss error" onClick={() => setError("")}><X size={16} /></button></div>}
      <div className="feedback success" role="status">{notice}</div>
      <footer><span>Made for thoughtful sharing.</span><span>AI is your starting point. You are the editor.</span></footer>
    </main>
  </div>;
}
