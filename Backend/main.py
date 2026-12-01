from fastapi import FastAPI
from Backend.routes.health import router as health_router
from Backend.routes.posts import router as posts_router

app = FastAPI(title="PostWave API", version="0.3.0")
app.include_router(health_router)
app.include_router(posts_router)
