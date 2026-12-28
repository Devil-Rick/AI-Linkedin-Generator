import { useEffect, useRef, useState } from "react";
import { ChevronDown, Check } from "lucide-react";
import { choices, formFrom, readProfile, resetProfile, saveBody, saveProfile } from "../lib/brand";
import Button from "./ui/Button";
import { Field, Input, Select, Textarea } from "./ui/Field";
import Modal from "./layout/Modal";
import GeometricIllustration from "./overview/GeometricIllustration";
import BrandSamples, { title } from "./BrandSamples";
import "./brand.css";

function Group({label, children}) {
  return <details className="dna-group"><summary>{label}<ChevronDown size={18}/></summary>
    <div className="dna-grid">{children}</div></details>;
}

function Preferences({form,edit}) {
  function select(field) {
    const [label,...options] = choices[field];
    const id = "dna-" + field;
    const approved = form.approved.find(s=>s.field===field);
    return <Field id={id} key={field} label={label}>
      <Select id={id} value={form[field] || ""} onChange={e=>edit({[field]:e.target.value,
        edited_evidence:form.edited_evidence.filter(e=>(e.metric==="closing_question"?"ending":"first_person")!==field)})}>
        <option value="">{approved ? "Use approved · " + title(approved.value) : "No preference"}</option>
        {options.map(v=><option value={v} key={v}>{title(v)}</option>)}
      </Select>
    </Field>;
  }
  function text(field,label,list=false) {
    const Control = list ? Textarea : Input;
    return <Field key={field} id={"dna-"+field} label={label}>
      <Control id={"dna-"+field} value={form[field] || ""} maxLength={list?undefined:120}
        autoComplete="off" onChange={e=>edit({[field]:e.target.value})}/>
    </Field>;
  }
  return <>
    <h2>Writing preferences</h2>
    <p>Your choices take priority over approved suggestions. Leave any field open.</p>
    <div className="dna-grid">{["tone","post_length","detail","first_person"].map(select)}</div>
    <Group label="Structure and flow">{["sentence","paragraph","narrative","opening","ending"].map(select)}</Group>
    <Group label="Expressions, emoji and hashtags">
      {["emoji","hashtags"].map(select)}
      <p>Use one expression per line, up to five per field and 40 characters each. Approved phrases may reach writers. Keep private details out.</p>
      {text("preferred","Preferred expressions",true)}{text("avoided","Expressions to avoid",true)}
    </Group>
    <Group label="Professional background">
      <p>Optional context for your local profile. These details stay out of writing prompts.</p>
      {text("role","Professional role")}{text("industry","Industry")}{text("audience","Target audience")}
      <p>Use one goal or pillar per line, up to five each and 120 characters per line.</p>
      {text("goals","Writing goals",true)}{text("pillars","Content pillars",true)}
    </Group>
    {!!form.approved.length && <section className="dna-approved">
      <h3>Approved preferences</h3>
      {form.approved.map(s=><div key={s.field} className="dna-row">
        <div>{choices[s.field][0]} · {title(s.value)}
          <p>{s.evidence.support} of {s.evidence.eligible} samples{form[s.field] && " · Your explicit choice takes priority"}</p>
        </div>
        <Button size="sm" aria-label={"Remove approved "+choices[s.field][0]} onClick={()=>edit({approved:form.approved.filter(x=>x!==s)})}>Remove</Button>
      </div>)}
    </section>}
  </>;
}

