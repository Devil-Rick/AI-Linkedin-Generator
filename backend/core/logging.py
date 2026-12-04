"""Small, allowlisted application event logger and request context."""
from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
import json
import logging
from time import perf_counter
from uuid import uuid4
from starlette.responses import PlainTextResponse
from backend.core.exceptions import error_category

request_id: ContextVar[str | None] = ContextVar("request_id", default=None)
logger = logging.getLogger("postwave")


def configure_logging() -> None:
    if not any(getattr(handler, "postwave_handler", False) for handler in logger.handlers):
        handler = logging.StreamHandler()
        handler.postwave_handler = True
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    # Adapter warnings can include prompt feedback; SDK debug logs can include
    # bodies. Keep those library namespaces out of payload-free application logs.
    for namespace in ("langchain_google_genai", "langchain_groq", "groq", "google.genai", "httpx", "httpcore"):
        library = logging.getLogger(namespace)
        if not any(isinstance(handler, logging.NullHandler) for handler in library.handlers):
            library.addHandler(logging.NullHandler())
        library.propagate = False


def event(name: str, *, operation: str, provider: str | None = None,
          model: str | None = None, duration_ms: float | None = None,
          category: str | None = None, status: int | None = None,
          input_tokens: int | None = None, output_tokens: int | None = None,
          total_tokens: int | None = None) -> None:
    fields = dict(event=name, request_id=request_id.get(), operation=operation)
    if provider is not None:
        fields["provider"] = provider
    if model is not None:
        fields["model_id"] = hashlib.sha256(model.encode()).hexdigest()[:12]
    if duration_ms is not None:
        fields["duration_ms"] = round(duration_ms, 3)
    if category is not None:
        fields["error_category"] = category
    if status is not None:
        fields["http_status"] = status
    for key, value in (("input_tokens", input_tokens), ("output_tokens", output_tokens), ("total_tokens", total_tokens)):
        if type(value) is int and value >= 0:
            fields[key] = value
    logger.info(json.dumps(fields))


@contextmanager
def operation(name: str, provider: str, model: str):
    start = perf_counter()
    event(name + "_started", operation=name, provider=provider, model=model)
    try:
        yield
    except Exception as error:
        event(name + "_failed", operation=name, provider=provider, model=model,
              duration_ms=(perf_counter() - start) * 1000, category=error_category(error))
        raise
    else:
        event(name + "_completed", operation=name, provider=provider, model=model,
              duration_ms=(perf_counter() - start) * 1000)


class RequestContextMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        token = request_id.set(str(uuid4()))
        start = perf_counter()
        status = 500
        started = False

        async def send_with_id(message):
            nonlocal status, started
            if message["type"] == "http.response.start":
                started = True
                status = message["status"]
                message = dict(message)
                message["headers"] = [(key, value) for key, value in message["headers"]
                                      if key.lower() != b"x-request-id"]
                message["headers"].append((b"x-request-id", request_id.get().encode("ascii")))
            await send(message)

        try:
            event("request_received", operation="http")
            try:
                await self.app(scope, receive, send_with_id)
            except Exception as error:
                event("request_failed", operation="http", category=error_category(error))
                if started:
                    raise
                # Match the default sanitized 500 body without exposing exception details.
                await PlainTextResponse("Internal Server Error", status_code=500)(scope, receive, send_with_id)
        finally:
            try:
                event("request_completed", operation="http", status=status,
                      duration_ms=(perf_counter() - start) * 1000)
            finally:
                request_id.reset(token)
