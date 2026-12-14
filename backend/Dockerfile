FROM node:22-trixie-slim AS codex
RUN npm install --global @openai/codex@0.177.4 \
    && install "$(find /usr/local/lib/node_modules/@openai/codex -type f -name codex)" /usr/local/bin/codex-native

FROM python:3.11-slim

# ffmpeg: audio decoding fallback for faster-whisper/PyAV inputs
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir uv

WORKDIR /app
COPY pyproject.toml uv.lock* ./
RUN uv sync --no-dev --no-install-project 2>/dev/null || uv sync --no-dev

COPY --from=codex /usr/local/bin/codex-native /usr/local/bin/codex
COPY src ./src
ENV PYTHONPATH=/app
EXPOSE 8000
CMD ["uv", "run", "--no-sync", "uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
