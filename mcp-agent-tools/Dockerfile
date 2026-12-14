FROM ghcr.io/astral-sh/uv:0.10 AS uv
FROM python:3.12-slim
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 APP_PORT=8515
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev && groupadd --gid 10001 mcp && useradd --uid 10001 --gid 10001 --create-home mcp
COPY src ./src
COPY data/enterprise_ops.db ./data/enterprise_ops.db
RUN chmod 0555 /app/data && chmod 0444 /app/data/enterprise_ops.db
USER mcp
EXPOSE 8515
HEALTHCHECK --interval=10s --timeout=4s --start-period=10s --retries=4 CMD ["/app/.venv/bin/python", "-c", "import os, urllib.request; assert urllib.request.urlopen('http://127.0.0.1:' + os.environ['APP_PORT'] + '/_stcore/health', timeout=3).read() == b'ok'"]
CMD ["/bin/sh", "-c", "exec /app/.venv/bin/streamlit run src/app.py --server.address 0.0.0.0 --server.port \"$APP_PORT\" --server.headless true --browser.gatherUsageStats false"]