export default function BrandWorkspace({active, onSaved}) {
  const [record,setRecord] = useState(null);
  const [form,setForm] = useState(null);
  const [baseline,setBaseline] = useState(null);
  const [busy,setBusy] = useState("");
  const [error,setError] = useState("");
  const [conflict,setConflict] = useState(false);
  const [dialog,setDialog] = useState("");
  const [pending,setPending] = useState(false);
  const [epoch,setEpoch] = useState(0);
  const request = useRef(null);
  const dirty = form && Object.keys({...form,...baseline}).some(key=>
    JSON.stringify(form[key] ?? "") !== JSON.stringify(baseline[key] ?? ""));

  function edit(patch) {
    setForm(old=>({...old,...patch}));
    if (!conflict) setError("");
  }
  async function run(action) {
    if (request.current) return;
    const controller = new AbortController();
    request.current = controller;
    const timer = setTimeout(()=>controller.abort(),30000);
    setBusy(action); setError("");
    try {
      const saved = action==="load" ? await readProfile(controller.signal)
        : action==="save" ? await saveProfile(saveBody(form,record),controller.signal)
        : await resetProfile(record,controller.signal);
      if (controller !== request.current) return;
      const acknowledged = formFrom(saved);
      setRecord(saved || null);
      setBaseline(acknowledged);
      setForm(current=>action!=="save" || current===form ? acknowledged : current);
      setConflict(false);
      if (action==="reset") { setEpoch(n=>n+1); setPending(false); }
      if (action!=="load") onSaved();
    } catch (err) {
      if (request.current!==controller) return;
      if (err.status===409) setConflict(true);
      setError(err.name==="AbortError" ? "Request timed out. Reload to confirm the saved profile." :
        err instanceof TypeError || err instanceof SyntaxError ? "Couldn’t confirm the profile. Check your connection and retry." : err.message);
    } finally {
      clearTimeout(timer);
      if (controller===request.current) { request.current=null; setBusy(""); }
    }
  }
  useEffect(()=>{
    if (active && !dirty && !conflict) run("load");
  },[active]);
  useEffect(()=>()=>{request.current?.abort();request.current=null;},[]);
  useEffect(()=>{
    if (!dirty && !pending && !busy) return;
    const warn = e=>{e.preventDefault();e.returnValue="";};
    window.addEventListener("beforeunload",warn);
    return ()=>window.removeEventListener("beforeunload",warn);
  },[dirty,pending,busy]);

  const status = busy==="load" ? "Loading…" : busy==="reset" ? "Resetting…" :
    busy==="save" ? "Saving…" : conflict ? "Version conflict" : error ? "Changes not confirmed" :
    dirty ? "Unsaved changes" : record ? "Saved · v"+record.version : "New profile";
  const resetting = dialog==="reset";
  const locked = busy==="reset" || busy==="load";
  return <div className="dna-page" hidden={!active} inert={active?undefined:true}>
    <div className="dna-head">
      <div><h1>Brand DNA</h1><p>Set your writing preferences or explore patterns in your own work.</p>
        <a className="dna-jump" href="#writing-samples">Go to writing samples ↓</a>
      </div>
      <div className="dna-art" aria-hidden="true"><GeometricIllustration kind="brand-dna"/></div>
    </div>
    <div className="dna-bar">
      <span role="status">{!dirty && record && !busy && !error && <Check size={16}/>}{status}</span>
      {form && <Button variant="primary" disabled={!dirty || !!busy || conflict} onClick={()=>run("save")}>Save profile</Button>}
    </div>
    {error && <div className="dna-error" role="alert">{error}
      <Button size="sm" disabled={!!busy} onClick={()=>dirty ? setDialog("reload") : run("load")}>{form?"Reload saved profile":"Retry"}</Button>
    </div>}
    {form && <fieldset disabled={locked} className="dna-columns">
      <section className="dna-preferences">
        <div className="dna-identity">
          <Field id="dna-name" label="Profile name"><Input id="dna-name" placeholder="Name your writing profile" value={form.name}
            maxLength={80} autoComplete="off" onChange={e=>edit({name:e.target.value})}/></Field>
          <label className="dna-check"><input type="checkbox" role="switch" checked={form.enabled}
            onChange={e=>edit({enabled:e.target.checked})}/>Personalization {form.enabled?"on":"off"}</label>
        </div>
        <Preferences form={form} edit={edit}/>
        <div className="dna-foot">
          <p>One profile is shared in this local workspace. Changes take effect when you save.</p>
          {record && <Button variant="ghost" size="sm" disabled={!!busy || conflict} onClick={()=>setDialog("reset")}>Reset profile</Button>}
        </div>
      </section>
      <BrandSamples key={epoch} form={form} edit={edit} onPending={setPending}/>
    </fieldset>}
    {active && dialog && <Modal open className="command-dialog brief-dialog" label={resetting?"Reset profile":"Reload saved profile"} onClose={()=>setDialog("")}>
      <div className="brief-confirm"><h2>{resetting?"Reset this profile?":"Reload the saved profile?"}</h2>
        <p>{resetting?"This removes the active profile, local edits and pending samples. Saved drafts stay intact and can retain their historical writing preferences.":"This replaces your unsaved settings with the latest saved profile. Your samples stay in this tab."}</p>
        <div className="brief-actions">
          <Button onClick={()=>setDialog("")}>Cancel</Button>
          <Button variant="primary" onClick={()=>{setDialog("");run(resetting?"reset":"load");}}>{resetting?"Confirm reset":"Discard edits and reload"}</Button>
        </div>
      </div>
    </Modal>}
  </div>;
}
