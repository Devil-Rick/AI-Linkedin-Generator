from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from starlette.concurrency import run_in_threadpool
from backend.services.embeddings import close_embeddings
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import JSONResponse
from backend.routes.drafts import router as drafts_router
from backend.routes.brand_dna import router as brand_router
from backend.routes.health import router as health_router
from backend.routes.posts import router as posts_router
from backend.routes.knowledge import router as knowledge_router

from backend.core.database import database_lifespan
from backend.core.logging import configure_logging, RequestContextMiddleware

configure_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with database_lifespan(app):
        try:
            yield
        finally:
            await run_in_threadpool(close_embeddings)


app = FastAPI(title="PostWave API", version="0.3.0", lifespan=lifespan)
app.add_middleware(RequestContextMiddleware)
app.include_router(drafts_router)
app.include_router(brand_router)
app.include_router(health_router)
app.include_router(posts_router)
app.include_router(knowledge_router)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    if request.url.path.startswith("/knowledge/"):
        return JSONResponse(status_code=422, content={"detail": "Invalid knowledge request."},
                            headers={"Cache-Control": "no-store"})
    if request.url.path.split("/")[1:2] == ["brand-dna"]:
        return JSONResponse(status_code=422, content={"detail": "Invalid Brand DNA request."},
                            headers={"Cache-Control": "no-store"})
    if request.url.path.split("/")[1:2] == ["drafts"]:
        return JSONResponse(status_code=422, content={"detail": "Invalid draft request."})
    if request.url.path == "/refine":
        return JSONResponse(status_code=422, content={"detail": "Invalid refinement request."})
    return await request_validation_exception_handler(request, exc)
