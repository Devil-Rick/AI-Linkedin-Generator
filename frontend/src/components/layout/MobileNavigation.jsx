import { Feather, X } from "lucide-react";
import Button from "../ui/Button";
import Modal from "./Modal";
import { Navigation } from "./Sidebar";

export default function MobileNavigation({ open, onClose }) {
  return <Modal open={open} onClose={onClose} label="Mobile navigation" id="mobile-navigation" className="mobile-dialog">
    <div className="mobile-panel"><div className="mobile-brand"><span className="brand"><Feather size={24} />PostWave AI</span><Button variant="ghost" size="icon" aria-label="Close navigation" onClick={onClose} autoFocus><X size={20} /></Button></div>
      <Navigation onNavigate={onClose} /><p className="mobile-note caption-2">Your ideas deserve a place to grow.</p>
    </div>
  </Modal>;
}
