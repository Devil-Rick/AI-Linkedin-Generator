# User and data flows

## Generate and compare
Enter source -> choose style/audience -> client validation -> lock inputs -> POST /api/generate-post -> Pydantic validation -> build shared prompt -> Gemini and Groq generate concurrently -> validate drafts -> Gemini judge evaluates anonymous drafts against the original brief -> validate review schema and IDs -> compute weighted scores -> load the highest-scoring draft into the editor.

The UI shows both originals, their model identities, scores and the judge's recommended candidate. Selecting an alternative loads its text and feedback. No content is published.

## Improve and review again
Edit the draft or brief -> current feedback becomes stale -> Review current draft -> POST /api/review-post -> one Gemini judge call -> show refreshed scores, actionable improvements and claims to check. Original generated alternatives remain available. Copy text copies only the edited draft.

## Failures
One generator fails -> keep the other draft with incomplete-comparison warnings.
Both fail -> actionable API error; UI preserves the prior results.
Judge fails or returns invalid JSON/IDs/scores -> keep drafts unranked and show a warning.
Reset while pending -> clear state and abort fetch; ignore late results.

## Images
Select -> validate count/type/size -> local object URLs -> thumbnails and preview.
Remove/reset/unmount -> revoke URLs. No image bytes enter generation or review requests.

## Privacy
Source/brief goes to both providers. Both candidate drafts and source/brief go to Gemini for evaluation. Current text goes to Gemini for manual review. Each generation can use three paid calls; review uses one.
