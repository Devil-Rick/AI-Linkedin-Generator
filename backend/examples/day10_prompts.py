"""Capture production message construction for synthetic inputs only, without provider I/O."""
import json
from uuid import UUID

from backend.schemas.brand_dna import BrandProfile, Onboarding, Preferences
from backend.schemas.post_request import GenerationInput, PostRequest
from backend.services.brand_dna import review_analysis
from backend.services.comparison_service import prepare_writing
from backend.services.langchain_foundation import to_messages
from backend.services.writing_context import generation_style
from backend.services.writing_style import analyze_samples
from backend.examples.day10_style import STORIES

BRIEF = dict(learning_text="I tried moving the network request outside the PostgreSQL transaction. "
             "The lock waits dropped in staging, but we haven't measured production yet.",
             style="Practical", audience="Backend engineers")
DIRECT = dict(tone="direct", post_length="short", detail="technical")
REFLECTIVE = dict(tone="conversational", ending="reflective")


def capture():
    brief = PostRequest(**BRIEF)
    result = {}
    for label, settings in (("A", None), ("B", DIRECT), ("C", REFLECTIVE)):
        profile = BrandProfile(id=UUID(int=1), name="Fixture", enabled=True,
                               background=Onboarding(role="Private example role"),
                               explicit=Preferences(**(settings or {})))
        review = review_analysis(profile, analyze_samples(STORIES))
        data = GenerationInput(**BRIEF, personalize=bool(settings), style_explicit=False)
        brand = generation_style(review.profile, data) if data.personalize else None
        primary, alternative, _ = prepare_writing(brief, brand)
        result[label] = {
            writer: [{"role": message.type, "content": message.content} for message in to_messages(prompt)]
            for writer, prompt in (("gemini", primary), ("groq", alternative))
        }
    return result


if __name__ == "__main__":
    print(json.dumps(capture(), ensure_ascii=False, indent=2))
