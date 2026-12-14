FROM python:3.11-slim
COPY --from=ghcr.io/astral-sh/uv:0.12.1 /uv /usr/local/bin/uv
WORKDIR /app
ENV PYTHONUNBUFFERED=1 TIKTOKEN_CACHE_DIR=/opt/tiktoken
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev \
    && .venv/bin/python -c "import tiktoken; tiktoken.get_encoding('o200k_base')" \
    && useradd --system --no-create-home gateway
COPY gateway ./gateway
USER gateway
EXPOSE 8000
CMD ["/app/.venv/bin/uvicorn", "gateway.app:app", "--host", "0.0.0.0", "--port", "8000"]
