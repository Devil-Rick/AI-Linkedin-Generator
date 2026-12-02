import { useEffect, useState } from "react";
import { Link, NavLink, useLocation } from "react-router";
import { Feather, PanelLeftClose, PanelLeftOpen, Plus } from "lucide-react";
import Button from "../ui/Button";
import { navigation } from "./navigation";

export function Navigation({ compact = false, onNavigate }) {
  const { pathname } = useLocation();
  const [dismissed, setDismissed] = useState(false);
  const [tooltipTop, setTooltipTop] = useState(0);
  useEffect(() => {
    const dismiss = event => { if (event.key === "Escape") setDismissed(true); };
    const scroll = () => setDismissed(true);
    document.addEventListener("keydown", dismiss);
    window.addEventListener("scroll", scroll, true);
    return () => { document.removeEventListener("keydown", dismiss); window.removeEventListener("scroll", scroll, true); };
  }, []);
  function reveal(event) { setDismissed(false); setTooltipTop(Math.min(event.currentTarget.getBoundingClientRect().top, window.innerHeight - 48)); }
  const index = navigation.findIndex(item => item.path === pathname);
  return <nav aria-label="Workspace" className={`workspace-nav ${compact ? "compact" : ""}`}
    onKeyDown={event => { if (event.key === "Escape") setDismissed(true); }}>
    <span aria-hidden="true" className="nav-selection" style={{ transform: `translateY(${Math.max(index, 0) * 48}px)`, opacity: index < 0 ? 0 : 1 }} />
    {navigation.map(({ path, label, icon: Icon, color }) => <div className="nav-item" key={path}
      onPointerEnter={reveal} onFocus={reveal}>
      <NavLink to={path} end className="nav-link title-4" aria-label={label} data-cursor-accent="true"
        onClick={onNavigate} style={{ "--feature-color": `var(--feature-${color})` }}>
        <Icon size={20} aria-hidden="true" /><span className="nav-label">{label}</span>
        {path === pathname && <span className="active-dot" aria-hidden="true" />}
      </NavLink>
      {compact && !dismissed && <span role="tooltip" className="nav-tooltip" style={{ top: tooltipTop }}>{label}{path !== "/studio" && path !== "/" ? " · Planned" : ""}</span>}
    </div>)}
  </nav>;
}

export default function Sidebar({ collapsed, onToggle }) {
  return <aside className={`desktop-sidebar ${collapsed ? "is-collapsed" : ""}`} aria-label="Sidebar">
    <div className="sidebar-surface" aria-hidden="true" />
    <Link to="/" className="sidebar-brand brand" aria-label="PostWave AI overview"><Feather size={24} aria-hidden="true" /><span className="nav-label">PostWave <span className="ai-badge">AI</span></span></Link>
    <Link to="/studio" className="sidebar-create ui-button ui-button--primary ui-button--sm button-sm" aria-label="Create post"><Plus size={20} aria-hidden="true" /><span className="nav-label">Create post</span></Link>
    <Navigation compact={collapsed} />
    <div className="sidebar-bottom">
      <div className="workspace-identity"><span className="workspace-monogram" aria-hidden="true">P</span><div className="nav-label"><p className="title-4">Personal workspace</p><p className="caption-5">Ideas into influence</p></div></div>
      <Button variant="ghost" className="collapse-control" onClick={onToggle} aria-expanded={!collapsed} aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}>
        {collapsed ? <PanelLeftOpen size={20} /> : <PanelLeftClose size={20} />}<span className="nav-label button-sm">Collapse sidebar</span>
      </Button>
    </div>
  </aside>;
}
