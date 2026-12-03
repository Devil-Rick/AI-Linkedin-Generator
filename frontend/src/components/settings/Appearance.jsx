import { useState } from "react";
import { Link } from "react-router";
import { ArrowRight, Check } from "lucide-react";
import { themes, useTheme, setTheme } from "../../lib/theme";
import EnergizedSurface from "../ui/EnergizedSurface";
import GeometricIllustration from "../overview/GeometricIllustration";
import Button from "../ui/Button";
import { useCursorEnabled, setCursorEnabled } from "../../lib/cursorPreference";

export default function Appearance() {
  const theme = useTheme();
  const cursorEnabled = useCursorEnabled();
  const [message, setMessage] = useState("");
  function choose(option) {
    const saved = setTheme(option.id);
    setMessage(saved ? `${option.name} selected. Saved on this browser.` : `${option.name} selected for this visit. Browser storage is unavailable.`);
  }
  return <section className="appearance-page" aria-labelledby="appearance-title">
    <header className="appearance-heading">
      <h1 id="appearance-title">Appearance</h1>
      <p>Choose the light you work in. Your writing stays exactly where it is.</p>
    </header>
    <div className="appearance-options" role="group" aria-label="Color theme">
      {themes.map(option => <button key={option.id} type="button" className="appearance-option energized-surface" data-energy={theme === option.id ? "selected" : "rest"} aria-pressed={theme === option.id} onClick={() => choose(option)}>
        <EnergizedSurface />
        <span className="appearance-miniature" data-theme-preview={option.id} aria-hidden="true">
          <span className="appearance-mini-dock">{Array.from({length: 7}, (_, i) => <i key={i} />)}</span><span className="appearance-mini-hex energized-surface" data-energy="selected"><EnergizedSurface shape="hexagon" /><GeometricIllustration kind="studio" /></span>
          <span className="appearance-mini-sheet energized-surface" data-energy="selected"><EnergizedSurface /></span>
        </span>
        <span className="appearance-option-name">{option.name}{theme === option.id && <Check size={18} aria-hidden="true" />}</span>
        <span className="appearance-description">{option.description}</span>
        <span className="appearance-swatches" aria-hidden="true">{option.colors.map(color => <i key={color} style={{ background: color }} />)}</span>
      </button>)}
    </div>
    <div className="cursor-setting"><div><h2 id="cursor-label">Custom cursor</h2><p id="cursor-description">Precision pointer for a mouse. Text editing, touch, reduced motion and high-contrast modes keep the native cursor.</p></div><Button size="sm" role="switch" aria-checked={cursorEnabled} aria-labelledby="cursor-label" aria-describedby="cursor-description" onClick={() => { const next = !cursorEnabled; const saved = setCursorEnabled(next); setMessage(`Custom cursor ${next ? "enabled" : "disabled"}.${saved ? " Saved on this browser." : " Applied for this visit; storage is unavailable."}`); }}>{cursorEnabled ? "On" : "Off"}</Button></div>
    <p className="appearance-note">Preferences are saved on this browser when local storage is available. Your writing stays in this tab until you refresh or start fresh.</p>
    <p className="appearance-status" role="status" aria-live="polite">{message}</p>
    <Link className="appearance-return" to="/">Return to workspace <ArrowRight size={16} aria-hidden="true" /></Link>
  </section>;
}
