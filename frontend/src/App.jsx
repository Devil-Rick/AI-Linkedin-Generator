import { useEffect, useRef, useState } from "react";
import { ArrowUpRight, Check, Copy, ImagePlus, RotateCcw, X } from "lucide-react";
import { initialProgress, streamPost, reviewPost, validateInput } from "./lib/api";
import { collection } from "./lib/knowledge";
import { useLocation, useNavigate } from "react-router";
import Modal from "./components/layout/Modal";
import DraftHistory from './components/DraftHistory';
import DraftLibrary from "./components/DraftLibrary";
import { briefKey, capture, readDraft, restoreReview } from "./lib/drafts";
import useDraftStorage from "./lib/useDraftStorage";
import WorkflowProgress from "./components/studio/WorkflowProgress";
import BrandStatus from "./components/studio/BrandStatus";
import { DraftSources, KnowledgeControl, invalidScope, knowledgeOff } from "./components/studio/StudioKnowledge";
import RefineDraft from "./components/RefineDraft";
import JudgePanel from "./components/JudgePanel";
import PostPreview from "./components/PostPreview";
import Button from "./components/ui/Button";
import { Field, Input, Select, Textarea } from "./components/ui/Field";

const examples = [
  ["A lesson learned", "Share one thing you learned this week, what changed your perspective, and how others can apply it."],
  ["A project milestone", "Describe a recent project milestone, the challenge your team solved, and what comes next."],
  ["A fresh perspective", "Describe a common belief in your industry that you disagree with, and explain your perspective."],
];
export default function App({ session, brandRevision }) {
  const { idea, setIdea, style, setStyle, audience, setAudience, post, setPost,
    comparison, setComparison, currentReview, setCurrentReview, images, setImages, busy, setBusy } = session;
  const [selectedId, setSelectedId] = useState(null);
  const [personalize, setPersonalize] = useState(true);
  const [scope, setScope] = useState(knowledgeOff);
  const [reuse, setReuse] = useState(false);
  const historical = comparison?.knowledge?.outcome === "applied" ? comparison.knowledge : undefined;
  const [styleExplicit, setStyleExplicit] = useState(false);
  const { pathname, state: routeState } = useLocation();
  const navigate = useNavigate();
  const generation = useRef(0);
  const [version, setVersion] = useState(0);
  const [accepted, setAccepted] = useState(false);
  const [restoredReview, setRestoredReview] = useState(null);
  const bumpEditor = () => setVersion(value => value + 1);
  const [operation, setOperation] = useState("generate");
  const sourceKey = JSON.stringify([idea, style, audience]);
  const reviewKnowledge = comparison?.sourceKey === briefKey({ learning_text: idea.trim(), style, audience: audience.trim() })
    ? historical : undefined;
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [touched, setTouched] = useState({});
  const [manualEditing, setManualEditing] = useState(false);
  const showResults = Boolean(comparison || currentReview || post || manualEditing);
  const ideaError = touched.idea && idea.trim().length < 10 ? "Add at least 10 characters to describe your idea." : "";
  const audienceError = touched.audience && audience.trim().length < 2 ? "Enter an audience with at least 2 characters." : "";
  const touch = name => setTouched(current => ({ ...current, [name]: true }));
  const [progress, setProgress] = useState(initialProgress);
  const revision = useRef(0);
  const request = useRef(null);
  const urls = useRef(new Set());
  const draftRef = useRef(null);
  const fileRef = useRef(null);
  const form = { learning_text: idea, audience, style };
  const snapshot = capture(form, post, comparison, selectedId, currentReview);
  const storage = useDraftStorage(snapshot, accepted);
  const [replace, setReplace] = useState(null);
  const [opening, setOpening] = useState(false);
  const [openError, setOpenError] = useState("");
  const load = useRef(null);
  const locationNow = useRef(pathname);
  locationNow.current = pathname;
  const saved = storage.record.current;
  const saving = storage.status === "Saving";
  function guard(action) {
    if (saving) return;
    if (storage.dirty || images.length) setReplace(() => action);
    else action();
  }
  async function save() {
    const clean = await storage.save();
    const id = storage.record.current.id;
    if (id && locationNow.current === "/studio") navigate("/studio?draft="+id,{replace:true});
    return clean;
  }
  const [historyOpen, setHistoryOpen] = useState(false);
  function hydrate(data, preserveImages = false) {
      const original = data.comparison && {...data.comparison, brief:data.generation_brief, sourceKey:briefKey(data.generation_brief)};
      const manual = restoreReview(data.latest_manual_review);
      reset(preserveImages);
      setRestoredReview(restoreReview(data.current_review));
      setIdea(data.form.learning_text); setAudience(data.form.audience); setStyle(data.form.style);
      // A later edit to the saved form can differ from the original generation.
      setStyleExplicit(data.form.style !== data.generation_brief?.style ||
        (data.comparison?.applied_style?.style_explicit ?? true));
      setPost(data.editor_text); setComparison(original); setCurrentReview(manual); setSelectedId(data.selected_slot);
      storage.adopt(data, JSON.stringify(capture(data.form,data.editor_text,original,data.selected_slot,manual)));
  }
  async function open(id) {
    load.current?.abort();
    const controller = new AbortController(); load.current = controller;
    const from = locationNow.current;
    setOpening(true); setOpenError("");
    try {
      const data = await readDraft(id,controller.signal);
      if (controller.signal.aborted || from !== locationNow.current) return;
      hydrate(data);
      navigate("/studio?draft="+id,{replace:from === "/studio"});
    } catch (err) { if (!controller.signal.aborted) setOpenError(err.message); }
    finally { if (load.current === controller) {load.current=null;setOpening(false);} }
  }
  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get("draft");
    if (id && pathname === "/studio") open(id);
    return () => load.current?.abort();
  }, []);
  useEffect(() => {
    return () => { load.current?.abort(); setOpening(false); setReplace(null); setHistoryOpen(false); };
  }, [pathname]);
  useEffect(() => {
    if (pathname === "/studio" && saved.id && !new URLSearchParams(window.location.search).has("draft")) {
      navigate("/studio?draft=" + saved.id, {replace:true});
    }
  }, [pathname, saved.id, navigate]);
  function startNew() {
    reset(); storage.adopt(null); setOpenError(""); navigate("/studio",{replace:true});
  }
  useEffect(() => {
    if (!routeState?.newDraft || pathname !== "/studio") return;
    navigate(saved.id ? "/studio?draft="+saved.id : "/studio", {replace:true, state:null});
    guard(startNew);
  }, [routeState, pathname]);
  function libraryChange(item, result) {
    if (saved.id !== item.id) return;
    if (!result) storage.adopt(null);
    else if (saved.version === item.version) {
      saved.title=result.title; saved.version=result.version;
    }
  }
  useEffect(() => {
    if ((comparison || manualEditing) && draftRef.current?.checkVisibility()) draftRef.current.focus();
  }, [comparison, manualEditing]);
  useEffect(() => () => {
    revision.current += 1;
    request.current?.abort();
    urls.current.forEach(url => URL.revokeObjectURL(url));
  }, []);
  async function submit(event, reviewOnly = false) {
    event?.preventDefault();
    const validation = validateInput(idea, audience);
    if (!reviewOnly && invalidScope(scope)) { setError("Choose a document before generating."); return; }
    if (reviewOnly && reviewKnowledge && !reuse) return;
    if (validation) { setError(validation); return; }
    if (reviewOnly && (!post.trim() || post.length > 12000)) { setError("Keep the draft between 1 and 12,000 characters for review."); return; }
    if (request.current) return;
    if (!reviewOnly) generation.current += 1;
    const owner = ++revision.current;
    setProgress(initialProgress());
    bumpEditor();
    const controller = new AbortController();
    request.current = controller;
    const ownsRequest = () => revision.current === owner && request.current === controller;
    setOperation(reviewOnly ? "review" : "generate");
    setBusy(true); setError(""); setNotice("");
    const timeout = setTimeout(() => controller.abort("timeout"), 120000);
    try {
      const input = { learning_text: idea.trim(), style, audience: audience.trim() };
      const generationInput = { ...input, personalize, style_explicit: styleExplicit,
        ...(scope.enabled && { use_knowledge: true, document_ids: scope.ids }) };
      if (!reviewOnly && scope.enabled && scope.ids !== null) {
        const documents = await collection(controller.signal);
        if (!ownsRequest()) return;
        if (scope.ids.some(id => !documents.some(doc => doc.id === id))) {
          setScope({ enabled: true, ids: [], ready: false, reload: (scope.reload || 0) + 1 });
          throw new Error("A selected document is missing. Choose your sources again.");
        }
      }
      const result = await (reviewOnly ? reviewPost({ ...input, post: post.trim(), knowledge: reviewKnowledge }, controller.signal) : streamPost(generationInput, controller.signal, next => {
        if (ownsRequest()) setProgress(next);
      }));
      result.sourceKey = briefKey(input);
      result.brief = input;
      if (ownsRequest()) {
        setAccepted(false);
        if (reviewOnly) {
          // Keep the exact reviewed text aligned with the server's trimmed input.
          setPost(result.post); setCurrentReview(result);
          setNotice(result.judge_status === "reviewed" ? "Review ready. Check the suggested improvements." : "Draft kept. Judge review is unavailable.");
        } else {
          setRestoredReview(null); storage.adopt(null); if (locationNow.current === "/studio") navigate("/studio",{replace:true});
          setReuse(false);
          setPost(result.post); setComparison(result); setCurrentReview(null);
          setSelectedId(result.selected_candidate_id);
          setNotice(result.judge_status === "reviewed" ? "Drafts ready. Read the judge feedback before sharing." : "Drafts ready without a judge recommendation.");
          if (draftRef.current?.checkVisibility()) draftRef.current.focus();
        }
      }
    } catch (err) {
      if (ownsRequest()) setError(controller.signal.aborted ? "The request timed out. Please try again." : err.message || "Unable to connect. Please try again.");
    } finally {
      clearTimeout(timeout);
      if (ownsRequest()) { request.current = null; setBusy(false); }
    }
  }
  function stopWaiting() {
    revision.current += 1;
    const controller = request.current;
    request.current = null;
    controller?.abort();
    setBusy(false);
    setNotice("Stopped waiting. A writer already running may still finish.");
  }
  function reset(preserveImages = false) {
    setScope(knowledgeOff); setReuse(false);
    revision.current += 1;
    generation.current += 1; bumpEditor(); setAccepted(false);
    request.current?.abort(); request.current = null;
    if (!preserveImages) { urls.current.forEach(url => URL.revokeObjectURL(url)); urls.current.clear(); setImages([]); }
    setComparison(null); setCurrentReview(null); setSelectedId(null);
    setIdea(""); setPost(""); setStyle("Practical");
    setStyleExplicit(false);
    setAudience("Founders and small teams"); setError(""); setNotice(""); setBusy(false);
    setTouched({}); setRestoredReview(null);
    setManualEditing(false);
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
  const selected = comparison?.candidates.find(item => item.id === selectedId);
  const manualMatches = currentReview?.post === post && currentReview.sourceKey === sourceKey;
  const originalMatches = selected?.post === post && comparison.sourceKey === sourceKey;
  const restoredMatches = restoredReview?.post === post && restoredReview.sourceKey === sourceKey;
  const visibleReview = manualMatches ? currentReview : restoredMatches ? restoredReview : originalMatches ? null : currentReview;
  const prompt = <Modal open={!!replace} label="Keep unsaved work?" className="command-dialog brief-dialog" onClose={()=>!saving&&setReplace(null)}>
    <div className="brief-confirm"><h2>Keep unsaved work?</h2><p>Save your changes before replacing this Studio session.{images.length>0 && " Image previews will be cleared."}</p>
    {storage.message && <p role="alert">{storage.message}</p>}<div className="brief-actions">
    <Button autoFocus disabled={saving} onClick={()=>setReplace(null)}>Cancel</Button>
    <Button disabled={saving} onClick={()=>{setReplace(null);replace();}}>Continue without saving</Button>
    <Button variant="primary" disabled={saving || !post.trim() || busy || storage.status==="Version conflict"} onClick={async()=>{if(await save()){setReplace(null);replace();}}}>Save changes</Button></div></div>
  </Modal>;
  if (pathname === "/library") return <><DraftLibrary onOpen={id=>guard(()=>open(id))} opening={opening} openError={openError} onChanged={libraryChange}/>{prompt}</>;
  return <div className="app">{prompt}
    <div className="studio-content">
      {historyOpen && saved.id && pathname === "/studio" && <DraftHistory record={saved} dirty={storage.dirty}
        close={() => setHistoryOpen(false)} apply={data => {
          if (storage.record.current !== saved) return;
          hydrate(data, true);
          setHistoryOpen(false);
          setNotice("Saved revision restored.");
        }}/>}
      <header className="studio-heading"><h1>AI Studio</h1><div className="save-actions">
        {saved.id && <Button size="sm" disabled={saving || busy || opening} onClick={() => setHistoryOpen(true)}>History</Button>}
        <span role="status" className="save-indicator">{opening ? "Opening draft…" : storage.status}</span>
        <Button size="sm" variant="primary" disabled={!post.trim() || busy || opening || saving || storage.status==="Saved" || storage.status==="Version conflict"} onClick={save}>Save draft</Button>
        <Button size="sm" disabled={saving || opening} onClick={()=>guard(startNew)}><RotateCcw size={16} aria-hidden="true"/>Start fresh</Button></div></header>
      {(openError || storage.message) && <p role="alert">{openError || storage.message} {storage.status==="Version conflict" && <><Button onClick={copy}>Copy local text</Button> <Button onClick={()=>guard(()=>open(saved.id))}>Open latest saved version</Button></>}</p>}
      <div inert={opening || undefined}>
      <div className={`workspace ${showResults ? "workspace--results" : "workspace--brief"}`}>
        <section className="panel studio-brief" aria-label="Writing brief">
          {showResults && <div className="panel-heading"><h2>The brief</h2></div>}
          <form onSubmit={event=>{event.preventDefault(); if (saving) return; if(post) guard(()=>submit(null)); else submit(null);}}>
            <fieldset disabled={busy}>
              <Field id="idea" label={<>Your idea <span className="label-hint">Be specific. Make it yours.</span></>} error={ideaError}>
                <Textarea id="idea" className="idea-input" placeholder="What happened? Include a detail, a challenge or how you felt, if relevant." value={idea} maxLength={5000} onChange={e => setIdea(e.target.value)} onBlur={() => touch("idea")} error={ideaError} aria-describedby="idea-help" />
              </Field>
              <div className="field-meta" id="idea-help"><span>At least 10 characters</span><span>{idea.length.toLocaleString()} / 5,000</span></div>
              <div className="inspiration"><p>Need a starting point?</p><div className="example-list">{examples.map(([label,text]) => <Button size="sm" key={label} onClick={() => setIdea(text)}>{label}<ArrowUpRight size={16} aria-hidden="true" /></Button>)}</div></div>
              <div className="fields">
                <Field id="style" label="Writing style">
                  <Select id="style" value={styleExplicit ? style : "auto"} onChange={e => {
                    const automatic = e.target.value === "auto";
                    setStyleExplicit(!automatic);
                    setStyle(automatic ? "Practical" : e.target.value);
                  }}>
                    <option value="auto">Automatic (Practical fallback)</option>
                    {["Practical","Storytelling","Thought leadership","Conversational"].map(value => <option key={value}>{value}</option>)}
                  </Select>
                </Field>
                <Field id="audience" label="Who is it for?" error={audienceError}><Input id="audience" value={audience} maxLength={120} onChange={e => setAudience(e.target.value)} onBlur={() => touch("audience")} error={audienceError} /></Field>
              </div>
              {pathname==="/studio" && <BrandStatus checked={personalize} onChange={setPersonalize}
                refresh={brandRevision} generated={!!comparison} applied={comparison?.applied_style}/>}
              {pathname === "/studio" && <KnowledgeControl scope={scope} change={setScope}/>}
              <div className="attachment-heading"><span className="attachment-title"><ImagePlus size={16} aria-hidden="true" /> Add preview images</span><span>Optional</span></div>
              <div className="file-control"><Button size="sm" aria-describedby="image-help" onClick={() => fileRef.current?.click()}>Choose Files</Button><span>{images.length ? `${images.length} of 4 images selected` : "No images selected"}</span></div>
              <input ref={fileRef} id="images" type="file" hidden aria-label="Choose preview images" accept="image/jpeg,image/png,image/webp" multiple onChange={upload} />
              <p className="help" id="image-help">Up to 4 images, 5 MB each. Previews stay in this tab and are excluded from saved drafts.</p>
              {images.length > 0 && <div className="thumbnails">{images.map(image => <div key={image.id}><img src={image.src} alt={image.name} /><Button size="icon" onClick={() => removeImage(image)} aria-label={"Remove " + image.name}><X size={16} aria-hidden="true" /></Button></div>)}</div>}
            </fieldset>
            <Button type="submit" variant="primary" className="generate" disabled={busy || invalidScope(scope) || idea.trim().length < 10 || audience.trim().length < 2}>{busy && operation === "review" ? "Reviewing draft..." : post ? "Compare new drafts" : "Generate & compare"}<ArrowUpRight size={20} aria-hidden="true" /></Button>
            {busy && (operation === "review" ? <p className="help" role="status">Reviewing your current draft...</p> : <WorkflowProgress progress={progress} onCancel={stopWaiting} />)}
            <details className="generation-method"><summary>How your idea is used</summary><p>Your idea goes to Gemini and Groq. Gemini also reviews both drafts. Up to 3 AI calls per generation. Nothing is published automatically.</p></details>
            {!showResults && <Button variant="ghost" size="sm" disabled={busy} onClick={() => setManualEditing(true)}>Write a draft manually</Button>}
          </form>
        </section>
        {showResults && <section className="result-column" aria-busy={busy}>
          <div className="result-heading"><h2>The draft</h2><span className="status-dot">{busy ? (operation === "review" ? "Reviewing" : "Generation in progress") : post ? "Ready to edit" : "Awaiting your idea"}</span></div>
          <PostPreview post={post} images={images} busy={busy} />
          {comparison && pathname === "/studio" && <DraftSources key={generation.current}
            knowledge={comparison.knowledge} consent={reuse} onConsent={setReuse} busy={busy}
            changed={!reviewKnowledge}/>}
          <div className="editor"><div className="editor-heading"><label htmlFor="draft">Refine your draft</label><span>{post.trim() ? post.trim().split(/\s+/).length : 0} words · {post.length} characters</span></div><Textarea ref={draftRef} id="draft" readOnly={busy} maxLength={12000} value={post} placeholder="Your generated draft will appear here. You can also write your own." onChange={e => { bumpEditor(); setPost(e.target.value); setNotice(""); }} /><div className="editor-footer"><span><Check size={14} />{comparison || currentReview ? <a href="#judge-review">View judge feedback</a> : "Review facts and add your voice"}</span><Button size="sm" disabled={!post.trim()} onClick={copy}><Copy size={15} />Copy text</Button></div></div>
          <p className="preview-note">An approximate feed preview. Nothing is published automatically.</p>
          <div className="revision-actions">
          {pathname === "/studio" && comparison?.brief && selectedId && !busy && <RefineDraft
            key={generation.current + "/" + selectedId + "/" + version + "/" + personalize + "/" + reuse}
            snapshot={{ generation: generation.current, version, brief: comparison.brief, candidate_id: selectedId, editor: post,
              knowledge: historical, reuse, applied_style: personalize ? comparison.applied_style : undefined }}
            reviewed={(() => {
              const item = visibleReview ? visibleReview.candidates[0] : selected;
              return !accepted && (visibleReview || comparison).sourceKey === sourceKey && sourceKey === comparison.sourceKey && item?.post === post && item.review
                ? { editor_text: post, review: item.review } : null;
            })()}
            notify={setNotice} onAccept={text => { bumpEditor(); setPost(text); setAccepted(true);
              setNotice("Revision accepted. Review the updated draft when ready."); requestAnimationFrame(() => draftRef.current?.focus()); }} />}
          {post.trim() && <Button size="sm" disabled={busy || (reviewKnowledge && !reuse) || post.length > 12000 || Boolean(validateInput(idea, audience))} onClick={() => submit(null, true)}>Review current draft</Button>}</div>
        </section>}
      </div>
      <JudgePanel accepted={accepted} comparison={comparison} currentReview={visibleReview} selectedId={selectedId} post={post} sourceKey={sourceKey} busy={busy}
        onSelect={candidate => { if (post.trim() && post !== candidate.post && !comparison?.candidates.some(item => item.post === post) && !window.confirm("Replace your edited draft with this original?")) return; bumpEditor(); setAccepted(false); setPost(candidate.post); setSelectedId(candidate.id); setNotice("Draft selected. Review its feedback before sharing."); }} />
      </div>
      {error && <div className="feedback error" role="alert">{error}<Button size="icon" variant="ghost" aria-label="Dismiss error" onClick={() => setError("")}><X size={16} aria-hidden="true" /></Button></div>}
      <div className="feedback success" role="status">{notice}</div>
    </div>
  </div>;
}
