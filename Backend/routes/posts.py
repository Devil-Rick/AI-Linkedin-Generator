from fastapi import APIRouter, HTTPException
from Backend.models.post_request import PostRequest
from Backend.models.review_request import ReviewRequest
from Backend.models.score_response import Candidate, ComparisonResponse
from Backend.services.comparison_service import ComparisonService, GenerationError, review_candidates
from Backend.services.llm_service import ConfigurationError

router = APIRouter(tags=["posts"])


@router.post("/generate-post", response_model=ComparisonResponse)
def generate_post(data: PostRequest):
    try:
        return ComparisonService.generate(data)
    except ConfigurationError:
        raise HTTPException(503, "Generation is not configured. Set GEMINI_API_KEY and GROQ_API_KEY on the server.")
    except GenerationError:
        raise HTTPException(502, "Neither provider could generate a draft. Please try again.")


@router.post("/review-post", response_model=ComparisonResponse)
def review_post(data: ReviewRequest):
    return review_candidates(data, [
        Candidate(id="edited-draft", provider="user", model="Edited draft", post=data.post)
    ])
