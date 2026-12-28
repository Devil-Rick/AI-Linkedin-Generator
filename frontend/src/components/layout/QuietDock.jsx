import { memo, useEffect, useRef, useState } from "react";
import { Link, NavLink, useLocation } from "react-router";
import { Plus } from "lucide-react";
import { navigation } from "./navigation";

const items = [{ path: "/studio", label: "New post", icon: Plus }, ...navigation];
export default memo(function QuietDock() {
  const [engaged, setEngaged] = useState(null);
  const [handoff, setHandoff] = useState(false);
  const dock = useRef(null);
  const { pathname } = useLocation();
  useEffect(() => { setEngaged(null); }, [pathname]);
  useEffect(() => {
    const clear = () => setEngaged(null);
    window.addEventListener("blur", clear); window.addEventListener("resize", clear); document.addEventListener("dragstart", clear);
    return () => { window.removeEventListener("blur", clear); window.removeEventListener("resize", clear); document.removeEventListener("dragstart", clear); };
  }, []);
  function reveal(index) { setHandoff(engaged !== null); setEngaged(index); }
  function key(event) {
    if (event.key === "Escape") { setEngaged(null); return; }
    if (!["ArrowUp", "ArrowDown", "Home", "End"].includes(event.key)) return;
    event.preventDefault();
    const links = [...dock.current.querySelectorAll("a")], current = links.indexOf(document.activeElement);
    const next = event.key === "Home" ? 0 : event.key === "End" ? links.length - 1 : (current + (event.key === "ArrowDown" ? 1 : -1) + links.length) % links.length;
    links[next].focus();
  }
  return <nav ref={dock} className="quiet-dock" aria-label="Workspace" data-engaged={engaged !== null || undefined} data-handoff={handoff || undefined}
    onPointerLeave={() => setEngaged(null)} onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) setEngaged(null); }} onKeyDown={key}>
    {items.map(({ path, label, icon: Icon }, index) => {
      const Tag = index === 0 ? Link : NavLink;
      return <div className="dock-slot" key={label}>
        {(index === 1 || index === 8) && <span className="dock-separator" />}
        <Tag to={path} {...(index ? { end: true } : { state: { newDraft: true } })} className={`dock-link ${index === 0 ? "dock-new" : ""}`} aria-label={label} data-engaged={engaged === index || undefined}
          onPointerEnter={event => { if (event.pointerType === "mouse" && matchMedia("(hover:hover) and (pointer:fine)").matches) { delete document.documentElement.dataset.inputMode; reveal(index); } }}
          onFocus={event => { if (event.currentTarget.matches(":focus-visible")) reveal(index); }} onClick={() => setEngaged(null)}>
          <Icon size={20} strokeWidth={1.5} aria-hidden="true" /><span className="dock-label" aria-hidden="true">{label}</span>
        </Tag>
      </div>;
    })}
  </nav>;
});
