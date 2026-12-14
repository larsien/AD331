"""Tests 3/4: SSE protocol formatting, coordinate bounds, split-tag parser."""

import io
import json
import os

import httpx
import pytest
from PIL import Image
from pydantic import ValidationError

os.environ.setdefault("MOCK_MODE", "true")

from src.main import app  # noqa: E402
from src.multimodal_engine import BoxTagParser  # noqa: E402
from src.schemas import GroundedBox  # noqa: E402


def _png_bytes(size: tuple[int, int] = (800, 600)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, "seagreen").save(buf, format="PNG")
    return buf.getvalue()


def _parse_sse(body: str) -> list[tuple[str, dict]]:
    events = []
    for block in body.replace("\r\n", "\n").split("\n\n"):
        block = block.strip("\r\n")
        if not block or block.startswith(":"):
            continue  # heartbeat comment
        event, data = None, []
        for line in block.splitlines():
            if line.startswith("event:"):
                event = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                data.append(line.split(":", 1)[1].strip())
        if event and data:
            events.append((event, json.loads("\n".join(data))))
    return events


@pytest.fixture()
def mock_env(monkeypatch):
    monkeypatch.setenv("MOCK_MODE", "true")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


async def test_health(mock_env):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    assert res.json()["mode"] == "mock"


async def test_sse_stream_format_and_box_bounds(mock_env):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/api/analyze",
            files={"image": ("photo.png", _png_bytes(), "image/png")},
            data={"query": "Highlight the cracked support beam and rate severity."},
        )
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/event-stream")

    events = _parse_sse(res.text)
    kinds = [kind for kind, _ in events]
    assert kinds[0] == "meta"
    assert events[0][1]["provider"] == "mock"
    assert events[0][1]["model"] == "mock"
    assert "text" in kinds and "box" in kinds and kinds[-1] == "done"

    text = "".join(p["delta"] for k, p in events if k == "text")
    assert "cracked" in text.lower()
    assert "<box" not in text  # tags stripped from prose

    boxes = [p for k, p in events if k == "box"]
    assert len(boxes) == 2
    for box in boxes:
        ymin, xmin, ymax, xmax = box["box_2d"]
        assert 0 <= ymin < ymax <= 1000
        assert 0 <= xmin < xmax <= 1000
        assert box["severity"] in {"LOW", "MED", "HIGH"}
        assert box["label"]

    done = events[-1][1]
    assert done["total_ms"] >= done["ttft_ms"] >= 0
    assert done["mode"] == "mock"


async def test_sse_with_mock_audio_still_streams(mock_env):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/api/analyze",
            files={
                "image": ("photo.png", _png_bytes(), "image/png"),
                "audio": ("audio.webm", b"\x1a\x45\xdf\xa3fake-webm", "audio/webm;codecs=opus"),
            },
            data={"query": "find the leak"},
        )
    events = _parse_sse(res.text)
    meta = events[0][1]
    assert events[0][0] == "meta"
    assert "mock transcription" in meta["text"]


def test_box_tag_parser_survives_arbitrary_chunk_splits():
    full = (
        "Found damage here. "
        "<box label='Cracked Beam' ymin='120' xmin='45' ymax='380' xmax='410' severity='HIGH' /> "
        "and staining. "
        '<box label="Water Leak" ymin="520" xmin="600" ymax="720" xmax="880" severity="MED" /> '
        "Done."
    )
    parser = BoxTagParser()
    text_parts, boxes = [], []
    for i in range(0, len(full), 7):  # splits inside tags, attrs, quotes
        text, found = parser.feed(full[i:i + 7])
        text_parts.append(text)
        boxes.extend(found)
    text, found = parser.flush()
    text_parts.append(text)
    boxes.extend(found)

    assert [b.label for b in boxes] == ["Cracked Beam", "Water Leak"]
    assert boxes[0].box_2d == (120, 45, 380, 410)
    assert boxes[0].severity == "HIGH"
    joined = "".join(text_parts)
    assert "<box" not in joined
    assert "Found damage here." in joined and "Done." in joined


def test_grounded_box_bounds_validation():
    GroundedBox(label="ok", box_2d=(0, 0, 1000, 1000), severity="LOW")
    with pytest.raises(ValidationError):
        GroundedBox(label="bad", box_2d=(0, 0, 1001, 500), severity="LOW")
    with pytest.raises(ValidationError):
        GroundedBox(label="bad", box_2d=(-1, 0, 500, 500), severity="LOW")
    with pytest.raises(ValidationError):
        GroundedBox(label="bad", box_2d=(500, 0, 500, 500), severity="LOW")  # ymin == ymax
    with pytest.raises(ValidationError):
        GroundedBox(label="bad", box_2d=(0, 700, 500, 700), severity="LOW")  # xmin == xmax


async def test_live_misconfig_never_falls_back_to_mock(monkeypatch):
    """Live provider selected but unconfigured -> error event, no mock content."""
    monkeypatch.setenv("MOCK_MODE", "false")
    monkeypatch.setenv("VLM_PROVIDER", "openai-compatible")
    monkeypatch.setenv("VLM_MODEL", "meta/muse-ember-1.1:free")
    monkeypatch.setenv("VLM_BASE_URL", "https://openrouter.ai/api/v1")
    monkeypatch.delenv("VLM_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        health = await client.get("/health")
        res = await client.post(
            "/api/analyze",
            files={"image": ("photo.png", _png_bytes(), "image/png")},
            data={"query": "anything"},
        )
    assert health.json()["configured"] is False
    assert health.json()["provider"] == "openai-compatible"
    events = _parse_sse(res.text)
    assert [kind for kind, _ in events] == ["error"]
    assert "not configured" in events[0][1]["message"]
    assert "Cracked Support Beam" not in res.text  # no canned mock analysis leaked


async def test_codex_blocks_untrusted_browser_origin(monkeypatch):
    monkeypatch.setenv("MOCK_MODE", "false")
    monkeypatch.setenv("VLM_PROVIDER", "codex")
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:3000")

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/api/analyze",
            headers={"Origin": "https://untrusted.example"},
            files={"image": ("photo.png", _png_bytes(), "image/png")},
        )
    assert res.status_code == 403
