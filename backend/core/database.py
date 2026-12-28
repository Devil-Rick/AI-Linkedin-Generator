"""Process-owned pool and request-owned synchronous sessions."""
from collections.abc import Iterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from starlette.concurrency import run_in_threadpool

from backend.core.config import database_url


def make_engine():
    return create_engine(
        database_url(), pool_size=3, max_overflow=2, pool_pre_ping=True,
        hide_parameters=True, connect_args={"connect_timeout": 5},
    )


@asynccontextmanager
async def database_lifespan(app: FastAPI):
    engine = make_engine()
    app.state.sessions = sessionmaker(engine)
    try:
        yield
    finally:
        await run_in_threadpool(engine.dispose)


def get_session(request: Request) -> Iterator[Session]:
    with request.app.state.sessions() as session:
        yield session
