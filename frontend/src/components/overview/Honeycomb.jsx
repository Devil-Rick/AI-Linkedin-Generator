import { memo, useEffect, useState } from "react";
import { Link } from "react-router";
import { navigation } from "../layout/navigation";
import EnergizedSurface from "../ui/EnergizedSurface";
import GeometricIllustration from "./GeometricIllustration";
const HexMaterial = memo(EnergizedSurface);

export default memo(function Honeycomb({ hasWork }) {
  const [hovered, setHovered] = useState(null);
  const [focused, setFocused] = useState(null);
  useEffect(() => {
    const clear = () => setHovered(null);
    window.addEventListener("blur", clear); window.addEventListener("resize", clear);
    document.addEventListener("keydown", clear); document.addEventListener("dragstart", clear);
    return () => { window.removeEventListener("blur", clear); window.removeEventListener("resize", clear); document.removeEventListener("keydown", clear); document.removeEventListener("dragstart", clear); };
  }, []);
  const engaged = hovered || focused;
  return <section className="honeycomb" aria-label="Your connected workspace" data-engaged={engaged || undefined} onPointerLeave={() => setHovered(null)}>
    {navigation.filter(item => item.path !== "/").map(item => {
      const kind = item.path.slice(1), central = kind === "studio";
      const title = central ? hasWork ? "Continue writing" : "Start writing" : item.label;
      return <Link key={kind} to={item.path} className={`hex-node energized-surface ${central ? "central" : ""}`} data-node={kind} data-engaged={engaged === kind || undefined} aria-label={central ? `${title} in AI Studio` : item.label}
        onPointerEnter={event => { if (event.pointerType === "mouse" && matchMedia("(hover:hover) and (pointer:fine)").matches) { delete document.documentElement.dataset.inputMode; setHovered(kind); } }}
        onPointerLeave={() => setHovered(null)} onFocus={event => { if (event.currentTarget.matches(":focus-visible")) setFocused(kind); }} onBlur={() => setFocused(null)}
        onClick={() => { setHovered(null); setFocused(null); }}>
        <HexMaterial shape="hexagon" />
        {/* Native link semantics; this transparent polygon is the hit target.
            Decorative SVG layers never intercept the pointer. */}
        <span className="hex-hit" aria-hidden="true" />
        <span className="hex-content"><GeometricIllustration kind={kind} /><strong>{title}</strong><small>{central ? "AI Studio →" : kind === "settings" ? "Appearance & preferences" : kind === "brand-dna" ? "Writing preferences" : kind === "knowledge" ? "Documents & notes" : "Planned"}</small></span>
      </Link>;
    })}
  </section>;
});
