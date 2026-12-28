import { useEffect, useRef, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import Button from "./ui/Button";
import { Select, Textarea } from "./ui/Field";
import { analyzeSamples, choices, lengthOf } from "../lib/brand";

const states = {eligible:"Eligible", too_short:"Too short for suggestions", no_words:"No words", empty:"Empty"};
export const title = value => value[0].toUpperCase() + value.slice(1);

function Suggestion({item, explanation, onChoose, explicit}) {
  const [editing, setEditing] = useState(false);
  const [value,setValue] = useState("");
  const [label,...options] = choices[item.field];
  return <div className="dna-suggestion">
    <h4>{label} · {title(item.value)}</h4>
    <p>{explanation} See samples {item.evidence.samples.join(", ")}.</p>
    {explicit && <p>Your own choice ({explicit}) takes priority. Modify to replace it.</p>}
    {editing && <Select autoFocus aria-label={"Change " + label} value={value} onChange={e=>setValue(e.target.value)}>
      <option value="">Choose a replacement</option>
      {options.filter(v=>v!==item.value).map(v=><option key={v} value={v}>{title(v)}</option>)}
    </Select>}
    <div className="dna-actions">
      {editing ? <>
        <Button size="sm" disabled={!value} onClick={()=>onChoose(item,value)}>Use choice</Button>
        <Button size="sm" onClick={()=>setEditing(false)}>Cancel</Button>
      </> : <>
        <Button size="sm" onClick={()=>onChoose(item,item.value)}>Accept</Button>
        <Button size="sm" onClick={()=>setEditing(true)}>Modify</Button>
        <Button size="sm" variant="ghost" onClick={()=>onChoose(item,null)}>Reject</Button>
      </>}
    </div>
  </div>;
}

function Insights({result, form, decide}) {
  const {samples,aggregate,eligible_count:count} = result;
  const median = aggregate.numeric.word_count?.median;
  return <section className="dna-insights">
    <h3>Measured patterns</h3>
    <p role="status">{count} of {samples.length} eligible{count > 0 && ` · Median length of ${median} words`}</p>
    {samples.map(({sample,status,metrics:m,duplicate_of})=><details key={sample}>
      <summary>Sample {sample} · {status === "duplicate" ? "Duplicate of " + duplicate_of : states[status]}{m && " · " + m.word_count + " words"}</summary>
      {m && <p>{m.sentence_count} sentences · {m.paragraphs} paragraphs · {m.average_sentence_length.toFixed(1)} words per sentence · {m.first_person} first-person words · {m.questions} question marks · {m.hashtags} hashtags</p>}
    </details>)}
    {count < 2 && <p>Suggestions need two different samples with at least 50 words and three sentences each. Shorter samples still show measurements.</p>}
    {count >= 2 && <>
      {["first_person","closing_question"].map(key=>{
        const pattern = aggregate.patterns[key];
        return <p key={key}>{pattern.support} of {count} {key==="first_person"?"used first-person words":"ended with a question mark"}.{pattern.mixed && " The examples differ."}</p>;
      })}
      <h3>Suggested preferences</h3>
      <p>Patterns can reflect the topic. Only choices you accept or modify will be included when you save.</p>
      {!result.suggestions.length && <p>No suggestions to review.</p>}
      {result.suggestions.map(s=><Suggestion key={s.field} item={s} explanation={result.explanations[s.field]}
        explicit={form[s.field]} onChoose={decide}/>)}
    </>}
    <p className="caption-3">{result.limitations[0]}</p>
  </section>;
}

export default function BrandSamples({form, edit, onPending}) {
  const [samples,setSamples] = useState([{id:1,text:""}]);
  const next = useRef(2);
  const [permission,setPermission] = useState(false);
  const [result,setResult] = useState(null);
  const [error,setError] = useState("");
  const [busy,setBusy] = useState(false);
  const request = useRef(null);
  const [notice,setNotice] = useState("");
  const [collapsed,setCollapsed] = useState(false);
  const resultsHeading = useRef(null);
  const feedback = useRef(null);
  const total = samples.reduce((n,s)=>n+lengthOf(s.text),0);
  const invalid = total > 15000 || samples.some(s=>lengthOf(s.text)>5000);
  useEffect(()=>()=>request.current?.abort(),[]);
  function change(rows) {
    request.current?.abort();
    request.current = null;
    setBusy(false); setResult(null); setError(""); setNotice(""); setCollapsed(false);
    setSamples(rows);
    onPending(rows.some(s=>s.text.trim()));
    if (!rows.some(s=>s.text.trim())) setPermission(false);
  }
  async function analyze() {
    if (request.current || !permission || invalid) return;
    const controller = new AbortController();
    request.current = controller;
    setBusy(true); setError(""); setNotice(""); setResult(null);
    const timeout = setTimeout(()=>controller.abort(),30000);
    try {
      const data = await analyzeSamples(samples.map(s=>s.text),controller.signal);
      if (request.current === controller) {
        setResult(data);
        if (data.eligible_count >= 2) {
          setCollapsed(true);
          requestAnimationFrame(()=>resultsHeading.current?.focus());
        }
      }
    } catch {
      if (request.current === controller) setError("Analysis failed. Your samples are still here. Try again.");
    } finally {
      clearTimeout(timeout);
      if (request.current === controller) { request.current=null; setBusy(false); }
    }
  }
  function decide(item, value) {
    const {field,evidence} = item;
    if (value) {
      const approved = form.approved.filter(s=>s.field!==field);
      if (value === item.value) edit({approved:[...approved,item]});
      else edit({[field]:value, approved, edited_evidence:[
        ...form.edited_evidence.filter(e=>e.metric!==evidence.metric),evidence]});
    }
    setResult({...result,suggestions:result.suggestions.filter(s=>s.field!==field)});
    setNotice(choices[field][0] + (value ? " selected. Save profile to apply." : " rejected."));
    requestAnimationFrame(()=>feedback.current?.focus({preventScroll:true}));
  }
  return <aside className="dna-samples" id="writing-samples" tabIndex={-1}>
    <div className="dna-row"><h2>Writing samples</h2><span>{samples.length} / 5</span></div>
    <p>Optional. The local server analyzes samples temporarily. Nothing you paste here is saved.</p>
    {result && <div className="dna-actions">
      <Button size="sm" aria-expanded={!collapsed} aria-controls="sample-editor"
        onClick={()=>setCollapsed(!collapsed)}>{collapsed?"Edit samples":"Hide samples"}</Button>
      {collapsed && <Button size="sm" variant="ghost" onClick={()=>change([])}>Clear samples</Button>}
    </div>}
    <div id="sample-editor" hidden={collapsed}>
    {samples.map(({id,text},i)=><div key={id} className="dna-sample">
      <div className="dna-row">
        <label htmlFor={"sample-"+id}>Sample {i+1}</label>
        <small>{lengthOf(text).toLocaleString()} / 5,000</small>
        <Button size="icon" variant="ghost" aria-label={"Remove sample "+(i+1)} onClick={()=>change(samples.filter(s=>s.id!==id))}><Trash2 size={16}/></Button>
      </div>
      <Textarea id={"sample-"+id} value={text} autoComplete="off" placeholder="Paste a post or a short article…"
        onChange={e=>change(samples.map(s=>s.id===id?{id,text:e.target.value}:s))}/>
    </div>)}
    <div className="dna-actions">
      <Button size="sm" disabled={samples.length>=5} onClick={()=>{
        const id=next.current++;
        change([...samples,{id,text:""}]);
        requestAnimationFrame(()=>document.getElementById("sample-"+id)?.focus());
      }}><Plus size={16}/>Add sample</Button>
      <Button size="sm" variant="ghost" disabled={!total && !samples.length} onClick={()=>change([])}>Clear samples</Button>
    </div>
    <p>{total.toLocaleString()} / 15,000 characters in total</p>
    {invalid && <p role="alert">Use up to 5,000 characters per sample and 15,000 in total.</p>}
    <label className="dna-check"><input type="checkbox" checked={permission} onChange={e=>setPermission(e.target.checked)}/>I have permission to use these samples.</label>
    <Button disabled={busy || !permission || invalid || !samples.some(s=>s.text.trim())} onClick={analyze}>
      {busy?"Analyzing…":"Analyze samples"}
    </Button>
    </div>
    {error && <p role="alert">{error}</p>}
    <div role="status" ref={feedback} tabIndex={-1}>{notice}</div>
    {result && <div ref={resultsHeading} tabIndex={-1} className="dna-results">
      <Insights result={result} form={form} decide={decide}/>
    </div>}
  </aside>;
}
