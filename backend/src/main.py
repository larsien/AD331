"""FastAPI app: multimodal ingest + SSE streaming of text/box events.

Protocol (text/event-stream):
  event: meta  data: {"type":"transcription","text":…,"audio_ms":…,"mode":…}
  event: text  data: {"type":"text","delta":…}
  event: box   data: {"type":"box","label":…,"box_2d":[ymin,xmin,ymax,xmax],"severity":…}
  event: done  data: {"type":"done","audio_ms":…,"ttft_ms":…,"total_ms":…,"mode":…}
  event: error data: {"type":"error","message":…}
"""

import asyncio
import json
import os
import time
from collections.abc import AsyncIterator
from contextlib import aclosing

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sse_starlette.sse import EventSourceResponse

from src.media_processor import process_image
from src.multimodal_engine import (
    DEFAULT_QUERY,
    BoxTagParser,
    is_mock,
    provider_label,
    stt_is_mock,
    stream_live,
    stream_mock,
    transcribe_audio,
    vlm_config_error,
    vlm_model,
)
from src.schemas import DonePayload, ErrorPayload, TextPayload, TranscriptionPayload

load_dotenv()

app = FastAPI(title="Multimodal Grounding API", version="0.1.0")


def _cors_origins() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
    return [o.strip() for o in raw.split(",") if o.strip()] or ["http://localhost:3000"]


app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _mode() -> str:
    return "mock" if is_mock() else "live"


def _model_label() -> str:
    if is_mock():
        return "mock"
    return vlm_model() or ("CLI default" if provider_label() == "codex" else "unconfigured")


def _sse(event: str, payload) -> dict:
    data = payload.model_dump() if hasattr(payload, "model_dump") else payload
    return {"event": event, "data": json.dumps(data)}


@app.get("/health")
async def health() -> dict:
    return {
        "status": "ok",
        "mode": _mode(),
        "provider": provider_label(),
        "model": _model_label(),
        "configured": vlm_config_error() is None,
    }


@app.post("/api/analyze")
async def analyze(
    request: Request,
    image: UploadFile = File(...),
    audio: UploadFile | None = File(default=None),
    query: str = Form(default=""),
):
    origin = request.headers.get("origin")
    if provider_label() == "codex" and origin and origin not in _cors_origins():
        raise HTTPException(status_code=403, detail="Origin not allowed for Codex inference")

    async def generate() -> AsyncIterator[dict]:
        started = time.perf_counter()
        audio_ms = 0
        ttft_ms = 0
        try:
            mock = is_mock()
            config_error = vlm_config_error()
            if config_error is not None:
                yield _sse("error", ErrorPayload(message=f"configuration error: {config_error}"))
                return
            image_bytes = await image.read()
            # Pillow is CPU-bound: keep it off the event loop.
            processed = await asyncio.to_thread(process_image, image_bytes)

            transcript = query.strip()
            if audio is not None:
                audio_bytes = await audio.read()
                if audio_bytes:
                    t0 = time.perf_counter()
                    transcript = await transcribe_audio(
                        audio_bytes,
                        audio.content_type,
                        audio.filename,
                        fallback_query=query,
                        mock=stt_is_mock(),
                    )
                    audio_ms = int((time.perf_counter() - t0) * 1000)

            effective_query = transcript.strip() or DEFAULT_QUERY
            yield _sse(
                "meta",
                TranscriptionPayload(
                    text=effective_query,
                    audio_ms=audio_ms,
                    mode=_mode(),
                    provider=provider_label(),
                    model=_model_label(),
                ),
            )

            parser = BoxTagParser()
            stream = (
                stream_mock(effective_query)
                if mock
                else stream_live(processed.base64_jpeg, effective_query)
            )
            async with aclosing(stream):
                async for chunk in stream:
                    text, boxes = parser.feed(chunk)
                    if text:
                        if ttft_ms == 0:
                            ttft_ms = int((time.perf_counter() - started) * 1000)
                        yield _sse("text", TextPayload(delta=text))
                    for box in boxes:
                        yield _sse("box", {"type": "box", **box.to_payload()})
            text, boxes = parser.flush()
            if text:
                if ttft_ms == 0:
                    ttft_ms = int((time.perf_counter() - started) * 1000)
                yield _sse("text", TextPayload(delta=text))
            for box in boxes:
                yield _sse("box", {"type": "box", **box.to_payload()})

            yield _sse(
                "done",
                DonePayload(
                    audio_ms=audio_ms,
                    ttft_ms=ttft_ms,
                    total_ms=int((time.perf_counter() - started) * 1000),
                    mode=_mode(),
                    provider=provider_label(),
                    model=_model_label(),
                ),
            )
        except ValueError as exc:
            yield _sse("error", ErrorPayload(message=f"invalid media: {exc}"))
        except Exception as exc:  # surface provider/network failures as SSE, not a hung stream
            yield _sse("error", ErrorPayload(message=str(exc)))

    return EventSourceResponse(generate())
