# Day 2 — Docker and interactive UI foundation

This consolidated curriculum describes the final implementation, including the
signature redesign and Phase D corrections. Verification is kept in day-02.md.
Read in order: container environment, React structure, then the detailed theme,
geometry, navigation and overlay chapters below. Earlier sidebar/cursor experiments
were removed; they are not instructions for reproducing the current application.

## 1. Docker: run the same environment from Windows source

An **image** packages a filesystem and process recipe. A **container** is a running
instance of it. PostWave uses Python 3.13 and Node 24 images, so Windows needs Docker
Desktop rather than its own Node installation. A Dockerfile builds one image;
Compose describes how the two running services connect.

The frontend Dockerfile is:

```dockerfile
FROM node:24-bookworm-slim
WORKDIR /workspace/frontend
RUN chown node:node /workspace/frontend
USER node
COPY --chown=node:node package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY --chown=node:node . .
EXPOSE 5173
HEALTHCHECK --interval=10s --timeout=3s --start-period=60s --retries=5 \
    CMD node -e "fetch('http://127.0.0.1:5173/').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"
CMD ["sh", "-c", "npm ci --no-audit --no-fund && exec npm run dev -- --host 0.0.0.0 --port 5173 --strictPort"]
```

Read it line by line:

1. `FROM` selects the Linux Node runtime.
2. `WORKDIR` establishes the working directory for later instructions and startup.
3. `RUN chown` gives the bundled non-root node user ownership of that directory.
4. `USER node` switches subsequent commands and runtime away from root.
5. The first `COPY` transfers manifests and assigns ownership.
6. `RUN npm ci` installs the exact lockfile dependency tree at image build time.
7. The second `COPY` transfers source. Copying manifests first permits dependency
   layer reuse when only source changes; this is layer caching.
8. `EXPOSE` documents the listening port; it does not open a Windows port.
9. `HEALTHCHECK` describes a periodic local HTTP probe and its timing. Its command
   exits zero for an OK response and nonzero on failure.
10. `CMD` synchronizes installed packages at container startup, then `exec` replaces
    the shell with Vite. The shell's `&&` runs Vite only if synchronization succeeds.
    Binding 0.0.0.0 is inside the container; Compose restricts the host publication.

The backend Dockerfile follows the same sequence. It starts from
`python:3.13-slim-bookworm`; its ENV flags disable bytecode files, buffer delays and
pip version checks. `WORKDIR /app` establishes imports. It copies canonical
requirements and `constraints-docker.txt`, then installs them using `pip -r ... -c ...`.
Requirements name needed packages; constraints preserve compatible existing versions.
Windows-only dependencies are absent from Linux constraints. `useradd --uid 10001`
creates the app user, `COPY --chown` supplies owned source, and `USER appuser` selects
that non-root identity. Its health command opens the local process endpoint. Its CMD
runs `uvicorn backend.main:app` on container port 8000 with reload scoped to
`/app/backend`. Full literal Dockerfiles and instruction explanations are also in
[the Docker chapter](day-02-docker.md); source remains authoritative.

### Compose, mounts, networking and environment

Actual frontend configuration excerpts from `compose.yaml`:

```yaml
build:
  context: ./frontend
  dockerfile: Dockerfile
environment:
  BACKEND_PROXY_TARGET: http://backend:8000
  DEV_POLLING: "true"
ports:
  - "127.0.0.1:5173:5173"
volumes:
  - ./frontend:/workspace/frontend
  - frontend_node_modules:/workspace/frontend/node_modules
  - ./tests:/workspace/tests:ro
depends_on:
  backend:
    condition: service_healthy
```

- `context` limits the files available to COPY; the frontend's context is its own
  directory, while backend uses the repository root. Docker ignore files exclude
  secrets and host artifacts before the context reaches the builder.
- The two environment values configure Vite. `backend` resolves through Compose
  service-name DNS, not a Windows hostname. The backend has no published host port.
- The port string means Windows loopback address, host port, container port. Other
  machines cannot connect through this binding.
- `./frontend:...` is a **bind mount**: Windows edits appear at that container path.
- `frontend_node_modules:...` overlays a **named volume** for Linux dependencies.
  It survives container replacement; host node_modules are not used.
- `:ro` makes the mounted path read-only inside the container.
- `depends_on` waits for backend process health before starting frontend. Health
  does not promise working provider credentials.

