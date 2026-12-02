import { useEffect, useRef } from "react";

export default function CursorAccent() {
  const ref = useRef(null);
  useEffect(() => {
    const allowed = matchMedia("(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)");
    const dot = ref.current;
    let frame = 0;
    const hide = () => { cancelAnimationFrame(frame); dot.style.opacity = "0"; };
    function move(event) {
      if (!allowed.matches || event.buttons || event.pointerType !== "mouse" || !event.target.closest('[data-cursor-accent="true"]')) { hide(); return; }
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => { dot.style.transform = `translate3d(${event.clientX + 12}px, ${event.clientY + 12}px, 0)`; dot.style.opacity = "1"; });
    }
    window.addEventListener("pointermove", move, { passive: true });
    window.addEventListener("keydown", hide);
    window.addEventListener("pointerdown", hide);
    document.documentElement.addEventListener("pointerleave", hide);
    window.addEventListener("blur", hide);
    window.addEventListener("resize", hide);
    window.addEventListener("scroll", hide, true);
    allowed.addEventListener("change", hide);
    return () => { hide(); window.removeEventListener("keydown", hide); window.removeEventListener("pointerdown", hide); window.removeEventListener("pointermove", move); document.documentElement.removeEventListener("pointerleave", hide); window.removeEventListener("blur", hide); window.removeEventListener("resize", hide); window.removeEventListener("scroll", hide, true); allowed.removeEventListener("change", hide); };
  }, []);
  return <span ref={ref} aria-hidden="true" className="cursor-accent" />;
}
