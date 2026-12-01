# Product requirements

## Problem and audience
Professionals, founders and small teams need a quick way to turn real observations into concise LinkedIn posts while retaining editorial control.

## Product outcome
A user can enter an idea, specify tone and audience, generate a draft, edit it while seeing an approximate feed preview, and copy the final text. Success means a usable draft and clear recovery when generation fails; engagement or virality is not promised.

## Scope
- Input: 10–5,000 trimmed characters, one of four writing styles, audience of 2–120 trimmed characters.
- Generate through Gemini with a target of fewer than 100 words. This is a prompt target, not a guaranteed output limit.
- Keep input and draft visible together on desktop; stack panels on mobile.
- Allow manual editing, regeneration and text copy with feedback.
- Preview up to four JPG, PNG or WebP images of at most 5 MB each, with individual removal.
- Show empty, loading, success, validation, configuration, provider and clipboard failure states.
- Reset cancels the active browser request and clears session content.

## Non-goals
LinkedIn authentication, posting, scheduling, image generation/analysis, saved history, team accounts and engagement predictions are not implemented. Preview images are not attachments to the provider request or clipboard.

## Acceptance criteria
1. Blank or invalid input never reaches the provider.
2. Successful generation uses a JSON object containing a nonempty post string.
3. Failed regeneration preserves the prior draft and input.
4. Reset during generation cannot restore stale output.
5. Long drafts and mobile screens remain scrollable.
6. All inputs have labels; feedback is announced to assistive technology.
7. Users can remove images and see both copy success and failure feedback.
8. Backend errors do not expose provider details or credentials.

## Future evaluation
Before a public launch, measure generation success, latency, abandonment and copy completion with a privacy-reviewed analytics design. No analytics are currently collected by this application. Durable drafts and publication integrations require separate product decisions.
