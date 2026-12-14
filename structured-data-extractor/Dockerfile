FROM ghcr.io/astral-sh/uv:0.12.1 AS uv
FROM python:3.11-slim
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project \
    && useradd --uid 10001 --create-home app \
    && install -d -m 0700 -o app -g app /app/.dlq
COPY models.py extractor.py ingest.py app.py ./
COPY samples ./samples
COPY .streamlit ./.streamlit
USER app
EXPOSE 8501
CMD ["/app/.venv/bin/streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
