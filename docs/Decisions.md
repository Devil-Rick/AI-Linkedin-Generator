# Decisions

1. **Stable post contract.** Return an object with post, replacing the accidental set response. Reject malformed responses instead of displaying serialized JSON as a draft.
2. **Single supported provider path.** Repair Gemini generation and remove the broken, unused Groq branch. Keep the model configurable.
3. **Generation is independent of scoring/NLP.** The old route required an uninstalled spaCy model and invoked a second broken AI call for a printed score. Keep those experiments outside the critical path.
4. **Session-only workspace.** Avoid silently persisting professional drafts or image data. Refresh/reset clears content.
5. **Local image previews.** Preserve image selection while naming its actual behavior; there is no multimodal provider or LinkedIn upload contract.
6. **No automatic posting.** Copy is the explicit final action. Users inspect and edit generated output.
7. **Natural document scrolling.** Replace fixed-height hidden overflow so long drafts and smaller screens remain usable.
8. **Grounded prompt.** Ask the model not to invent statistics or achievements. This reduces prompting risk but is not factual verification.
