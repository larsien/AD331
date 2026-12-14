FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

COPY pyproject.toml uv.lock* ./
RUN uv sync --frozen --no-dev || uv sync --no-dev

COPY src ./src
COPY data ./data
COPY scripts ./scripts

ENV PYTHONUNBUFFERED=1 \
    HF_HOME=/data/hf-cache \
    CHROMA_DIR=/data/chroma \
    EXECUTION_MODE=MOCK

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8501/_stcore/health || exit 1

CMD ["uv", "run", "--no-dev", "streamlit", "run", "src/app.py", "--server.port=8501", "--server.address=0.0.0.0"]
