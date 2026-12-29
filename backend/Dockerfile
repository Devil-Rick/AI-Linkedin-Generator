FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY backend/requirements.txt backend/constraints-docker.txt backend/
RUN python -m pip install --no-cache-dir -r backend/requirements.txt -c backend/constraints-docker.txt
COPY backend/requirements-embeddings.lock backend/
RUN python -m pip install --no-cache-dir --no-deps --only-binary=:all: --require-hashes -r backend/requirements-embeddings.lock && python -m pip check
ENV OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
RUN useradd --create-home --uid 10001 appuser
COPY --chown=appuser:appuser backend/ backend/
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2)"
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload", "--reload-dir", "/app/backend", "--no-access-log"]
