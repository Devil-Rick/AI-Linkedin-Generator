import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { Search, X } from "lucide-react";
import Modal from "./Modal";
import Button from "../ui/Button";
import { navigation } from "./navigation";

export default function CommandPalette({ open, onClose }) {
  const [query, setQuery] = useState("");
  const [index, setIndex] = useState(0);
  const list = useRef(null);
  const navigate = useNavigate();
  const results = navigation.filter(item => item.label.toLowerCase().includes(query.toLowerCase()));
  useEffect(() => {
    list.current?.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: "nearest", behavior: "instant" });
  }, [index, query]);
  function choose(item) { if (!item) return; onClose(); navigate(item.path); }
  return <Modal open={open} onClose={onClose} label="Quick navigation" className="command-dialog">
    <div className="command-content"><div className="command-search"><Search size={20} aria-hidden="true" />
      <input className="body-3" autoFocus aria-label="Search pages" role="combobox" aria-expanded="true" aria-controls="page-results" aria-autocomplete="list" aria-activedescendant={results[index] ? `page-option-${index}` : undefined}
        value={query} placeholder="Go to a page…" onChange={event => { setQuery(event.target.value); setIndex(0); }}
        onKeyDown={event => { if (["ArrowDown", "ArrowUp", "Enter"].includes(event.key)) { event.preventDefault(); if (event.key === "Enter") choose(results[index]); else setIndex(current => results.length ? (current + (event.key === "ArrowDown" ? 1 : -1) + results.length) % results.length : 0); } }} />
      <Button variant="ghost" size="icon" aria-label="Close quick navigation" onClick={onClose}><X size={18} /></Button></div>
      <ul ref={list} id="page-results" role="listbox" aria-label="Pages">{results.map((item, i) => <li key={item.path} id={`page-option-${i}`} role="option" aria-selected={i === index} onPointerMove={() => setIndex(i)} onClick={() => choose(item)}>
        <item.icon size={20} aria-hidden="true" style={{ color: `var(--feature-${item.color})` }} /><span>{item.label}</span>{item.path !== "/knowledge" && item.path !== "/brand-dna" && item.path !== "/studio" && item.path !== "/" && item.path !== "/settings" && <small className="caption-5">Planned</small>}
      </li>)}</ul>{!results.length && <p role="status" className="command-empty">No matching pages. Try “Studio”.</p>}
      <p className="command-help caption-5"><span><kbd>↑ ↓</kbd> Choose</span><span><kbd>Enter</kbd> Open</span><span><kbd>Esc</kbd> Close</span></p>
    </div>
  </Modal>;
}