Backend environment injection uses `${GEMINI_API_KEY-}` and corresponding model/key
variables. Compose substitutes the local value or an empty default. These variables
are injected only into backend, never copied into an image or browser configuration.
Both services use `init: true` for process reaping and `no-new-privileges:true`.

Actual Vite proxy and reload rules:

```js
watch: { usePolling: process.env.DEV_POLLING === "true" },
proxy: {
  "/api": {
    target: process.env.BACKEND_PROXY_TARGET || "http://localhost:8000",
    changeOrigin: true,
    rewrite: (path) => path.replace(/^\/api/, "")
  }
}
```

Polling notices Windows bind-mounted edits. `/api` selects browser requests to proxy.
`target` chooses Compose DNS or the existing native-development fallback.
`changeOrigin` adjusts the forwarded host header. `rewrite` removes only the leading
`/api` prefix so `/api/generate-post` reaches backend `/generate-post`. Vite updates
frontend modules; Uvicorn reloads changed backend code.

```mermaid
flowchart LR
  W[Windows source] -->|bind mounts| F[Vite container]
  W -->|read-only bind mount| B[FastAPI container]
  N[Named node_modules volume] --> F
  Browser -->|127.0.0.1:5173| F
  F -->|service DNS backend:8000; strip /api| B
```

Useful actual commands:

```powershell
docker compose up --build -d
docker compose ps
docker compose exec frontend npm run build
docker compose exec frontend npx vite --version
docker compose down
```

`exec` runs in an existing container. npm runs package scripts; npx runs a package
executable inside that environment. Startup `npm ci` is intentionally simple but adds
time and can require registry access. Ordinary `down` retains named volumes; do not
add `-v` unless intentionally discarding them. Takeaway: source lives on Windows;
runtimes and application dependencies live in Docker.

## 2. React composition, routes and shared work

`main.jsx` wraps AppLayout in BrowserRouter. Client-side links change the URL without
reloading the whole document. AppLayout renders shared Header, QuietDock and mobile
navigation around the main views. The app uses flat Route declarations, not nested
Route/Outlet or React Context; neither abstraction was needed for these eight routes.

Actual state-preserving structure:

```jsx
const session = useStudioSession();
const { pathname } = useLocation();
<div hidden={pathname !== "/studio"}><App session={session} /></div>
<div hidden={pathname !== "/"}><Overview session={session} /></div>
```

The hook owns one set of idea/style/audience/draft/images/busy values and setters.
`useLocation` supplies the current URL. The two wrappers hide inactive views without
changing component identity: refs, selected candidate, image URLs and active requests
survive navigation. The `session` prop gives both views access to the same state;
there is no duplicated generator store. Hidden contents are absent from keyboard
interaction and the accessibility tree. Route elements provide Appearance, the five
planned feature pages and a `*` recovery page. Native NavLink supplies
`aria-current="page"` for active navigation. `useNavigate()` handles accepted composer
transfer. Browser back/forward restores the URL; the shared session remains mounted.

Props configure a component; children supply nested content. Actual reusable usage:

```jsx
<Button variant="primary" size="sm" type="submit" disabled={!valid || session.busy}>
  Continue in Studio<ArrowRight size={16} aria-hidden="true" />
</Button>
```

`variant` selects a known style class, `size` selects typography/padding, `type` keeps
native form behavior and `disabled` follows real validity/request state. Text and icon
are children. Field connects labels and errors to native Input/Textarea/Select controls.
Card groups content only where useful; EmptyState explains absent content and Skeleton
communicates waiting. CSS variants share hover, focus, pressed, disabled and error rules.

## 3. Controlled input and safe transfer

Overview uses `value={brief}` and `onChange={event => setBrief(event.target.value)}`.
React's brief is the displayed value; the event updates it after typing. maxLength
caps text and trimmed length determines whether Continue is usable. Blur marks the
field touched, avoiding immediate errors on an untouched empty input.

`transfer()` checks busy/valid, calls `session.setIdea(brief.trim())`, closes confirmation
and navigates to `/studio`. It does not call a provider. When different existing work
is present, Modal asks first. Only the source idea changes; draft, images, style and
audience stay intact. Existing source-key comparisons make outdated feedback stale.
Five starting points select writing guidance without inventing provider styles.
The central writing link reflects whether shared work exists.

