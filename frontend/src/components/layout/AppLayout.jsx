import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { Route, Routes, useLocation } from "react-router";
import App from "../../App";
import Sidebar from "./Sidebar";
import Header from "./Header";
import MobileNavigation from "./MobileNavigation";
import CommandPalette from "./CommandPalette";
import CursorAccent from "./CursorAccent";
import PlannedPage from "./PlannedPage";
import { navigation } from "./navigation";
import Overview from "../overview/Overview";
import useStudioSession from "../../lib/useStudioSession";

export default function AppLayout() {
  const session = useStudioSession();
  const { pathname } = useLocation();
  const page = navigation.find(item => item.path === pathname);
  const [collapsed, setCollapsed] = useState(() => { try { return localStorage.getItem("postwave.sidebar.collapsed") === "true"; } catch { return false; } });
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const main = useRef(null);
  const collapseTransition = useRef(null);
  const previousPath = useRef(pathname);
  const keyboard = useRef(false);
  function toggleSidebar() {
    collapseTransition.current?.skipTransition();
    const update = () => flushSync(() => setCollapsed(value => !value));
    if (!document.startViewTransition || keyboard.current || matchMedia("(prefers-reduced-motion: reduce)").matches) { update(); return; }
    collapseTransition.current = document.startViewTransition(update);
    collapseTransition.current.ready.catch(() => {}); // Rapid reversals can skip a snapshot.
  }
  useEffect(() => () => collapseTransition.current?.skipTransition(), []);
  useEffect(() => { try { localStorage.setItem("postwave.sidebar.collapsed", String(collapsed)); } catch { /* Storage can be disabled; navigation still works. */ } }, [collapsed]);
  useEffect(() => {
    function key(event) {
      keyboard.current = true;
      document.documentElement.dataset.inputMode = "keyboard";
      if (document.querySelector(".brief-dialog[open]")) return;
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") { event.preventDefault(); setMobileOpen(false); setSearchOpen(value => !value); }
    }
    const pointer = () => { keyboard.current = false; delete document.documentElement.dataset.inputMode; };
    const desktop = matchMedia("(min-width: 1024px)");
    const resize = () => { if (desktop.matches) setMobileOpen(false); };
    document.addEventListener("keydown", key);
    document.addEventListener("pointerdown", pointer);
    desktop.addEventListener("change", resize);
    return () => { delete document.documentElement.dataset.inputMode; document.removeEventListener("keydown", key); document.removeEventListener("pointerdown", pointer); desktop.removeEventListener("change", resize); };
  }, []);
  useLayoutEffect(() => {
    document.title = `${page?.label || "Page not found"} · PostWave AI`;
    if (previousPath.current === pathname) return;
    previousPath.current = pathname;
    main.current.focus({ preventScroll: true });
    window.scrollTo(0, 0);
    if (keyboard.current || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const animation = main.current.animate([{ opacity: .6, transform: "translateY(8px)" }, { opacity: 1, transform: "translateY(0)" }], { duration: 500, easing: "cubic-bezier(0.22,1,0.36,1)" });
    return () => animation.cancel();
  }, [pathname, page]);
  return <div className={`app-shell ${collapsed ? "sidebar-collapsed" : ""}`}>
    <a href="#main-content" className="skip-link">Skip to content</a>
    <Sidebar collapsed={collapsed} onToggle={toggleSidebar} />
    <div className="shell-body"><Header page={page} onMenu={() => setMobileOpen(true)} menuOpen={mobileOpen} onSearch={() => setSearchOpen(true)} />
      <main id="main-content" ref={main} tabIndex={-1} className="shell-main">
        <div hidden={pathname !== "/studio"}><App session={session} /></div>
        <div hidden={pathname !== "/"}><Overview session={session} /></div>
        <Routes><Route path="/studio" element={null} /><Route path="/" element={null} />{navigation.filter(item => item.path !== "/studio" && item.path !== "/").map(item => <Route key={item.path} path={item.path} element={<PlannedPage page={item} />} />)}<Route path="*" element={<PlannedPage />} /></Routes>
      </main>
    </div>
    <MobileNavigation open={mobileOpen} onClose={() => setMobileOpen(false)} />
    {searchOpen && <CommandPalette open onClose={() => setSearchOpen(false)} />}
    <CursorAccent />
  </div>;
}
