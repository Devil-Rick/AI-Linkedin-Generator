import { NavLink, Link } from "react-router";
import { House, SquarePen, Menu, Plus, X } from "lucide-react";
import Button from "../ui/Button";
import Modal from "./Modal";
import { navigation } from "./navigation";

export default function MobileNavigation({ open, onOpen, onClose }) {
  return <>
    <nav className="mobile-bottom" aria-label="Mobile navigation">
      <NavLink to="/" end><House size={20} aria-hidden="true" /><span>Overview</span></NavLink>
      <NavLink to="/studio"><SquarePen size={20} aria-hidden="true" /><span>Studio</span></NavLink>
      <button type="button" onClick={onOpen} aria-expanded={open} aria-controls="mobile-navigation"><Menu size={20} aria-hidden="true" /><span>More</span></button>
    </nav>
    <Modal open={open} onClose={onClose} label="Your workspace" id="mobile-navigation" className="mobile-dialog">
      <div className="mobile-panel"><div className="mobile-menu-heading"><h2>Your workspace</h2><Button variant="ghost" size="icon" aria-label="Close navigation" onClick={onClose} autoFocus><X size={20} /></Button></div>
        <nav aria-label="All pages"><Link to="/studio" onClick={onClose}><Plus size={20} aria-hidden="true" />New post</Link>
          {navigation.map(({ path, label, icon: Icon }) => <NavLink key={path} to={path} end onClick={onClose}><Icon size={20} strokeWidth={1.5} aria-hidden="true" />{label}{!["/knowledge", "/brand-dna", "/", "/studio", "/settings"].includes(path) && <small>Planned</small>}</NavLink>)}
        </nav><p className="mobile-note">Your current work stays in this tab.</p>
      </div>
    </Modal>
  </>;
}