Takeaway: navigation and appearance read existing work; only explicit writing actions
change it. Drafts are memory-only and do not survive refresh. The theme and cursor preferences
use localStorage. The following chapters explain its final implementation.
## Phase C2.1 — how the two themes and materials work

This section supersedes the earlier violet token values. Navigation and Studio layout
changes are later batches; the current lesson covers only the integrated foundation.

### 1. Semantic custom properties and Tailwind

Previously `--color-accent: 139 92 246` meant every accent was violet. The new default
is `--color-accent: 184 214 248`. The warm root selector overrides that with
`230 176 140`. RGB channels stay separate because Tailwind uses:

```js
[name, `rgb(var(--color-${name}) / <alpha-value>)`]
```

`name` is a role such as surface, accent or muted. The template reads that role's CSS
variable; `<alpha-value>` lets Tailwind opacity utilities work. A component still
uses the same `bg-surface` class after switching themes. It does not need a second
JSX implementation. The root selects the palette; every descendant inherits it.
Preview thumbnails override their own variables, so both palettes can be shown at once.

### 2. Apply the preference before rendering

`index.html` loads `/theme-init.js` in the head. The actual bootstrap begins with
`let theme = "midnight-steel"`. It reads `localStorage.getItem("postwave.theme")` inside
`try`; only the exact string `warm-obsidian` changes the default. `catch` keeps startup
working when browser storage is blocked. Finally:

```js
document.documentElement.dataset.theme = theme;
```

`documentElement` is `<html>`. `dataset.theme` writes `data-theme`. CSS can therefore
choose the saved palette before React starts, avoiding a flash of the wrong theme.
The value is allowlisted; arbitrary stored strings cannot become theme names.

### 3. Change appearance without replacing work

In `theme.js`, `setTheme(value)` executes in this order:

1. `normalizeTheme(value)` reduces the input to one of the two supported names.
2. It assigns the root `dataset.theme`, changing the visible CSS immediately.
3. It attempts to save the preference. Failure changes the returned `saved` flag,
   not the selected theme.
4. It dispatches `postwave-theme-change` so mounted Appearance can update its selection.
5. It returns whether storage succeeded so the page can announce an accurate message.

`useTheme()` calls `useSyncExternalStore(subscribe, snapshot, ...)`. `snapshot` reads
the root theme. `subscribe` installs notification listeners and returns a cleanup
function that removes them. React calls cleanup when the consumer unmounts. This
keeps the document preference separate from `useStudioSession` and avoids accumulating
listeners as the user navigates. No API function is called by any of these steps.

`AppLayout` adds `<Route path="/settings" element={<Appearance />} />`. The existing
mounted Studio and Overview wrappers are unchanged. Their idea, draft, images,
comparison and in-flight requests retain their existing owners. A theme is a visual
preference, not a reason to rebuild the generator.

### 4. Native selection and component composition

Appearance maps `themes` into native `<button type="button">` elements. `key={option.id}`
gives each option stable identity. `aria-pressed={theme === option.id}` exposes the
current choice. `onClick={() => choose(option)}` passes the selected option to the
handler. The visible check mark supplies an additional cue beyond color. A `role="status"`
paragraph announces whether the preference was saved or only applied for the visit.

Each preview includes `<EnergizedSurface />` inside a semantic host. The parent owns
layout, selection and content; the child owns only the decorative SVG. The same child
can therefore be used later inside a card, link or writing surface without inventing
interaction behavior for that host.

### 5. Build light from geometry, not a generic border

`EnergizedSurface.jsx` has two exact approved paths, HEX and RECT. `shape="hexagon"`
chooses the 240x276 viewBox; the default rectangle uses 600x330. `preserveAspectRatio="none"`
retains the C1 resizing behavior; hexagonal hosts must use the matching aspect ratio.

`useId()` supplies a unique identity per mounted instance. The sanitized ID prefixes
all gradients, filters and clip paths. `url("soft")`, for example, returns the local
`url(#...-soft)` reference. Multiple rendered surfaces therefore do not accidentally
borrow another instance's filter.

Read the returned SVG from top to bottom:

- `defs` declares the tonal base and edge gradients, two static blur filters and a clip.
- The first `path` fills the dark surface and its fine structural boundary.
- The outer 5-unit dashed stroke is blurred at opacity .42 for restrained bloom.
- The 14-unit dashed stroke is clipped inside the exact path, producing inward light.
- The .8-unit stroke gives the complete perimeter continuity.
- `FILAMENTS[...]` adds sub-pixel irregularity instead of a perfect uniform outline.
- The fine blurred fragments and sparse specular dashes add brighter edge detail.

