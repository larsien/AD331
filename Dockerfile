FROM python:3.11-slim AS runner
RUN pip install --no-cache-dir pytest==8.4.2
COPY squad/runner.py /opt/squad/runner.py
ENV PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONUNBUFFERED=1
USER 65534:65534
ENTRYPOINT ["timeout", "--signal=KILL", "12", "python", "-I", "-B", "/opt/squad/runner.py"]

FROM docker:27-cli AS docker_cli
FROM ghcr.io/astral-sh/uv:0.12.1 AS uv_cli
FROM python:3.11-slim AS app
COPY --from=docker_cli /usr/local/bin/docker /usr/local/bin/docker
COPY --from=uv_cli /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-dev --no-install-project
COPY src src
EXPOSE 8501
CMD [".venv/bin/python", "-m", "streamlit", "run", "src/app.py", "--server.address=0.0.0.0", "--server.headless=true"]
