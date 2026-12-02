import { useEffect, useRef, useState } from "react";
import { ArrowUpRight, Check, Copy, ImagePlus, RotateCcw, Sparkles, X } from "lucide-react";
import { generatePost, reviewPost, validateInput } from "./lib/api";
import JudgePanel from "./components/JudgePanel";
import PostPreview from "./components/PostPreview";
import Button from "./components/ui/Button";
import Card from "./components/ui/Card";
import { Field, Input, Select, Textarea } from "./components/ui/Field";

const examples = [
  ["A lesson learned", "Share one thing you learned this week, what changed your perspective, and how others can apply it."],
  ["A project milestone", "Describe a recent project milestone, the challenge your team solved, and what comes next."],
  ["A fresh perspective", "Describe a common belief in your industry that you disagree with, and explain your perspective."],
];
export default function App({ session }) {
  const { idea, setIdea, style, setStyle, audience, setAudience, post, setPost,
    comparison, setComparison, currentReview, setCurrentReview, images, setImages, busy, setBusy } = session;
  const [selectedId, setSelectedId] = useState(null);
  const [operation, setOperation] = useState("generate");
  const sourceKey = JSON.stringify([idea.trim(), style, audience.trim()]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [touched, setTouched] = useState({});
  const ideaError = touched.idea && idea.trim().length < 10 ? "Add at least 10 characters to describe your idea." : "";
  const audienceError = touched.audience && audience.trim().length < 2 ? "Enter an audience with at least 2 characters." : "";
  const touch = name => setTouched(current => ({ ...current, [name]: true }));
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
          if (draftRef.current?.checkVisibility()) draftRef.current.focus();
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
    setTouched({});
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
    <div className="studio-content">
      <div className="studio-toolbar"><span className="caption-2">Your ideas. Your perspective.</span><Button size="sm" onClick={reset}><RotateCcw size={16} aria-hidden="true" />Start fresh</Button></div>
      <div className="intro"><div><h1>Good ideas deserve great conversations.</h1><p>Turn what you know into a LinkedIn post worth sharing.</p></div><div className="workflow"><span className="step active">1</span> Write <span className="step-line" /><span className={post ? "step active" : "step"}>2</span> Refine <span className="step-line" /><span className="step">3</span> Share</div></div>
      <div className="workspace">
        <Card as="section" className="panel" aria-labelledby="idea-title">
          <div className="panel-heading"><h2 id="idea-title">What's on your mind?</h2><Sparkles size={20} className="accent" aria-hidden="true" /></div>
          <form onSubmit={submit}>
            <fieldset disabled={busy}>
              <Field id="idea" label={<>Your idea <span className="label-hint">Be specific. Make it yours.</span></>} error={ideaError}>
                <Textarea id="idea" className="idea-input" placeholder="A lesson you learned, something you built, or a perspective worth sharing..." value={idea} maxLength={5000} onChange={e => setIdea(e.target.value)} onBlur={() => touch("idea")} error={ideaError} aria-describedby="idea-help" />
              </Field>
              <div className="field-meta" id="idea-help"><span>At least 10 characters</span><span>{idea.length.toLocaleString()} / 5,000</span></div>
              <div className="inspiration"><p>Need a starting point?</p><div className="example-list">{examples.map(([label,text]) => <Button size="sm" key={label} onClick={() => setIdea(text)}>{label}<ArrowUpRight size={16} aria-hidden="true" /></Button>)}</div></div>
              <div className="fields"><Field id="style" label="Writing style"><Select id="style" value={style} onChange={e => setStyle(e.target.value)}>{["Practical","Storytelling","Thought leadership","Conversational"].map(value => <option key={value}>{value}</option>)}</Select></Field><Field id="audience" label="Who is it for?" error={audienceError}><Input id="audience" value={audience} maxLength={120} onChange={e => setAudience(e.target.value)} onBlur={() => touch("audience")} error={audienceError} /></Field></div>
              <div className="attachment-heading"><label htmlFor="images"><ImagePlus size={16} /> Add preview images</label><span>Optional</span></div>
              <input id="images" type="file" accept="image/jpeg,image/png,image/webp" multiple onChange={upload} />
              <p className="help">Up to 4 images, 5 MB each. Preview only; images are not sent to AI or copied with your draft.</p>
              {images.length > 0 && <div className="thumbnails">{images.map(image => <div key={image.id}><img src={image.src} alt={image.name} /><Button size="icon" onClick={() => removeImage(image)} aria-label={"Remove " + image.name}><X size={16} aria-hidden="true" /></Button></div>)}</div>}
            </fieldset>
            <Button type="submit" variant="primary" className="generate" disabled={busy || idea.trim().length < 10 || audience.trim().length < 2}><Sparkles size={20} aria-hidden="true" />{busy ? (operation === "review" ? "Reviewing draft..." : "Generating and judging...") : post ? "Compare new drafts" : "Generate & compare"}<ArrowUpRight size={20} aria-hidden="true" /></Button>
            <p className="help centered">Your idea goes to Gemini and Groq. Gemini also reviews both drafts. Up to 3 AI calls per generation.</p>
          </form>
        </Card>
        <section className="result-column" aria-busy={busy}>
          <div className="result-heading"><h2>Your draft, in context.</h2><span className="status-dot">{busy ? (operation === "review" ? "Reviewing" : "Generating & judging") : post ? "Ready to edit" : "Awaiting your idea"}</span></div>
          <PostPreview post={post} images={images} busy={busy} />
          <div className="editor"><div className="editor-heading"><label htmlFor="draft">Refine your draft</label><span>{post.trim() ? post.trim().split(/\s+/).length : 0} words · {post.length} characters</span></div><Textarea ref={draftRef} id="draft" readOnly={busy} maxLength={12000} value={post} placeholder="Your generated draft will appear here. You can also write your own." onChange={e => { setPost(e.target.value); setNotice(""); }} /><div className="editor-footer"><span><Check size={14} />{comparison || currentReview ? <a href="#judge-review">View judge feedback</a> : "Review facts and add your voice"}</span><Button size="sm" disabled={!post.trim()} onClick={copy}><Copy size={15} />Copy text</Button></div></div>
          <p className="preview-note">An approximate feed preview. Nothing is published automatically.</p>
        </section>
      </div>
      <JudgePanel comparison={comparison} currentReview={currentReview} selectedId={selectedId} post={post} sourceKey={sourceKey} busy={busy}
        onReview={() => submit(null, true)}
        onSelect={candidate => { setPost(candidate.post); setSelectedId(candidate.id); setCurrentReview(null); setNotice("Draft selected. Review its feedback before sharing."); }} />
      {error && <div className="feedback error" role="alert">{error}<Button size="icon" variant="ghost" aria-label="Dismiss error" onClick={() => setError("")}><X size={16} aria-hidden="true" /></Button></div>}
      <div className="feedback success" role="status">{notice}</div>
      <footer><span>Made for thoughtful sharing.</span><span>AI is your starting point. You are the editor.</span></footer>
    </div>
  </div>;
}
