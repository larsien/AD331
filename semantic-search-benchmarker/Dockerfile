FROM ghcr.io/astral-sh/uv:0.10.0 AS uv
FROM python:3.11-slim
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
ENV PYTHONUNBUFFERED=1 UV_LINK_MODE=hardlink OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
    HF_HOME=/app/.cache/huggingface TIKTOKEN_CACHE_DIR=/app/.cache/tiktoken \
    ANONYMIZED_TELEMETRY=False HF_HUB_DISABLE_XET=1
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-cache
COPY src ./src
COPY data ./data
EXPOSE 8501
CMD [".venv/bin/python", "-m", "streamlit", "run", "src/app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--browser.gatherUsageStats=false"]
