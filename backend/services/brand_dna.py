"""Pure feedback and resolution. No storage, source inference or provider access."""
from backend.schemas.brand_dna import (
    AppliedStyle, BrandProfile, Choice, Grounding, Observation, Preferences,
    RequestChoices, Resolution, Review, Suggestion, phrase_key,
)


def review_analysis(profile: BrandProfile, analysis: dict) -> Review:
    return Review(profile=profile, pending=project_suggestions(analysis))


def project_suggestions(analysis: dict) -> tuple[Suggestion, ...]:
    """Project only the two supported rules. Never copy samples or explanation text."""
    pending = []
    for item in analysis["suggestions"]:
        metric = item["observation"]
        pattern = analysis["aggregate"]["patterns"][metric]
        evidence = Observation(metric=metric, support=pattern["support"],
                               eligible=pattern["eligible"], samples=pattern["samples"])
        pending.append(Suggestion(field=item["field"], value=item["value"], evidence=evidence))
    return tuple(pending)


def _change(profile: BrandProfile, **changes) -> BrandProfile:
    return BrandProfile.model_validate({**profile.model_dump(), **changes})


def _pending(review: Review, field: Choice) -> Suggestion:
    for item in review.pending:
        if item.field == field:
            return item
    raise ValueError("Suggestion is no longer pending.")


def reject(review: Review, field: Choice) -> Review:
    _pending(review, field)
    return Review(profile=review.profile, pending=tuple(s for s in review.pending if s.field != field))


def remove_approval(profile: BrandProfile, field: Choice) -> BrandProfile:
    return _change(profile, approved=tuple(s for s in profile.approved if s.field != field))


def accept(review: Review, field: Choice) -> Review:
    suggestion = _pending(review, field)
    profile = remove_approval(review.profile, field)
    updated = _change(profile, approved=(*profile.approved, suggestion))
    return Review(profile=updated, pending=reject(review, field).pending)


def modify(review: Review, field: Choice, value: str) -> Review:
    """A deliberate edit becomes explicit, with no hidden fallback to the old inference."""
    suggestion = _pending(review, field)
    profile = remove_approval(review.profile, field)
    explicit = Preferences.model_validate({**profile.explicit.model_dump(), field: value})
    if getattr(explicit, field) is None:
        raise ValueError("Choose a preference.")
    evidence = tuple(e for e in profile.edited_evidence if e.metric != suggestion.evidence.metric)
    updated = _change(profile, explicit=explicit, edited_evidence=(*evidence, suggestion.evidence))
    return Review(profile=updated, pending=reject(review, field).pending)


def resolve(profile: BrandProfile | None = None, *, request: RequestChoices = RequestChoices(),
            defaults: Preferences = Preferences(), grounding: Grounding = Grounding()) -> Resolution:
    """Resolve one field at a time. Only surviving profile values enter the snapshot."""
    layers = {"default": defaults}
    if profile and profile.enabled:
        layers["approved"] = Preferences(**{s.field: s.value for s in profile.approved})
        layers["saved"] = profile.explicit
    layers["request"] = request.explicit

    values, origins = {}, {}
    for origin, layer in layers.items():
        for field, value in layer.model_dump(exclude_none=True).items():
            values[field] = value
            origins[field] = origin

    if request.detailed_explanation:
        if request.explicit.post_length is None and values.get("post_length") == "short":
            values.pop("post_length")
        if request.explicit.detail is None and values.get("detail") == "overview":
            values.pop("detail")
        if request.explicit.narrative is None:
            values["narrative"], origins["narrative"] = "explanation", "request"

    if not grounding.allow_story:
        for field, blocked in (("narrative", "story"), ("opening", "anecdote")):
            if values.get(field) == blocked:
                values.pop(field)
    if not grounding.allow_first_person and values.get("first_person") != "avoid":
        values.pop("first_person", None)

    # Within-layer collisions fail schema validation. Across layers the higher rank wins.
    if values.get("preferred") and values.get("avoided"):
        priority = list(layers)
        low, high = sorted(("preferred", "avoided"), key=lambda k: priority.index(origins[k]))
        reserved = {phrase_key(p) for p in values[high]}
        values[low] = tuple(p for p in values[low] if phrase_key(p) not in reserved)
        if not values[low]:
            values.pop(low)

    applied = {k: v for k, v in values.items() if origins[k] in ("approved", "saved") and v}
    snapshot = None
    if profile and applied:
        snapshot = AppliedStyle(profile_id=profile.id, version=profile.version,
                                preferences=Preferences(**applied))
    return Resolution(effective=Preferences(**values), snapshot=snapshot)
