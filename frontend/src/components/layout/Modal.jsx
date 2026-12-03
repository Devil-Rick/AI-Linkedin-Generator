import { useEffect, useRef } from "react";
import EnergizedSurface from "../ui/EnergizedSurface";

// Native dialog supplies the top layer, background inertness and focus containment.
export default function Modal({ open, onClose, label, id, className = "", children }) {
  const ref = useRef(null);
  useEffect(() => {
    const dialog = ref.current;
    if (!open) return;
    const previous = document.activeElement;
    const overflow = document.body.style.overflow;
    dialog.showModal();
    document.body.style.overflow = "hidden";
    return () => {
      dialog.close();
      document.body.style.overflow = overflow;
      const destination = previous?.isConnected && previous.checkVisibility() ? previous : document.getElementById("main-content");
      destination?.focus({ preventScroll: true });
    };
  }, [open]);
  return <dialog ref={ref} id={id} aria-label={label} className={`editorial-dialog energized-surface ${className}`} data-energy="hover"
    onKeyDown={event => {
      if (event.key !== "Tab") return;
      const controls = [...ref.current.querySelectorAll('a[href], button:not(:disabled), input:not(:disabled), [tabindex="0"]')].filter(element => element.checkVisibility());
      const first = controls[0], last = controls.at(-1);
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
    }}
    onCancel={event => { event.preventDefault(); onClose(); }}
    onClick={event => {
      if (event.target !== event.currentTarget) return;
      const bounds = event.currentTarget.getBoundingClientRect();
      if (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom) onClose();
    }}><EnergizedSurface />{children}</dialog>;
}
