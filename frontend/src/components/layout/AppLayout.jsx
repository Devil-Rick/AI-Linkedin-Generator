import { useEffect, useLayoutEffect, useRef, useState } from "react";

import { Route, Routes, useLocation } from "react-router";
import App from "../../App";
import BrandWorkspace from "../BrandWorkspace";
import Knowledge from "../Knowledge";
import QuietDock from "./QuietDock";
import Header from "./Header";
import MobileNavigation from "./MobileNavigation";
import CommandPalette from "./CommandPalette";

import PlannedPage from "./PlannedPage";
import { navigation } from "./navigation";
import Overview from "../overview/Overview";
import useStudioSession from "../../lib/useStudioSession";
import Appearance from "../settings/Appearance";
import PrecisionCursor from "./PrecisionCursor";

export default function AppLayout() {
  const session = useStudioSession();
  const [brandRevision,setBrandRevision] = useState(0);
  const { pathname } = useLocation();
  const page = navigation.find(item => item.path === pathname);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const main = useRef(null);
  const lastFocused = useRef(null);

  const previousPath = useRef(pathname);
  useEffect(() => {
    function key(event) {
      document.documentElement.dataset.inputMode = "keyboard";
      if (document.querySelector(".brief-dialog[open]")) return;
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") { event.preventDefault(); setMobileOpen(false); setSearchOpen(value => !value); }
    }
    const pointer = () => { delete document.documentElement.dataset.inputMode; };
    const desktop = matchMedia("(min-width: 1024px) and (min-height: 601px)");
    const resize = () => {
      if (desktop.matches) setMobileOpen(false);
      const active = document.activeElement === document.body ? lastFocused.current : document.activeElement;
      if ((!desktop.matches && active?.closest(".quiet-dock")) || (desktop.matches && active?.closest(".mobile-bottom"))) main.current?.focus({ preventScroll: true });
    };
    document.addEventListener("keydown", key);
    document.addEventListener("pointerdown", pointer);
    const rememberFocus = event => { lastFocused.current = event.target; };
    document.addEventListener("focusin", rememberFocus);
    desktop.addEventListener("change", resize);
    return () => { delete document.documentElement.dataset.inputMode; document.removeEventListener("keydown", key); document.removeEventListener("pointerdown", pointer); document.removeEventListener("focusin", rememberFocus); desktop.removeEventListener("change", resize); };
  }, []);
  useLayoutEffect(() => {
    document.title = `${page?.label || "Page not found"} · PostWave AI`;
    if (previousPath.current === pathname) return;
    previousPath.current = pathname;
    main.current.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }, [pathname, page]);
  return <div className="app-shell">
    <PrecisionCursor />
    <a href="#main-content" className="skip-link">Skip to content</a>
    <QuietDock />
    <div className="shell-body"><Header onSearch={() => { setMobileOpen(false); setSearchOpen(true); }} />
      <main id="main-content" ref={main} tabIndex={-1} className="shell-main">
        <div hidden={pathname !== "/studio" && pathname !== "/library"}><App session={session} brandRevision={brandRevision} /></div>
        <div hidden={pathname !== "/"}><Overview session={session} /></div>
        <BrandWorkspace active={pathname==="/brand-dna"} onSaved={()=>setBrandRevision(n=>n+1)}/>
        <Routes>
          <Route path="/knowledge" element={<Knowledge />} />
          <Route path="/settings" element={<Appearance />} />
          {["/brand-dna", "/library", "/studio", "/"].map(path => <Route key={path} path={path} element={null} />)}
          {navigation.filter(item => !["/knowledge", "/brand-dna", "/library", "/studio", "/", "/settings"].includes(item.path)).map(item => <Route key={item.path} path={item.path} element={<PlannedPage page={item} />} />)}
          <Route path="*" element={<PlannedPage />} />
        </Routes>
      </main>
    </div>
    <MobileNavigation open={mobileOpen} onOpen={() => setMobileOpen(true)} onClose={() => setMobileOpen(false)} />
    {searchOpen && <CommandPalette open onClose={() => setSearchOpen(false)} />}

  </div>;
}
