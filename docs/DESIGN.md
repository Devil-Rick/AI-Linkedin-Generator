# UI and interaction design

## Visual direction
A calm editorial workspace: warm off-white canvas, white panels, forest-green actions, muted sage borders and system typography. No external font or image dependencies. Compact uppercase section labels establish hierarchy without competing with the writing area.

## Layout
Header: product identity and Start fresh. Intro: product promise and a noninteractive workflow indicator. Main area: idea form on the left, feed preview and editable output on the right. Below 760px the sections stack in document order. The page scrolls naturally; output is never clipped to viewport height.

## Components
App owns session and request state. PostPreview renders plain text, local images and decorative feed actions. lib/api owns request construction, contract parsing and input validation. CSS defines shared button, field, panel, feedback and responsive treatments.

## Interaction states
- Empty: no fabricated draft; examples populate the idea field.
- Generating: input controls and generate action disabled; existing draft remains readable.
- Ready: draft populates the editor, focus moves to it, and a status message announces readiness.
- Editing: preview follows the editor; word and character counts update.
- Error: alert explains failure; dismiss button removes the alert.
- Copy: clipboard success announced; failure offers manual copying.
- Reset: immediately clears form, draft, images and feedback, and invalidates pending work.

## Accessibility
Visible labels, keyboard-operable native controls, focus outlines, status/alert regions and reduced-motion handling. Preview social actions are decorative, not fake clickable buttons. Images use filenames as fallback alt text. A full screen-reader and contrast audit remains a release check.

## Content honesty
The preview identifies itself as approximate. The UI explicitly says images remain local, source text is sent to AI, and nothing is automatically published. The user remains responsible for checking claims.

## Layout correction
The studio uses a 1440px maximum width, a compact header and introduction, readable 14-16px control/content text, and stronger secondary-text contrast. The preview/editor column has a shared surface to align it with the input panel. Below 760px, panels stack and fields use a single column. Natural scrolling remains available for images and long posts.

## Model comparison and judge feedback
A full-width panel below the workspace contains model cards with original drafts, scores and the judge pick. View judge feedback links from the editor to this panel. The active review shows five criterion scores, rationale, improvements and claims to check. Unranked and partial results have explicit notices. Editing text or changing the brief hides current scores and requests re-review. Original model cards retain their historical comparison. Review current draft is a manual action; each use sends the current brief and text to Gemini.

## Roadmap distinction
This document describes the current light editorial UI. The roadmap's premium dark design system is planned for Day 2 and has not been implemented by Day 1 foundation work.
