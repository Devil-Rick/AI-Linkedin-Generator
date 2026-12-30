"""Request-local channels shared by generation workflow nodes."""
from typing import Annotated, Literal, NotRequired, TypedDict

from backend.schemas.post_request import PostRequest
from backend.schemas.brand_dna import AppliedStyle
from backend.schemas.score_response import Candidate, GenerationResponse
from backend.services.knowledge_context import KnowledgeScope, KnowledgeSnapshot
from backend.services.prompt_service import DraftPrompt

CandidateId = Literal["draft-a", "draft-b"]
Failure = Literal["configuration", "generation"]
Outcomes = dict[CandidateId, Candidate | Failure]
CANDIDATE_IDS: tuple[CandidateId, ...] = ("draft-a", "draft-b")


def merge_outcomes(current: Outcomes, update: Outcomes) -> Outcomes:
    if current.keys() & update.keys():
        raise ValueError("Duplicate candidate outcome")
    merged = current | update
    for cid, outcome in merged.items():
        if cid not in CANDIDATE_IDS:
            raise ValueError("Unknown candidate ID")
        if isinstance(outcome, Candidate):
            if outcome.id != cid:
                raise ValueError("Candidate ID differs from its outcome key")
        elif outcome not in ("configuration", "generation"):
            raise ValueError("Unknown failure category")
    return {cid: merged[cid] for cid in CANDIDATE_IDS if cid in merged}


class PreparedPrompts(TypedDict):
    knowledge: NotRequired[KnowledgeSnapshot]
    applied_style: NotRequired[AppliedStyle]
    gemini_prompt: DraftPrompt
    groq_prompt: DraftPrompt


class GenerationState(TypedDict):
    scope: NotRequired[KnowledgeScope | None]
    brand: NotRequired[AppliedStyle | None]
    knowledge: NotRequired[KnowledgeSnapshot]
    applied_style: NotRequired[AppliedStyle]
    request: PostRequest
    gemini_prompt: NotRequired[DraftPrompt]
    groq_prompt: NotRequired[DraftPrompt]
    outcomes: NotRequired[Annotated[Outcomes, merge_outcomes]]
    response: NotRequired[GenerationResponse]
