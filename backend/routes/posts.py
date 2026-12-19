from contextlib import aclosing

from anyio import CancelScope
from fastapi.responses import StreamingResponse
from fastapi import APIRouter, HTTPException
from backend.schemas.post_request import PostRequest
from backend.schemas.review_request import ReviewRequest
from backend.schemas.score_response import Candidate, ComparisonResponse
from backend.services.comparison_service import GenerationError, review_candidates
from backend.services.llm_service import ConfigurationError

from backend.workflows.generation.graph import run_generation, stream_generation

from backend.schemas.refinement import RefineInput, RefineResponse
from backend.services.refinement_prompt import ReviewedDraft
from backend.workflows.refinement import RefinementRequest, run_refinement

router = APIRouter(tags=["posts"])


@router.post("/generate-post", response_model=ComparisonResponse)
async def generate_post(data: PostRequest):
    try:
        return await run_generation(data)
    except ConfigurationError:
        raise HTTPException(503, "Generation is not configured. Set GEMINI_API_KEY and GROQ_API_KEY on the server.")
    except GenerationError:
        raise HTTPException(502, "Neither provider could generate a draft. Please try again.")


class GenerationStreamResponse(StreamingResponse):
    media_type = "text/event-stream"

    async def stream_response(self, send):
        try:
            await super().stream_response(send)
        finally:
            # A disconnect can cancel send() while the generator is at yield.
            with CancelScope(shield=True):
                await self.body_iterator.aclose()


@router.post("/generate-post/stream", response_class=GenerationStreamResponse)
async def generate_post_stream(data: PostRequest):
    async def frames():
        async with aclosing(stream_generation(data)) as events:
            async for item in events:
                yield f"data: {item.model_dump_json()}\n\n".encode("utf-8")

    return GenerationStreamResponse(frames(), headers={
        "Cache-Control": "no-store", "X-Accel-Buffering": "no",
    })


@router.post("/review-post", response_model=ComparisonResponse)
def review_post(data: ReviewRequest):
    return review_candidates(data, [
        Candidate(id="edited-draft", provider="user", model="Edited draft", post=data.post)
    ])


@router.post("/refine", response_model=RefineResponse)
async def refine(data: RefineInput):
    feedback = data.reviewed
    reviewed = None
    if (feedback and feedback.editor_text == data.editor
            and feedback.review.candidate_id in {data.candidate_id, "edited-draft"}):
        reviewed = ReviewedDraft(feedback.editor_text, feedback.review)
    result = await run_refinement(RefinementRequest(data.brief, data.editor, data.candidate_id,
                                                    data.intention, reviewed))
    return RefineResponse(candidate_id=data.candidate_id, status=result.status,
                          preview=result.preview, warnings=result.warnings)
