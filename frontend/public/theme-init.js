// Blocking, local bootstrap runs before React/styles to avoid a wrong-theme flash.
// Keep this allowlist/key aligned with src/lib/theme.js.
(() => {
  let theme = "midnight-steel";
  try {
    if (localStorage.getItem("postwave.theme") === "warm-obsidian") theme = "warm-obsidian";
  } catch { /* Storage restrictions must not prevent startup. */ }
  document.documentElement.dataset.theme = theme;
})();
