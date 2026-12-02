# PostWave AI design system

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
session activity. Studio is available; Brand DNA, Knowledge Base, Planner, Library
and Analytics remain planned. No fake metrics, user account or saved-history claim.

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
