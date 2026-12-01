# Validation and remaining gaps

## Automated checks
npm test runs Node's test runner for input boundaries, malformed response rejection and transport failures.
python -m unittest discover -s tests -p "test_*.py" checks health, successful API shape, invalid requests, missing configuration and sanitized upstream errors using a mocked provider.
npm run build checks frontend compilation and bundling.

## Browser checklist
- At 360px and desktop width, confirm no horizontal overflow and all controls remain reachable.
- Generate, edit and copy a draft; verify pasted content matches edits.
- Fail a regeneration and confirm the previous draft remains.
- Reset during generation; confirm late responses do not restore content.
- Reject oversized, unsupported and fifth images; remove individual images.
- Exercise keyboard navigation and screen-reader status announcements.
- Deny clipboard permission and verify recovery guidance.
- Inspect long drafts and page scrolling.

## Live integration
Use a configured Gemini account to verify a real generation. This is distinct from mocked tests and may incur provider charges. Health alone is not evidence of provider readiness.

## Remaining scope
No authentication, public rate limiting, durable drafts, analytics, LinkedIn publishing or upload integration. Prompt word targets and factual accuracy are not guaranteed. Legacy NLP/scoring modules are experimental. Browser behavior and live-provider checks should be recorded separately from compile and unit-test results.

## Recorded validation � 2026-12-01
- Production Vite build: passed.
- Backend: 6 unittest cases passed; provider mocked.
- Frontend API/input logic: 4 Node tests passed.
- Headless Edge against the production build: generation, editing, clipboard copy, failed regeneration preservation, image removal, reset race and 360px overflow checks passed. No page runtime errors. Generation responses were intercepted fixtures.
- Desktop screenshot visually inspected.
- Real Gemini generation, full assistive-technology audit and production deployment were not verified.