`filament()` walks each edge in 18 steps. It interpolates between endpoints, then
adds a deterministic sine-based offset smaller than one SVG unit perpendicular to the
edge. The same shape always produces the same filament. These paths are calculated
once at module load, not randomized on every render.

### 6. Interaction states and accessible motion

In materials.css, `.energized-surface` establishes a positioned, isolated stack.
The SVG sits behind content and ignores pointer events. `data-energy="selected"`
sets light opacity to .9; rest is .12, hover .65 and focus 1. A real pointer hover on
an interactive host may also raise it to 1. The host still needs native link/button
semantics and a visible focus treatment; decorative SVG is `aria-hidden`.

Only opacity transitions, using 180ms and the existing ease-out curve. An interrupted
hover moves from its current value toward the new target. The blur itself never
animates. Reduced-motion and keyboard modes remove the transition while retaining
the same attractive static material. This separates appearance from movement.

### Remember

A palette changes roles, not component structure. Storage can fail without making
selection fail. Shared work belongs to the session, not to theme state. A decorative
surface must not take ownership of actions, keyboard focus or API calls.

Questions:
1. Why apply data-theme in the head? So the saved palette is active before the app paints.
2. Why use unique SVG IDs? To keep each surface's gradients, filters and clip paths independent.
3. Why does changing theme preserve a pending generation? It changes CSS and preference
   subscribers; it neither unmounts Studio nor changes the request controller.

## C2.2 — reproduce the Honeycomb and floating navigation

### Component structure and state ownership

AppLayout still calls useStudioSession once and renders App and Overview at stable
positions. A hidden wrapper changes visibility when the route changes; it does not
remove either component. App therefore retains its request controller, comparison,
manual draft and image object URLs. Overview retains its unfinished brief. The shell
adds QuietDock, Header and MobileNavigation around these existing children.

Previously Overview rendered rectangular feature links and a decorative voice graph.
It now composes Honeycomb, the real composer and five suggestions.
The old transfer function remains: reject busy/invalid input; set only session.idea;
close confirmation; navigate to /studio. The hasWork guard still considers drafts,
images, comparisons, reviews, style and audience before requesting replacement approval.
There is no duplicate generator state and navigation never starts generation.

### Position the dock without moving the page

Actual shell.css rules:
```css
.quiet-dock {
  position: fixed;
  left: 20px;
  top: 50%;
  transform: translateY(-50%);
  width: 60px;
}
```
`fixed` anchors the dock to the viewport. `left` detaches it from the edge. `top` places
its top at the viewport midpoint; translating by half its own height centers the whole
dock. Its width never changes on hover. The shell has 120px left padding at the main
desktop size, leaving room for the dock without a full-height sidebar container.
Each link has a 44px target and 20px monochrome icon. NavLink supplies aria-current
for the actual route; New post is a regular Link so it does not duplicate that indicator.

### One engaged item, one visible label

QuietDock uses `const [engaged, setEngaged] = useState(null)`. Null means no temporary
emphasis; otherwise the value is one item's index. `reveal(index)` remembers whether
another item was active, then changes that index. The data-engaged attribute is placed
only on that link. CSS reveals its label and dims every other link to .6. The links
remain clickable; opacity is not disabled state.

The label is absolutely positioned at `left: calc(100% + 12px)` and vertically centered
beside its link. It cannot alter layout. Inactive labels use visibility:hidden as well
as opacity:0, preventing overlapping text during a handoff. data-handoff removes the
label transition between icons; surrounding opacity still changes smoothly. Escape,
leaving, route navigation, resize, window blur and dragging clear temporary emphasis.
Focus-visible invokes the same reveal behavior. Arrow keys find the current link and
focus the next index modulo the number of links; Home and End select the endpoints.
Listeners installed in an effect are removed by its cleanup function.

### Reproduce the exact geometric arrangement

