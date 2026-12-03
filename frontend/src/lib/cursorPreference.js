import { useSyncExternalStore } from "react";

const KEY = "postwave.custom-cursor";
let enabled = true;
try { enabled = localStorage.getItem(KEY) !== "off"; } catch { /* Visit-local default. */ }
const snapshot = () => enabled;
function subscribe(callback) {
  const storage = event => {
    if (event.key !== KEY && event.key !== null) return;
    enabled = event.newValue !== "off";
    callback();
  };
  window.addEventListener("postwave-cursor-change", callback);
  window.addEventListener("storage", storage);
  return () => {
    window.removeEventListener("postwave-cursor-change", callback);
    window.removeEventListener("storage", storage);
  };
}
export function setCursorEnabled(value) {
  enabled = Boolean(value);
  let saved = true;
  try { localStorage.setItem(KEY, enabled ? "on" : "off"); } catch { saved = false; }
  window.dispatchEvent(new Event("postwave-cursor-change"));
  return saved;
}
export const useCursorEnabled = () => useSyncExternalStore(subscribe, snapshot, () => true);
