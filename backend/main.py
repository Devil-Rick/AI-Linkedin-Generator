from fastapi import FastAPI
from backend.routes.health import router as health_router
from backend.routes.posts import router as posts_router

from backend.core.logging import configure_logging, RequestContextMiddleware

configure_logging()
app = FastAPI(title="PostWave API", version="0.3.0")
app.add_middleware(RequestContextMiddleware)
app.include_router(health_router)
app.include_router(posts_router)
