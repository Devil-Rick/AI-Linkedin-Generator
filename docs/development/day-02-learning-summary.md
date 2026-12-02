# Day 2 learning summary

This is the application-learning source for the existing learning webpage. Verification
results and testing theory are deliberately excluded; evidence lives in day-02.md.

## From Windows source to a running application

An image is a packaged filesystem and startup recipe. A container is a running
instance with its own process/network environment. backend/Dockerfile starts with
`FROM python:3.13-slim-bookworm`; frontend/Dockerfile uses Node 24. `WORKDIR` sets
where subsequent commands run. `COPY` puts selected build-context files into an
image. Dependency manifests are copied before source so unchanged dependency layers
can be reused. `RUN` executes while building. `USER` selects a non-root runtime user.
`HEALTHCHECK` periodically probes the service. `CMD` supplies its startup command.
`EXPOSE` describes a port; it does not publish that port on Windows.

compose.yaml describes backend and frontend together. `build.context` defines which
files Docker may copy. Backend uses the repository root; frontend uses ./frontend.
Ignore files prevent secrets/dependencies/artifacts entering build contexts.
`./backend:/app/backend:ro` is a read-only bind mount: Windows edits appear in the
container. `frontend_node_modules:/workspace/frontend/node_modules` is a named volume:
Linux npm dependencies live separately from the Windows source mount. A volume
survives ordinary container replacement. Startup npm ci synchronizes it with the
lockfile, at the cost of startup time and possible registry access.

`127.0.0.1:5173:5173` publishes only the local frontend. Inside Docker, Vite reaches
`http://backend:8000` using the Compose service name. In vite.config.js,
`target: process.env.BACKEND_PROXY_TARGET || "http://localhost:8000"` selects Docker
or native fallback. `rewrite: path => path.replace(/^\/api/, "")` removes the browser
prefix before forwarding. Backend credentials enter only its environment. Polling
and Uvicorn reload keep Windows-hosted edits visible. npm/npx execute through Docker,
for example `docker compose exec frontend npm run build`.

## Design values and composition

In tokens.css, `--color-surface: 31 31 31` declares a CSS custom property. Styles use
`rgb(var(--color-surface))`, so one source controls the surface. Tailwind configuration
maps those values to reusable utilities. Named typography such as body-3 maps to
Tailwind text-base/font-normal. Geist is served locally with its font license.

`<Button variant="primary" size="sm">Continue</Button>` passes configuration through
props and visible content through children. Button selects known class names; it
does not build unsupported dynamic Tailwind fragments. Field groups label, control
and error. Textarea/Input/Select wrap native controls, retaining keyboard semantics.
Card, EmptyState and Skeleton share actual repeated composition rather than creating
new components for every decorative wrapper.

## Routes, shared layout and state

main.jsx mounts BrowserRouter around AppLayout. The URL identifies the view. Header,
Sidebar and main live outside the Routes switch and remain shared. The current
implementation uses a shared parent component with flat route declarations, not
nested Route/Outlet syntax. Nested routes would express parent/child URL layouts;
there was no reason to introduce that abstraction for the eight current pages.

AppLayout calls `useStudioSession()` once. `session={session}` gives Overview and
Studio the same values/setters. The wrapper `hidden={pathname !== "/studio"}` keeps
Studio mounted, preserving request refs, image URLs and drafts when navigating.
Overview's own proposed brief remains separate until accepted. Only sidebar collapse
is persisted: a lazy useState initializer reads localStorage once, and an effect
writes the boolean. try/catch allows navigation even if browser storage is blocked.
Drafts remain memory-only.

The Overview grid uses unequal columns and a larger Studio span. Media queries
switch to two columns and then one; `min-width:0` and wrapping prevent long content
forcing overflow. Layout changes happen directly rather than animating widths.

## Controlled inputs and safe transfer

`value={brief}` displays React's current value. `onChange={event =>
setBrief(event.target.value)}` updates it after typing. `maxLength={5000}` caps entry;
trimmed length must be 10..5000. Blur marks the field touched so validation is useful
without immediately scolding an empty form. Label and description ids connect text
to the native input.

`transfer()` first returns if busy or invalid, then calls session.setIdea(brief.trim()),
closes confirmation and navigates to /studio. No API request occurs. If different
existing work is present, a dialog asks first. Replacement changes only the brief;
draft/images/tone/audience remain and old source-dependent feedback becomes stale.
Starting-point buttons select guidance only, never unsupported provider styles.

## Motion, cursor events and focus

CSS transitions interpolate between existing states; keyframes describe an entrance.
The uploaded easing cubic-bezier(0.22,1,0.36,1) decelerates motion. Transform and
opacity avoid changing document layout each frame. Hover is gated by fine-pointer
capability. Reduced-motion removes movement and pointer decoration. Keyboard actions
now skip sidebar/selection/drawer/tooltip motion as well as route animation.

Batch 4 AppLayout additions, line by line:
- Keydown sets `keyboard.current = true`: route code knows the input source without
  rerendering on every event.
- `document.documentElement.dataset.inputMode = "keyboard"` exposes that source to CSS.
- Pointerdown resets the ref and deletes the attribute, restoring pointer transitions.
- Effect cleanup removes listeners and the attribute; no duplicate subscription remains.
- `:root[data-input-mode=keyboard] ... { transition:none }` gives immediate keyboard feedback.

CursorAccent stores the dot element in a ref. Pointermove schedules one rAF and writes
its transform directly, without React state. `event.buttons` suppresses decoration
while dragging. Added keydown/pointerdown listeners call hide, which cancels a pending
frame and sets opacity to zero. Matching removeEventListener calls run on cleanup.
Existing leave/blur/resize/scroll/preference cleanup remains. The native cursor stays
visible, text stays selectable, and pointer-events:none prevents click interception.

Batch 4 CommandPalette additions, line by line:
- `useRef(null)` holds the result list element; `ref={list}` connects the actual ul.
- An effect depends on index/query, so it runs when active selection changes.
- querySelector finds aria-selected=true within this list only.
- Optional chaining handles an empty result set safely.
- scrollIntoView with block:nearest moves the smallest necessary distance.
- behavior:instant avoids slowing repeated arrow keys.
- body-3 on search uses the established 16px style, avoiding small-input zoom triggers.

Modal remembers the previously focused element, opens a native dialog and locks body
scroll. Cleanup closes it and restores prior overflow. The new destination expression
requires the prior element to remain connected and visible; otherwise main-content
receives focus. This matters when resizing hides the mobile trigger. Native dialog,
Tab wrapping, Escape handling, visible focus and accessible names work together;
ARIA alone does not create keyboard behavior.

## Questions

1. Why are dependencies in a named volume? Linux dependencies stay separate from the
   Windows bind mount and survive container replacement.
2. Does EXPOSE publish the backend? No; only Compose ports publishes a host binding.
3. Why keep Studio mounted? Its in-memory state and request lifecycle must survive routes.
4. Why does Overview not update Studio on every keystroke? Users must choose and,
   when necessary, confirm replacement of existing work.
5. Why use a ref for cursor position? Drawing the dot needs no React rerender.