Honeycomb maps the seven non-Overview routes into native Links. Each link contains:
```jsx
<HexMaterial shape="hexagon" />
<span className="hex-hit" aria-hidden="true" />
<span className="hex-content">
  <GeometricIllustration kind={kind} />
  <strong>{title}</strong>
  <small>{/* Available action or Planned */}</small>
</span>
```
HexMaterial is the memoized existing EnergizedSurface, not another material system.
The transparent hex-hit polygon accepts pointer input. All decorative layers ignore
pointer events. The Link still supplies keyboard and routing semantics. Content stays
centered over the material and cannot intercept a click. Surrounding planned nodes
still navigate to their real explanatory pages; Settings goes to working Appearance.

The field has aspect-ratio 720/700. Nodes have width 31.2% and aspect-ratio 240/276.
For the central node, `left:34.4%; top:30.7%` places it inside that field. Brand/Knowledge
use top:2%; Library/Analytics use top:59.4%. Offset left positions produce the interlock.
`.honeycomb .hex-node` must have greater specificity than the generic material host's
relative positioning. Otherwise the material host overrides absolute placement.

### Theme-aware original SVG construction

GeometricIllustration uses `kind` to choose the original construction: layered writing
plates/caret, identity planes, connected documents, calendar, archival stack, signal
instrument or sliders. Each uses the same 180x116 viewBox. A local `useId()` creates a
unique gradient reference. `ink(name)` returns `rgb(var(--color-${name}))`, so inherited
semantic tokens recolor every plane and line without reconstructing a second theme.
`plate(x,y,width,height)` composes a reusable rectangle with a 5-unit corner radius.
Paths and repeated calendar cells retain their approved coordinates. The SVG is
aria-hidden because the link's text already names the action. Analytics artwork is
an abstract navigation illustration, not invented performance data.

### Hover, focus and interruptible feedback

Honeycomb keeps hovered and focused node names locally. `engaged = hovered || focused`
prioritizes the current pointer target while retaining a keyboard fallback. Pointer
entry is limited to a mouse on a fine-hover device. Focus-visible sets focused; blur
clears it. Leaving, keyboard input, resize, drag and window blur clear stale pointer
state. data-engaged drives the same CSS in every browser, including SVG layers.

Resting light opacity is .08; the writing node is .72; engagement raises it to 1.
Other nodes fade to .85 and the central node stays stronger at .9. Illustrations stay stationary. Lighting enters over 220 ms and exits over 300 ms. Neighbor dimming takes 250 ms and illustration opacity takes 200 ms. Memoized Honeycomb, illustration and material children avoid rebuilding SVG
geometry when unrelated generator values or hover state change.

### Responsive composition and focus

At <=1023px the dock is replaced with Overview, Studio and More at the bottom. The
bottom offset uses max(20px, env(safe-area-inset-bottom)) to respect device insets.
The same switch applies to windows <=600px high, preventing clipped desktop links.
More opens the existing native Modal, which locks background scrolling, contains Tab,
closes on Escape and restores focus. AppLayout remembers the last focused element:
if responsive CSS hides that navigation control, focus moves to main-content instead.

Tablet geometry remains readable above the composer/suggestions. On phones the
composer comes first; the writing hexagon spans two columns, with the other tools in
a two-column grid. Absolute offsets are removed rather than shrinking desktop text.
Mobile suggestion buttons have 44px targets. Adequate bottom padding allows content
to scroll clear of the fixed navigation.

### Remember

Geometry belongs to the layout, light to EnergizedSurface, illustrations to their SVG
component, and work to the existing session. Hover state should never own a draft.
A fixed dock should not change document width. Hidden mounted components preserve
React state; changing component type, key or tree position can reset it.

Questions and answers:
1. Why subtract half the dock height? top:50% centers its top; translateY(-50%) centers the entire dock.
2. Why a separate hit polygon? The six-sided target avoids intercepting clicks in transparent corners while keeping all glow visible.
3. Why keep Studio mounted? Its existing state, image URLs and request controller survive route changes without rebuilding the workflow.

## Batch C2.3 — one material language across the application

### Quiet structure and component composition

Previously, `App.jsx` wrapped the whole brief in `Card`. It now uses `<section className="panel studio-brief" aria-labelledby="idea-title">`. `section` groups the form semantically; the class chooses its spacing; `aria-labelledby` connects it to “The brief”. Removing the Card component removes its automatic surface/border without changing the form, submit handler, controlled values or shared session. The new `studio-heading` groups the page title and existing reset button. The source form, draft preview/editor and JudgePanel still execute in the same order and keep their state.

### Reusable material and conditional styling

Actual candidate composition in `JudgePanel.jsx`:

