FROM ghcr.io/astral-sh/uv:0.12.1 AS uv
FROM python:3.12.13-slim-bookworm@sha256:4766d8b510c428e595d74b9cc5bbb2fae8e26316fffb4adc89908d79aacd58a2 AS build
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_NO_CACHE=1 UV_LINK_MODE=copy HF_HOME=/opt/huggingface HF_HUB_DISABLE_XET=1
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
RUN .venv/bin/python -c 'from huggingface_hub import snapshot_download; snapshot_download("sentence-transformers/all-MiniLM-L6-v2", revision="1110a243fdf4706b3f48f1d95db1a4f5529b4d41", allow_patterns=["*.json", "vocab.txt", "model.safetensors"], max_workers=2)'

FROM python:3.12.13-slim-bookworm@sha256:4766d8b510c428e595d74b9cc5bbb2fae8e26316fffb4adc89908d79aacd58a2
RUN groupadd --gid 10001 app && useradd --uid 10001 --gid 10001 --create-home app
WORKDIR /app
ENV PATH=/app/.venv/bin:$PATH HF_HOME=/opt/huggingface HF_HUB_DISABLE_XET=1 \
    HF_HUB_OFFLINE=1 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY --from=build --chown=app:app /app/.venv .venv
COPY --from=build --chown=app:app /opt/huggingface /opt/huggingface
COPY --chown=app:app src/ src/
USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=4s --start-period=45s \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8080/ready', timeout=3)"]
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8080", "--no-access-log", "--timeout-graceful-shutdown", "30"]
