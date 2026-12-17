from fastapi import APIRouter, HTTPException
from backend.schemas.post_request import PostRequest
from backend.schemas.review_request import ReviewRequest
from backend.schemas.score_response import Candidate, ComparisonResponse
from backend.services.comparison_service import GenerationError, review_candidates
from backend.services.llm_service import ConfigurationError

from backend.workflows.generation.graph import run_generation

router = APIRouter(tags=["posts"])


@router.post("/generate-post", response_model=ComparisonResponse)
async def generate_post(data: PostRequest):
    try:
        return await run_generation(data)
    except ConfigurationError:
        raise HTTPException(503, "Generation is not configured. Set GEMINI_API_KEY and GROQ_API_KEY on the server.")
    except GenerationError:
        raise HTTPException(502, "Neither provider could generate a draft. Please try again.")


@router.post("/review-post", response_model=ComparisonResponse)
def review_post(data: ReviewRequest):
    return review_candidates(data, [
        Candidate(id="edited-draft", provider="user", model="Edited draft", post=data.post)
    ])
