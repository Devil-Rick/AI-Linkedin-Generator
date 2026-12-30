# PostWave AI design system

## Day 12 · Studio knowledge and historical sources

The Day 2 design freeze remains in effect. Use the existing theme tokens, Brand DNA checkbox treatment and native Select. Keep generation consent beside writing preferences. Show document scope only after opt-in. Empty explicit selections block generation. Never display vector settings or imply that a similarity score verifies a claim.

Use real retrieval events in the existing progress region. Keep the supporting passage disclosure between preview and editor. Local inspection is separate from permission to resend original references. Explain missing sources, preserve the current editor and warn that deletion cannot erase previously generated text. Preserve the Quiet Dock, Honeycomb, keyboard focus, precision cursor and reduced-motion behavior. [Desktop and mobile captures](development/day-12.md#final-visual-review) remain local review artifacts.

## Current authority — final Day 2, Phase D review

The approved Precision Honeycomb + Editorial Studio + Quiet Dock prototype is the
visual source of truth. Midnight Steel is the default; Warm Obsidian is selectable.
C2.1 implements themes/materials and Appearance; C2.2 integrates Honeycomb and Quiet
Dock. C2.3 extends Editorial Studio to writing, comparison, overlays and planned pages.
Day 2 is approved and the global design foundation is frozen. Future features extend Editorial Studio, Precision Honeycomb, Quiet Dock, both themes, original SVG illustrations and full-perimeter illumination. The final correction contract below governs progressive disclosure, the precision cursor, accessible responsive layouts and interaction behavior. An application-wide redesign requires explicit approval. Earlier batch sections record historical decisions.

Semantic tokens live in `frontend/src/styles/tokens.css`; Tailwind 3 reads the RGB
channels. No violet or rainbow feature accents remain in runtime styles. Historical
sections below describe earlier batches, not the current palette or final target.

| Role | Midnight Steel | Warm Obsidian |
|---|---|---|
| Canvas | #0C1015 | #0D0C0C |
| Surface/chrome | #13171F | #191614 |
| Raised | #1D2938 | #2E221C |
| Recess | #050304 | #1D1511 |
| Border | #303A49 | #49372D |
| Primary text | #F0F2F5 | #F6F0EA |
| Secondary text | #B4BDCB | #C6B7AC |
| Subtle text | #9BA7B8 | #B6A498 |
| Accent/focus | #B8D6F8 | #E6B08C |
| Text on accent | #0C1015 | #1D1511 |
| Control boundary | #758393 | #998475 |
| Material top | #202733 | #29211D |
| Light | #8DBCE9 | #C17D53 |
| Secondary light | #3C475A | #503628 |
| Specular | #E6F3FF | #FFF0DC |

Control boundaries use the approved engraving colors, stronger than the palette's
#5A6882/#7E5138 at small form boundaries. This deliberate accessibility adjustment
is separate from the unchanged energized material. The six reference palette colors
are all retained in Appearance swatches. Errors/success/warnings are semantic, muted
colors, not decorative feature identities. Geist remains self-hosted with its OFL.

`public/theme-init.js` applies the saved, allowlisted `postwave.theme` preference
before React/styles. Invalid/missing values use Midnight Steel. Storage failure does
not block startup or selection. `src/lib/theme.js` updates the root attribute and
notifies only theme subscribers; it does not touch session state or API functions.
Appearance has native pressed buttons, miniature previews, explicit selected marks,
keyboard focus and an announced storage result. Account settings remain planned.

### Material contract

`EnergizedSurface.jsx` ports C1's exact rectangle/rounded-hex paths, gradient stops,
filters, irregular dash patterns and deterministic fine filaments. All layers follow
the actual perimeter. Inward diffusion is clipped to the shape; outer bloom is
restrained. Unique React `useId` references prevent collisions. No rotating gradient,
corner-only glow, literal lightning, canvas framework or animation dependency.

The component supplies decoration only; the semantic host owns its content, focus,
click and shape-specific hit area. `.energized-surface` establishes an isolated
stack; `data-energy` selects rest/hover/selected/focus opacity. Fine-pointer hover is
supported for interactive hosts. A 180ms interruptible opacity transition uses the
existing easing token; keyboard and reduced-motion modes disable it. SVG filter
parameters never animate. Do not spread this material to every card. C2.1 uses it in
Appearance's miniature editor; full-size deployment belongs to the later approved batches.

### References, craft review and exceptions

Unslop, installed Impeccable craft-floor/manual fallback, Emil design engineering,
animate and animation-performance inform this integration. No skill engine or package
was installed. Watermelon search was consulted again for Appearance; catalog results
did not improve the approved custom composition, so no component was imported.
C1's inspected Watermelon Activities Card and Motion Primitives GlowEffect remain
references, not dependencies. See the original source:
https://github.com/ibelick/motion-primitives/blob/main/components/core/glow-effect.tsx.

The user's explicit full-perimeter material instruction overrides generic flat/no-glow
advice. Preserve its geometry and light layers during React integration. Unslop by
Damir Sokolovsky is credited under CC BY 4.0; existing Geist/Lucide notices remain.
No third-party source or screenshot is incorporated into application assets.

## Historical Day 2 design records

The following records preserve earlier decisions and milestone history. Their violet
palette, colored feature identities and planned Settings status are superseded by
C2.1 above. Layout replacement remains staged for C2.2 and C2.3.

Day 2 Batch 1 replaces the light Day 1 styling with the approved dark foundation.
The generator remains operational in the Batch 2 shell. The final Overview dashboard remains Batch 3.

## Tokens

Source of truth: frontend/src/styles/tokens.css, exposed through Tailwind 3.

| Role | Value |
|---|---|
| Canvas | #000000 |
| Sidebar/chrome | #181818 |
| Surface | #1F1F1F |
| Elevated | #272727 |
| Structural border | #313131 |
| Accent | #8B5CF6 |
| Primary text | #F4F4F5 |
| Secondary text | #A1A1AA |
| Focus/accent text | #C4B5FD |
| Text on accent | #000000 |
| Control boundary | #71717A |
| Error/success/warning | #FCA5A5 / #86EFAC / #FDE68A |

The stronger control boundary supports non-text contrast; black on violet supports
normal-text contrast. Structural borders retain the exact requested gray.
Geist is self-hosted with OFL license, followed by ui-sans-serif/system-ui/sans-serif.
No external font request. Regular through semibold weights; no italics or gradients.

Named typography in ui.css uses Tailwind's default scale: heading-5 24/32 semibold,
heading-6 20/28 semibold; title-2 18/28 medium, title-3 16/24 medium, title-4 14/20
medium; body-3 16/24 regular, body-6 14/20 regular; button-md 16/24 semibold,
button-sm 14/20 semibold; caption-2 14/20 regular, caption-4 12/16 medium,
caption-5 12/16 regular. Balanced headings, pretty prose and tabular counts/scores.

Spacing: 0, 2, 4, 8, 12, 16, 24, 32, 40, 48, 64, 80, 96px. Radii: 4px small,
8px controls, 12px cards. Controls have 44px minimum touch targets.

## Components and composition

- Button: native semantics, primary/secondary/ghost variants and md/sm/icon sizes.
  Static class maps retain Tailwind styles; explicit submit type for forms.
- Card: visual grouping with optional semantic element. No fake interactive states.
- Field: visible label, children and connected error; Input/Textarea/Select retain
  native keyboard behavior, attributes and React 19 ref-as-prop support.
- EmptyState: meaningful title and next-step guidance in preview and judge areas.
- Skeleton: static content-shaped lines plus accessible status. No spinner/shimmer.

Keep the existing two-column generator and stacked mobile flow. Remove redundant
nested cards and numbered eyebrows. Existing drafts remain visible while busy.
App retains generation/review/copy/reset state; controls own appearance and semantics.
Blur-triggered field errors supplement existing request validation. No custom select
or tooltip is needed. No fabricated metrics, product features or legal pages.

## Accessibility and motion

Visible labels, error descriptions, status/alert regions, skip link and 2px focus
rings. Body/placeholder text >=4.5:1 on used surfaces; controls >=3:1 against form
surface. Hover opacity is fine-pointer gated, 200ms cubic-bezier(0.22,1,0.36,1).
Press feedback is immediate opacity. Reduced motion removes transitions. No layout
animation or continuous effects. Disabled states use native behavior and subdued color.

## References and exceptions

Consulted installed landing-page-design, Impeccable 4.13.0 extract/craft-floor,
Emil design engineering/review-animations and Watermelon UI skills. Impeccable's
native engine was absent and its cache unwritable; followed documented text fallback.
Demostack is the primary composition reference; macOS Sidebar the future navigation
motion reference; Agndex informs semantic states and compact grouping. No dashboard
source was copied. Motion Primitives AnimatedBackground/TextShimmer were inspected,
but shared-layout animation and gradient shimmer are unnecessary for this batch.

Explicit product rules take priority: JSX, Tailwind 3, Lucide exception, flat dark
surfaces and restrained motion. Marketing hero gradients, floating glass navigation,
large headings and tagline reveals do not apply to this working tool foundation.
Sidebar width springs, extra icon packages and shadcn dependencies were not copied.

See [Batch 1 walkthrough and evidence](development/day-02.md).

## Day 2 Batch 2: application shell

The shared shell is now implemented; the final Overview dashboard remains Batch 3.
The generator runs at /studio. Overview (/), /brand-dna, /knowledge, /planner,
/library, /analytics and /settings are honest planned-feature pages. Unknown URLs
show a recovery page. Create post navigates to Studio without clearing work.

### Direction contract

THESIS: a personal branding workspace with compact navigation and the real writing
workflow at its center. No invented metrics or dashboard filler.
OWN-WORLD: preserve black/charcoal, Geist and Batch 1 controls; feature color lives
in icons and small marks, never large saturated panels.
STORY: find a workspace area, recognize its availability, and create or resume a draft.
FIRST VIEWPORT: 256px desktop sidebar (80px compact), an 80px header with Create post,
and a fluid main region. Below 1024px, a native modal drawer replaces the sidebar.
FORM: seed: none (pinned), "Use Demostack as the main application-shell reference
and macOS Sidebar as the main navigation interaction reference."
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish
review, the verdict, DESIGN.md, and every shipping raster carrying its provenance.
No new raster assets ship in Batch 2; screenshots are actual local browser output.

### Feature accents

| Feature | Token | Color |
|---|---|---|
| AI Studio | --feature-studio | #8B5CF6 |
| Brand DNA | --feature-brand | #F472B6 |
| Knowledge Base | --feature-knowledge | #38BDF8 |
| Content Planner | --feature-planner | #FBBF24 |
| Content Library | --feature-library | #A3E635 |
| Analytics | --feature-analytics | #2DD4BF |

Overview and Settings use the existing light violet #C4B5FD. Labels remain neutral
for readable contrast. Active links have a neutral full background and colored dot.

### Interaction contract

- Native anchors through React Router preserve modified clicks and history.
- Collapse preference alone is stored locally. Draft content stays in React memory.
- Sidebar surface scales, labels fade/translate, and selection moves via transform.
  The main layout changes once; a native View Transition crossfades snapshots.
  Unsupported browsers switch directly. No width or height animation.
- Pointer route changes use a small 8px entrance; keyboard route changes are instant.
  Movement uses 500ms and cubic-bezier(0.22,1,0.36,1), following the uploaded skill
  over Emil's general shorter-duration preference. Hover/tooltips use 200ms.
- Native dialog supplies mobile navigation and quick navigation. Background scroll
  locks, Tab cycles, Escape closes, focus returns. Mobile selection closes the menu.
- Collapsed tooltips support hover, focus, Escape, and a hover bridge; they are fixed
  outside the rail so short-screen scrolling cannot clip them.
- Command palette: Ctrl/Cmd+K, search, arrows, Enter, Escape; no entrance animation.
- A 6px accent follows the native pointer only over workspace navigation. It never
  replaces cursor semantics, uses pointer-events:none and no trail, and is disabled
  for touch/reduced motion. Scroll, resize, viewport exit and blur clear it.

### Applied references and deliberate exceptions

Demostack supplied the sidebar/header/content separation; macOS Sidebar supplied
selection and label-transition inspiration. Agndex informed route-derived labels
and semantic current-page state. Their dashboard code/assets were not copied.
Motion Primitives AnimatedBackground, TransitionPanel and Disclosure were inspected;
keyed panel replacement would lose generator state and was not adopted. No standalone
tooltip source was found in its inspected core catalog; local CSS supplies tooltips.
Watermelon and Motion Primitives licenses were verified as MIT before implementation.
No copied source means no third-party dashboard files are distributed.

Impeccable Operate-mode hierarchy and craft-floor rules shape the compact neutral
chrome. Emil's performance guidance led to rejecting full-workspace translation:
it repeatedly recalculated layout in Chromium. Snapshot crossfade reduced the
measured animated-phase layout delta from 12 to 2. Real-device profiling remains open.
Native dialog is a deliberate alternative to Emil's Base UI/cmdk recommendations:
this scope needs no component framework, and focus behavior was checked directly.
React's state-preservation guidance underpins the permanently mounted Studio.
The user-authorized subtle pointer indicator is an exception to Emil's preference
against decorative pointer tracking in operational tools. No spring/trailing delay.

The old Batch 1 statements above describe that checkpoint; this section supersedes
its deferred shell, tooltip and routing decisions. Full evidence and learning are
in development/day-02.md under Batch 2.

## Day 2 Batch 3: Overview

The root route now contains the approved Overview. A split welcome/composer leads
into five guidance buttons, an asymmetric six-feature navigation grid and actual
session activity. Brand DNA now opens its local writing workspace. See the interaction rules below.

Preserve the Batch 1 neutral palette/Geist and Batch 2 feature colors. Studio is the
largest feature, Brand has a small voice-mark illustration, Planner/Library are
compact and Analytics is a horizontal row. SVG geometry is decorative, not data.
Tablet uses two columns; mobile stacks with left alignment and wrapping controls.

AppLayout owns one useStudioSession and keeps both Overview and Studio mounted.
Overview's proposed brief is separate until validated transfer. Replacement requires
confirmation when Studio has different existing work; only the brief changes.
Draft, images, tone and audience remain. Existing feedback can become stale.
Transfer never triggers generation, and active requests block replacement. Activity
is derived from current session state without another store; refresh loses it.

Motion: 500ms opacity/8px entrance, 60ms suggestion offset, 200ms hover overlay,
2px icon/arrow motion and .98 press scale. Fine-pointer hover and reduced-motion
gates apply. Reuse native dialog, focus restoration and shell tooltip behavior;
block command palette while replacement confirmation is open.

Manual Impeccable craft-floor review informed hierarchy and composition. Emil's
interaction/performance guidance informed modal and motion decisions. Watermelon
Demostack dashboard-content, Journal Navigation and Feature 1 actual sources were
consulted for section hierarchy, selected-item state and varied spans. Motion
Primitives AnimatedBackground informed selection; TextShimmer was rejected for
continuous gradient animation. No source dashboard copied, no dependencies added.
Uploaded skill timing and existing Lucide exception remain deliberate choices.

See development/day-02.md, Batch 3, for the code walkthrough, full changed-file
inventory, screenshots, verification results and remaining limitations.

## Day 2 final polish

Preserve the approved visual composition. Command search now uses body-3 at 16px;
keyboard active results scroll instantly into view. Keyboard modality disables
sidebar/selection/drawer/tooltip transitions; pointer timing remains unchanged.
Cursor decoration clears on keydown/press/drag. Dialog restoration targets main if
a resize hides its opener. No added animation library, gradient, card or product feature.
Manual Impeccable/Emil review and three-engine verification are recorded in
 development/day-02.md Batch 4; this is not full accessibility or native Safari certification.

## Current integration — C2.2 Precision Honeycomb and Quiet Dock

C2.2 supersedes the retained-sidebar scope described above. The application now uses
Precision Honeycomb, the minimal PostWave wordmark header, and Quiet Dock. C2.3 and
the deeper Day 3 Studio redesign have not begun. C2.1 themes/materials are reused.

The desktop dock is fixed 20px from the left, 60px wide and vertically centered.
Nine 44px targets expose New post and all eight routes. One local engaged index owns
label visibility and surrounding opacity (.6); the active route remains a distinct
surface. Labels sit outside the dock and switch immediately on handoff. Arrow keys,
Home/End and Escape are supported. Keyboard feedback and reduced motion are instant.
No width animation, magnification, permanent labels, account badge or active dots.

Overview composes Honeycomb, the real controlled composer, five suggestions and real
session activity. Seven 31.2%-wide hexagons use the approved percentage positions and
240/276 aspect ratio. GeometricIllustration contains the original C1 constructions;
EnergizedSurface retains the existing six-edge material. A transparent polygon is the
link hit area; decorative SVGs ignore pointer input. Central light is .72, rest .08,
engaged 1; surrounding nodes dim to .85 and the central node to .9. Local interaction
state avoids relying on SVG hover invalidation in WebKit. Memoized material/illustration
children avoid rebuilding geometry during hover. Only opacity and a 2px illustration
translation transition; there are no animation loops.

At tablet widths the composer and suggestions sit below the geometry. At <=600px the
composer leads, followed by a central writing tile and two-column tools. Mobile/short
windows use Overview, Studio and More in a safe-area-aware bottom dock; More opens a
native dialog with all routes. Desktop navigation is hidden below 1024px or at <=600px
height. Responsive focus moves to main when its previous navigation control disappears.

The approved complete composition was visually compared at 1440x1000 and 390x844 in
both themes. All seven node rectangles have 0px difference relative to their geometry
container at these sizes. Real session copy, native input metrics and 44px mobile
suggestions are deliberate differences. The prototype's preview toolbar is absent.
See http://127.0.0.1:5180/c2-2/ for actual rendered comparisons and close-ups.

Skills applied: Unslop (Damir Sokolovsky, CC BY 4.0), installed Impeccable manual
craft-floor, Emil design-eng/animate/animation-performance, landing-page-design,
Watermelon vertical-tooltip-navbar source and Motion Primitives Dock source. Their
clip-path tooltip delay, magnifying width and extra dependencies were not copied.
The installed React skill was unavailable after searching; official React guidance
on preserving state was consulted instead:
https://react.dev/learn/preserving-and-resetting-state
https://ui.watermelon.sh/animated-components/vertical-tooltip-navbar
https://github.com/ibelick/motion-primitives/blob/main/components/core/dock.tsx

## C2.3 application-wide presentation contract

The Studio is a writing workspace: brief and draft above editorial comparison, without an enclosing input card or decorative workflow steps. Preserve the real feed preview, image controls and all generation behavior. Source and editor surfaces stay quiet. Selected candidate rectangles reuse EnergizedSurface at selected intensity; other candidates retain the same depth with resting illumination. Selection is visual, not a change to ranking.

Overlays reuse the exact rectangular SVG material at reduced intensity (.32). Native dialog retains top-layer placement, inert background, scroll lock, focus containment and restoration. Interior padding is not a dismissal target; only clicks outside its bounding rectangle dismiss. Frequent command navigation and dismissal remain instant, deliberately overriding a decorative exit animation. Occasional mobile-overlay entry uses opacity and 4px translation over 180ms; keyboard and reduced-motion entry are immediate. No animation changes the shader geometry or filter values.

Planned pages reuse their original Honeycomb illustration beside honest feature copy, a planned status and working Studio/Overview links. No future controls or fabricated content. The 404 uses the same recovery composition. Appearance previews reuse the real hexagonal SVG and original writing illustration, with an energized selected theme card. Preview-local engraving color prevents a Steel illustration inheriting Warm engraving.

| Decision | Applied guidance and reference |
|---|---|
| Remove enclosing brief card, redundant introductory framing and workflow decoration | Unslop product-world restraint; Impeccable Operate hierarchy; approved Editorial Studio |
| Preserve Geist, controlled spacing and semantic RGB tokens | Uploaded landing-page-design; deliberate user-approved exception for original geometry and illumination |
| Selected candidate earns full-perimeter material, ordinary editor remains quiet | Approved C1 material laboratory and Reference 4; Unslop's limited rich-material moments |
| Compact search rows and actual keyboard hints | Watermelon Command Search source retrieved through MCP; adapted spacing only, no example commands or dependencies |
| Native dialog plus shared decorative layer | Motion Primitives dialog source as composition reference; existing focus lifecycle retained |
| Instant command selection/dismissal; 180ms occasional opacity/transform entry | Emil design-engineering, animate and animation-performance; avoid repeated entrance motion and animated SVG filters |
| Keep the Studio component identity and session ownership unchanged | React preserving/resetting-state guidance; no theme-based keys or duplicate state |
| Corresponding original SVG on each planned feature | Approved Honeycomb compositions; Impeccable clarity and honest unavailable states |

References: https://ui.watermelon.sh/animated-components/command-search ; https://github.com/ibelick/motion-primitives/blob/main/components/core/dialog.tsx ; https://react.dev/learn/preserving-and-resetting-state . Sources inform implementation; no third-party component source was copied or installed. Impeccable used manually because its engine remained unavailable. Installed React skill was unavailable; official React guidance supplied that reference. Existing Geist licensing remains unchanged.
## Phase D confirmed corrections

The approved composition and material paths remain unchanged. Inactive Honeycomb
opacity increased from .68 to .85 (central .85 to .9) because captions were too dim.
Keyboard and reduced-motion focus no longer applies the illustration's -2px lift;
static illumination and underline retain selection/focus feedback. Appearance press
scaling is likewise disabled in those modes. Mobile menu content is height-bounded
and internally scrollable, including immediately above the 600px short-height boundary.
The short-dialog overflow rule now matches the material-host selector specificity.

Unslop's audit found no reason for a new visual direction. Impeccable's contrast and
viewport guidance identified the caption and scrolling corrections. Emil's animation
review identified movement remaining after transition suppression. React best-practices
review supported retaining memoized geometry, one mounted session and cleaned-up
listeners; unused icon metadata and dead earlier topbar/workflow CSS were removed.
No SWR, animation framework, graphics engine or new dependency was introduced.

| Before | After | Reason |
|---|---|---|
| transition:none but focused illustration still displaced | transform:none for reduced-motion and keyboard | No geometric movement in those modes |
| Strong whole-node dimming | .85 inactive / .9 central | Retain readable captions while preserving emphasis |
| Short menu lower links could fall outside viewport | Bounded internally scrolling mobile panel | All routes remain reachable at short heights |
| Stale sidebar/cursor learning instructions | Consolidated current architecture | Teach the shipped implementation |

Reference 4 remains inspiration for full-perimeter light, not a pixel-copy target.
The approved laboratory is the exact geometry/material reference. Real Studio retains
feed preview, actual candidate comparison and judge feedback absent from the visual
prototype. Mobile layouts prioritize the composer and readable text rather than
shrinking the full desktop tessellation. These are deliberate functional differences.
See [third-party references](THIRD_PARTY_REFERENCES.md) and the Phase D closure report.
## Final correction contract

1. Give every visible element a user task.
2. Reveal results when a draft or comparison exists.
3. Keep one review action beside the editable draft.
4. Match the clickable area to its visible control.
5. Let hover transitions reverse from their current opacity.
6. Describe only observable request states.
7. Reserve energized lighting for selection, focus and navigation.
8. Use shared theme tokens for light, text and engraving.
9. Preserve native editing, keyboard, reduced-motion and touch behavior.
10. Extend the existing dock, materials and writing flow for future features.

Overview ends with the Honeycomb, composer and suggestions. Studio initially centers the brief. A result or explicit manual-writing action opens the editor. Judge feedback requires a comparison or review. Appearance persists the precision cursor preference independently of the theme.

## Studio refinement

Place Refine beside Review current draft for a generated candidate. Use the shared focus-contained editorial overlay for the six editorial intentions and the separate revision preview. Keep the editor available during the request and offer cancellation. Accept revision is the preview's primary action. Discard and Escape dismiss the preview. Preserve theme tokens, native focus rings, reduced-motion behavior and scrollable content on short screens.

## Studio generation progress

Place the live stage and Stop waiting action directly below the generation button. Announce stage changes politely. Show independent Gemini and Groq text statuses once writing begins; readiness and unavailability must be legible without color. Use existing theme tokens and disable status transitions for reduced motion. Remove the progress region when the request settles. Keep the editor contents visible throughout regeneration.

## Draft Library and explicit saving

The Library uses a searchable editorial list. Lead with the title and writing preview; place modification time and the persisted review status below them. Keep Open in Studio, Rename and Delete visible. On narrow screens move the action group below the preview. Use the shared theme tokens, controls and native modal. Page changes require no entrance animation. Show pagination only when another page exists.

Studio keeps Save draft and its status beside Start fresh. Saved acknowledges the exact submitted editor and form. An unfinished request says Saving; newer local edits remain Unsaved. On conflict preserve local text and offer Copy local text or a guarded Open latest saved version. Replacing unsaved work offers Save changes, Continue without saving and Cancel. Ordinary navigation preserves the session. Preview images stay in the tab.

## Studio revision history

Show History beside Save draft for saved sessions. Use the existing native editorial dialog and focus return. Show newest revisions first with local timestamps, change type and a current marker. Selecting a row opens a read-only preview. Confirm restore is the only write action. Call out unsaved edits before confirmation. Keep the text scrollable on narrow screens and surface failures within the dialog.

## Knowledge Base interactions

Keep the existing shell, dock and Knowledge honeycomb illustration. Use a single editorial document list and one energized search surface. On mobile reserve space for the floating navigation, stack the scope selector below the question and keep each document’s metadata with its title.

Only Upload file opens the picker. Paste notes opens a separate form. Confirm permission before indexing. Use native dialogs with focus restoration, literal source passages and an explicit confirmation for deletion. Keep the row visible until the server acknowledges deletion. Do not display invented progress or confidence. Restrict motion to brief, interruptible feedback with reduced-motion support.

## Brand DNA interaction rules

Use the existing Brand DNA geometric illustration and one editorial workspace. Lead with profile name, activation, tone, length, detail and first-person usage. Group structure, expression controls and optional background under keyboard-operable disclosures. Keep the explicit save action and status together. Save acknowledges only the submitted form. A newer edit remains unsaved. Preserve edits across navigation. A version conflict requires a deliberate reload before discarding edits.

Place optional examples beside preferences on wide screens. Stack them below on narrow screens with a direct jump link. Require permission and explicit analysis. Show per-sample measurements, eligibility and support counts separately from suggestions. Collapse editable samples after sufficient analysis, retain Edit samples and Clear samples, and invalidate observations on edit. Show Accept, Modify and Reject without invented scores. Keep accepted settings removable. A reset dialog explains loss of current settings and retention of historical snapshots.

Use native controls, shared focus handling, restrained 150 ms switch and disclosure transitions, and no added motion under reduced motion. Use the existing Midnight Steel and Warm Obsidian tokens. Studio identifies availability for the next generation separately from the version actually applied to the displayed draft. Retry profile checks only availability. Never replay generation from a retry control.
