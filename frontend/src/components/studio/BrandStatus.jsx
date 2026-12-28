import { useEffect, useState } from "react";
import { Link } from "react-router";
import { readProfile } from "../../lib/brand";
import Button from "../ui/Button";

export default function BrandStatus({refresh, checked, onChange, applied, generated}) {
  const [status,setStatus] = useState("Checking profile…");
  const [retry,setRetry] = useState(0);
  useEffect(()=>{
    let controller;
    function load() {
      controller?.abort();
      const current = controller = new AbortController();
      const timeout = setTimeout(()=>current.abort(),15000);
      readProfile(current.signal).then(profile=>{
        if (controller!==current) return;
        const available = profile && (profile.approved.length || Object.values(profile.explicit)
          .some(v=>typeof v==="string" || v.length));
        setStatus(!profile ? "No saved profile" : !profile.enabled ? "Profile disabled" :
          !available ? "No writing preferences" : "Available for next generation · v"+profile.version);
      }).catch(()=>{if (controller===current) setStatus("Unavailable");}).finally(()=>clearTimeout(timeout));
    }
    load();
    window.addEventListener("focus",load);
    return ()=>{window.removeEventListener("focus",load);controller?.abort();controller=null;};
  },[refresh,retry]);
  return <div className="dna-studio">
    <label className="dna-check"><input type="checkbox" checked={checked}
      onChange={e=>onChange(e.target.checked)}/>Use Brand DNA when available</label>
    <div role="status">{!checked && "Off for this request · "}{status}</div>
    {status==="Unavailable" ? <>Check the local service or uncheck Brand DNA to continue. <Button size="sm" onClick={()=>setRetry(n=>n+1)}>Retry profile</Button></>
      : <Link to="/brand-dna">Manage Brand DNA</Link>}
    {generated && <p>{applied ? "Applied to this draft · v"+applied.version : "This draft was generated without Brand DNA."}</p>}
  </div>;
}
