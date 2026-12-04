import { useEffect, useRef } from "react";
import { useCursorEnabled } from "../../lib/cursorPreference";

const nativeTargets = 'input,textarea,select,option,[contenteditable="true"],[draggable="true"],:disabled,[aria-disabled="true"],[data-native-cursor],.preview-copy,.candidate-copy,.review-details,.thumbnails img';
const interactiveTargets = 'a[href],button,summary,[role="button"],[role="option"],[role="switch"]';

/** Imperative decoration only. Real controls receive every pointer event unchanged. */
export default function PrecisionCursor() {
  const enabled = useCursorEnabled();
  const preference = useRef(enabled);
  const refresh = useRef(() => {});
  useEffect(() => { preference.current = enabled; refresh.current(); }, [enabled]);
  useEffect(() => {
    const root = document.documentElement;
    const cursor = document.createElement("div");
    cursor.className = "precision-cursor";
    cursor.setAttribute("aria-hidden", "true");
    cursor.innerHTML = '<span class="precision-ring"></span><span class="precision-point"></span>';
    document.body.appendChild(cursor);
    const fine = matchMedia("(hover: hover) and (pointer: fine)");
    const reduced = matchMedia("(prefers-reduced-motion: reduce)");
    const forced = matchMedia("(forced-colors: active)");
    let point = null, pressed = false, dragging = false;
    function hide() {
      cursor.style.visibility = "hidden";
      delete root.dataset.precisionCursor;
    }
    function host() {
      const destination = [...document.querySelectorAll("dialog[open]")].at(-1) || document.body;
      if (cursor.parentElement !== destination) { hide(); destination.appendChild(cursor); }
      return destination;
    }
    function render() {
      if (!point || !preference.current || !fine.matches || reduced.matches || forced.matches || dragging || document.hidden) { hide(); return; }
      const parent = host();
      const target = document.elementFromPoint(point.x, point.y);
      if (!target || point.x >= root.clientWidth || point.y >= root.clientHeight || target.closest(nativeTargets) || !window.getSelection()?.isCollapsed || (parent !== document.body && getComputedStyle(parent).transform !== "none")) { hide(); return; }
      // No spring or interpolated position: the precision point is the actual click coordinate.
      cursor.style.transform = `translate3d(${point.x}px, ${point.y}px, 0)`;
      cursor.dataset.state = pressed ? "pressed" : target.closest(interactiveTargets) ? "interactive" : "rest";
      cursor.style.visibility = "visible";
      root.dataset.precisionCursor = "active";
    }
    function move(event) {
      if (event.pointerType !== "mouse") { point = null; hide(); return; }
      point = { x: event.clientX, y: event.clientY };
      if (event.buttons && !event.target.closest?.(interactiveTargets)) { hide(); return; }
      pressed = Boolean(event.buttons);
      render();
    }
    function down(event) {
      if (event.pointerType !== "mouse") { hide(); return; }
      point = { x: event.clientX, y: event.clientY }; pressed = true; render();
    }
    function up() { pressed = false; dragging = false; render(); }
    function leave(event) { if (!event.relatedTarget) { point = null; hide(); } }
    function suspend() { point = null; pressed = false; hide(); }
    function drag() { dragging = true; hide(); }
    const observer = new MutationObserver(render);
    observer.observe(document.body, { subtree: true, childList: true, attributes: true, attributeFilter: ["open"] });
    const listeners = [[document,"pointermove",move],[document,"pointerdown",down],[document,"pointerup",up],[document,"pointerout",leave],[document,"keydown",suspend],[document,"dragstart",drag],[document,"dragend",up],[document,"visibilitychange",suspend],[window,"blur",suspend],[window,"resize",suspend],[window,"scroll",render]];
    listeners.forEach(([target,event,handler]) => target.addEventListener(event, handler, {capture:true,passive:true}));
    [fine,reduced,forced].forEach(media => media.addEventListener("change", suspend));
    refresh.current = render;
    hide();
    return () => {
      refresh.current = () => {};
      observer.disconnect();
      listeners.forEach(([target,event,handler]) => target.removeEventListener(event, handler, true));
      [fine,reduced,forced].forEach(media => media.removeEventListener("change", suspend));
      hide(); cursor.remove();
    };
  }, []);
  return null;
}
