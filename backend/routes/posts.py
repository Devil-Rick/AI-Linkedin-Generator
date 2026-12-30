from contextlib import aclosing

from anyio import CancelScope
from fastapi.responses import StreamingResponse
from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from backend.routes.drafts import local_workspace
from backend.schemas.post_request import GenerationInput, PostRequest
from backend.services import brand_profiles
from backend.services.writing_context import generation_style
from backend.schemas.review_request import ReviewRequest
from backend.schemas.score_response import Candidate, ComparisonResponse, GenerationResponse
from backend.services.knowledge_context import KnowledgeScope
from backend.services.historical_knowledge import resolve
from backend.services.comparison_service import GenerationError, review_candidates
from backend.services.llm_service import ConfigurationError

from backend.workflows.generation.graph import run_generation, stream_generation

from backend.schemas.refinement import RefineInput, RefineResponse
from backend.services.refinement_prompt import ReviewedDraft
from backend.workflows.refinement import RefinementRequest, run_refinement

router = APIRouter(tags=["posts"])


def _load_profile(request: Request):
    with request.app.state.sessions() as session:
        return brand_profiles.retrieve(session)


async def _profile(request: Request):
    try:
        local_workspace(request)
        return await run_in_threadpool(_load_profile, request)
    except HTTPException as exc:
        if exc.status_code not in (404, 503):
            raise
        raise HTTPException(503, "Brand DNA is unavailable. Turn it off to continue.",
                            headers={"X-Brand-DNA": "unavailable"}) from None


async def _generation_input(data: GenerationInput, request: Request):
    brief = PostRequest.model_validate(data.model_dump(include=set(PostRequest.model_fields)))
    profile = await _profile(request) if data.personalize else None
    style = generation_style(profile, data) if profile and profile.enabled else None
    options = {"brand": style} if style else {}
    if data.use_knowledge:
        try:
            local_workspace(request)
            sessions = request.app.state.sessions
        except HTTPException as exc:
            if exc.status_code not in (404, 503):
                raise
            sessions = None
        options["scope"] = KnowledgeScope(sessions, data.document_ids)
    return brief, options


@router.post("/generate-post", response_model=GenerationResponse)
async def generate_post(data: GenerationInput, request: Request):
    brief, options = await _generation_input(data, request)
    try:
        return await run_generation(brief, **options)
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
async def generate_post_stream(data: GenerationInput, request: Request):
    brief, options = await _generation_input(data, request)
    async def frames():
        async with aclosing(stream_generation(brief, **options)) as events:
            async for item in events:
                yield f"data: {item.model_dump_json()}\n\n".encode("utf-8")

    return GenerationStreamResponse(frames(), headers={
        "Cache-Control": "no-store", "X-Accel-Buffering": "no",
    })


@router.post("/review-post", response_model=ComparisonResponse)
def review_post(data: ReviewRequest, request: Request):
    evidence = ""
    if data.knowledge:
        local_workspace(request)
        evidence, _ = resolve(request.app.state.sessions, data.knowledge, data)
    return review_candidates(data, [
        Candidate(id="edited-draft", provider="user", model="Edited draft", post=data.post)
    ], evidence=evidence)


@router.post("/refine", response_model=RefineResponse)
async def refine(data: RefineInput, request: Request):
    evidence = ""
    if data.knowledge:
        local_workspace(request)
        evidence, _ = await run_in_threadpool(resolve, request.app.state.sessions, data.knowledge, data.brief)
    style = data.applied_style if data.personalize else None
    if style:
        current = await _profile(request)
        if not current or not current.enabled or current.id != style.profile_id or current.version < style.version:
            style = None
    feedback = data.reviewed
    reviewed = None
    if (feedback and feedback.editor_text == data.editor
            and feedback.review.candidate_id in {data.candidate_id, "edited-draft"}):
        reviewed = ReviewedDraft(feedback.editor_text, feedback.review)
    result = await run_refinement(RefinementRequest(data.brief, data.editor, data.candidate_id,
                                                    data.intention, reviewed, style, evidence))
    return RefineResponse(candidate_id=data.candidate_id, status=result.status,
                          preview=result.preview, warnings=result.warnings)
