"""Offline demonstration with synthetic fixtures only."""
from backend.examples.day10_style import STORIES
from backend.schemas.brand_dna import BrandProfile, Grounding, Preferences, RequestChoices
from backend.services.brand_dna import accept, modify, reject, resolve, review_analysis
from backend.services.writing_style import analyze_samples


if __name__ == "__main__":
    manual = BrandProfile(id="00000000-0000-4000-8000-000000000001", name="Example",
                          enabled=True, explicit=Preferences(tone="direct", post_length="short"))
    review = review_analysis(manual, analyze_samples(STORIES))
    accepted = accept(review, "ending")
    edited = modify(review, "ending", "reflective")
    rejected = reject(review, "ending")
    detailed = RequestChoices(detailed_explanation=True)
    story = RequestChoices(explicit=Preferences(narrative="story"))
    for label, result in (
        ("cold", resolve()),
        ("manual", resolve(manual)),
        ("pending", resolve(review.profile)),
        ("accepted", resolve(accepted.profile)),
        ("modified", resolve(edited.profile)),
        ("rejected", resolve(rejected.profile)),
        ("detailed", resolve(accepted.profile, request=detailed)),
        ("grounded", resolve(manual, request=story, grounding=Grounding(allow_story=False))),
        ("disabled", resolve(BrandProfile(name="Off", explicit=manual.explicit))),
    ):
        print(label, result.effective.model_dump_json(exclude_none=True))
    print("profile bytes", len(accepted.profile.model_dump_json(exclude_none=True).encode()))
    print(resolve(accepted.profile, request=detailed).snapshot.model_dump_json(exclude_none=True))
