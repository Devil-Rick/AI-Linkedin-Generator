import { Link } from "react-router";
import { Menu, Plus, Search } from "lucide-react";
import Button from "../ui/Button";

export default function Header({ page, onMenu, onSearch, menuOpen }) {
  return <header className="shell-header">
    <Button variant="ghost" size="icon" className="mobile-toggle" aria-label="Open navigation" aria-expanded={menuOpen} aria-controls="mobile-navigation" onClick={onMenu}><Menu size={20} /></Button>
    <div className="header-location"><span className="caption-2">Workspace</span><span aria-hidden="true">/</span><span className="title-4">{page?.label || "Page not found"}</span></div>
    <div className="header-actions"><Button variant="ghost" size="icon" aria-label="Search pages" onClick={onSearch}><Search size={18} /></Button><Link to="/studio" className="ui-button ui-button--primary ui-button--sm button-sm header-create"><Plus size={18} aria-hidden="true" />Create post</Link></div>
  </header>;
}