```jsx
<Card className="candidate-card energized-surface"
  data-energy={item.id === selectedId ? "selected" : "rest"} key={item.id}>
  <EnergizedSurface />
  {/* existing provider, score, original draft and selection button */}
</Card>
```

`Card` forwards the class and data attribute to its element. `energized-surface` establishes an isolated stacking context. The ternary compares the candidate ID with the existing selection and chooses one of two CSS states. `key` retains the candidate's identity. `EnergizedSurface` supplies the same original paths, depth fill, irregular filament, clipped inner diffusion, bloom and specular strokes used by Overview. Content remains ordinary children above it. The decorative SVG has `pointer-events: none`, so it cannot block selection. A candidate click still runs the original handler; React updates the selected ID and CSS changes only illumination opacity. It does not recalculate the judge score.

### Theme-aware illustration reuse

`PlannedPage.jsx` renders `<GeometricIllustration kind={page?.path.slice(1) || "studio"} />`. `page?.` safely handles a missing route. `slice(1)` turns `/knowledge` into the existing `knowledge` illustration identifier. The fallback supplies a small writing illustration for recovery. The same SVG reads semantic variables such as `--color-metal` and `--color-engraving`; changing the root theme changes its colors without replacing the component. Appearance uses `<EnergizedSurface shape="hexagon" />` in its miniature, preserving the real rounded geometry rather than a CSS polygon approximation.

### Overlay composition and focus

`Modal.jsx` retains its native `dialog`, `showModal()` effect and cleanup. Its new `editorial-dialog energized-surface` classes apply the shared material, and `<EnergizedSurface />` is a decorative sibling before the actual content. Native modal placement keeps overlays above the dock and prevents interacting with background controls. On close, the existing cleanup restores body scrolling and focuses the original visible trigger, or main content when the trigger is gone.

The new outside-click guard reads:

```jsx
if (event.target !== event.currentTarget) return;
const bounds = event.currentTarget.getBoundingClientRect();
if (event.clientX < bounds.left || event.clientX > bounds.right ||
    event.clientY < bounds.top || event.clientY > bounds.bottom) onClose();
```

The first line ignores clicks on descendants such as buttons. The next line measures the actual dialog. The four comparisons identify a point outside any edge. Only that point calls `onClose`; blank padding inside the dialog no longer discards the interaction. Escape and Tab handling remain independent.

### Responsive layout and motion

`editorial.css` gives the workspace `grid-template-columns: minmax(0, .95fr) minmax(0, 1.05fr)`. The minimum zero lets long content wrap rather than widen the viewport; the draft receives slightly more width. Below 760px the columns become one, preserving source-before-draft reading order. Candidate panels also stack, while five scores become two columns. Planned pages move their illustration below the functional text.

| Before | After | Why |
|---|---|---|
| Generic cards across the brief and comparison | Quiet brief plus illuminated selected candidate | Material communicates selection rather than enclosing every section |
| Plain shared overlay surface | Reused SVG at reduced .32 light opacity | Same material identity without overpowering writing |
| Dialog padding click dismissed the overlay | Coordinate guard dismisses only outside bounds | Blank interior space remains safe to click |
| Theme miniature used flat polygon | Actual rounded SVG hexagon and original illustration | Preview shows the material used by the workspace |

Command selection and dismissal are immediate. Occasional mobile dialog entry animates only opacity and a 4px translation for 180ms using the existing ease-out curve. The media query enables this only when reduced motion is not requested, and the root keyboard mode disables it. Static light remains visible in reduced motion. No route animation or continuous flashing was added.

Remember: presentation should read existing state, not own a second copy of it. A shared material component supplies geometry; CSS controls emphasis; semantic variables supply the theme.

1. Does changing `data-energy` change the generated post? No; it changes a visual CSS state only.
2. Why does SVG decoration ignore pointer events? Controls underneath must receive clicks normally.
3. Why keep the dialog's original effect? It owns native modal behavior, scroll restoration and return focus independently of decoration.
## Phase D — final practical corrections

Reduced motion must remove displacement, not just transition duration. The original
rule stopped interpolation but still moved the illustration by 2px. The final rule
also sets the engaged illustration's transform to none inside the reduced-motion
media query. The keyboard root selector applies the same rule. Light remains static
and visible, and the text underline remains a focus cue.

