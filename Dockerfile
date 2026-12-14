FROM python:3.11-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH" \
    AGENT_LLM_PROVIDER=mock \
    AGENT_CHECKPOINT_DB=/data/agent_checkpoints.sqlite

COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-dev

COPY src ./src
COPY streamlit_app.py ./
RUN mkdir -p /data

EXPOSE 8501
HEALTHCHECK --interval=15s --timeout=5s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=4)"

CMD ["streamlit", "run", "streamlit_app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
