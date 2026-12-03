import { useSyncExternalStore } from "react";

export const THEME_KEY = "postwave.theme";
export const themes = [
  { id: "midnight-steel", name: "Midnight Steel", description: "Ink, graphite and ice-blue light", colors: ["#5A6882", "#3C475A", "#1D2938", "#13171F", "#0C1015", "#050304"] },
  { id: "warm-obsidian", name: "Warm Obsidian", description: "Obsidian, copper and warm-white light", colors: ["#C17D53", "#7E5138", "#503628", "#2E221C", "#1D1511", "#0D0C0C"] },
];
export const normalizeTheme = value => value === "warm-obsidian" ? value : "midnight-steel";
const snapshot = () => normalizeTheme(document.documentElement.dataset.theme);

function subscribe(callback) {
  function storage(event) {
    if (event.key !== THEME_KEY && event.key !== null) return;
    document.documentElement.dataset.theme = normalizeTheme(event.newValue);
    callback();
  }
  window.addEventListener("postwave-theme-change", callback);
  window.addEventListener("storage", storage);
  return () => {
    window.removeEventListener("postwave-theme-change", callback);
    window.removeEventListener("storage", storage);
  };
}

export function setTheme(value) {
  const theme = normalizeTheme(value);
  document.documentElement.dataset.theme = theme;
  let saved = true;
  try { localStorage.setItem(THEME_KEY, theme); } catch { saved = false; }
  window.dispatchEvent(new Event("postwave-theme-change"));
  return saved;
}

// Only consumers such as Appearance subscribe. The Studio session is independent.
export function useTheme() {
  return useSyncExternalStore(subscribe, snapshot, () => "midnight-steel");
}