Inactive Honeycomb nodes now use opacity .85, with the central node at .9. Opacity
composites the entire node, including captions, over the canvas. Lowering it too far
reduces readable text contrast as well as decoration. The stronger values keep the
selection hierarchy without making other page names difficult to read.

Short mobile menus use this actual rule:

```css
.editorial-dialog .mobile-panel {
  max-height: calc(100dvh - 48px);
  overflow-y: auto;
  overscroll-behavior: contain;
}
```

`100dvh` follows the dynamic viewport height. Subtracting 48px leaves room around the
panel and dialog padding. `overflow-y:auto` enables internal scrolling only when
needed. `overscroll-behavior:contain` prevents that scrolling from chaining to the
page behind it. The outer dialog keeps its decorative perimeter. For short desktop
heights, `.editorial-dialog.energized-surface` also enables scrolling with sufficient
selector specificity to override the ordinary visible-overflow material host.

Unused topbar/workflow/sidebar-era presentation and suggestion icon metadata were
removed only after confirming no rendered component used them. Existing useful
primitives remain. A legacy token name such as color-sidebar is still consumed by
form surfaces; deleting it simply because the sidebar is gone would break styling.

### Geometry and CSS concepts to distinguish

The material's SVG `M` moves to a point, `L` draws a straight segment, `Q` rounds a
corner with a quadratic curve, and `Z` closes the shape. viewBox defines a stable
coordinate system. Gradient IDs and filter IDs are unique per instance through
useId. `feGaussianBlur` diffuses selected strokes; it is static, not animated.
`clipPath` contains the broad inner-light stroke inside the shape. CSS clip-path on
hex-hit shapes the pointer target separately from decorative overflow. CSS masks are
not used in the final app, and no graphics engine is involved.

The Button `::before` pseudo-element supplies a shared translucent press/hover layer.
`content:""` creates it; absolute inset:0 covers the button; inherited radius follows
the control; pointer-events:none protects the real button's hit target. Its opacity
changes while geometry stays fixed. Dock labels share one engaged-index behavior,
not a tooltip library: a span describes each icon visually, while aria-label supplies
the accessible name. Escape clears the visible label.

### Reproduce the final architecture

1. Build the Docker services and keep browser-facing publication on loopback.
2. Define semantic tokens and connect Tailwind colors to CSS variables.
3. Apply the allowed theme before paint and persist only the theme ID.
4. Mount shared session state once, preserving Studio identity across routes.
5. Compose native controls and reuse the two material paths and seven illustrations.
6. Position desktop Honeycomb nodes, then switch to a real mobile grid.
7. Use one engaged dock index, visible keyboard focus and clean listener teardown.
8. Keep ordinary writing quiet; reserve illumination for navigation and selection.
9. Bound overlay content to the viewport and restore focus when it closes.

Questions: Why does changing opacity affect text? It composites all descendants.
Why is transition:none insufficient for reduced motion? The end transform can still
move instantly. Why retain the hidden Studio? Its refs and in-memory work must survive
navigation. Why use semantic tokens? Components share meaning across both palettes.
Why keep clip geometry separate from glow? The click target and visible light have
different boundaries.
## Final corrections to reproduce

In App.jsx, `Boolean(comparison || currentReview || post || manualEditing)` determines whether to render the result column. Each operand represents a reason to use the editor. Manual writing opens it without sending a request. JudgePanel separately returns null when both comparison and currentReview are absent. Editing a reviewed post invalidates its score until the user requests another review.

Previously the image heading was a label associated with a full-width file input. Both could activate the picker. The heading is now ordinary text. The visible button calls `fileRef.current?.click()`. The ref points to the hidden native input, optional chaining handles an absent node, and the input retains its existing change handler. Removing a thumbnail revokes its object URL. No event propagation override is needed.

Honeycomb keeps the SVG lighting mounted. Opacity rises over 220 ms and falls over 300 ms. Neighbor opacity takes 250 ms and illustration brightness takes 200 ms. A reversal starts from the current value. The geometry stays still.

PrecisionCursor writes the mouse coordinates directly to a fixed overlay using translate3d. Its children ignore pointer events. Only the ring eases between resting, interactive and pressed sizes. The native cursor is hidden after the custom layer becomes visible. Text controls, drag, touch, reduced motion and forced colors retain native behavior. Cleanup removes listeners and the layer. Appearance stores on or off under postwave.custom-cursor. Storage failure leaves the preference usable for the current visit.
