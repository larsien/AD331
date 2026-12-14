"""Multimodal engine: VLM prompting, chunk-safe <box> parsing, Whisper, mock.

The streaming parser is the fix for ai_prompt_log.md Bug 2: LLM token
chunks split at arbitrary boundaries, so ``<box … />`` tags are extracted
from an accumulating buffer and partial trailing fragments are held until
their closing ``>`` arrives in a later chunk.
"""

import asyncio
import io
import os
import re
import threading
from collections.abc import AsyncIterator
from contextlib import aclosing

from openai import AsyncOpenAI

from src.codex_vision import config_error as codex_config_error, stream_codex
from src.media_processor import prepare_audio_upload
from src.schemas import GroundedBox

BOX_RE = re.compile(r"<box\s+([^>]*?)\s*/>", re.DOTALL)
_ATTR_RE = re.compile(r"""(\w+)\s*=\s*(?:'([^']*)'|"([^"]*)")""")

DEFAULT_QUERY = "Highlight the key regions of interest and rate their severity."


def vlm_provider() -> str:
    return os.getenv("VLM_PROVIDER", "").strip().lower()


def stt_provider() -> str:
    return os.getenv("STT_PROVIDER", "").strip().lower()


def is_mock() -> bool:
    """Mock ONLY when explicitly selected — never as a silent fallback."""
    if os.getenv("MOCK_MODE", "").strip().lower() in {"true", "1", "yes"}:
        return True
    return vlm_provider() == "mock"


def stt_is_mock() -> bool:
    if os.getenv("MOCK_MODE", "").strip().lower() in {"true", "1", "yes"}:
        return True
    return stt_provider() == "mock"


def provider_label() -> str:
    if is_mock():
        return "mock"
    return vlm_provider() or "openai"


def vlm_model() -> str:
    model = os.getenv("VLM_MODEL", "").strip()
    if model:
        return model
    return "qwen2.5vl:7b" if vlm_provider() == "ollama" else ""


def stt_model() -> str:
    if stt_provider() == "openai":
        return os.getenv("STT_MODEL", "").strip() or os.getenv("WHISPER_MODEL", "whisper-1").strip()
    return os.getenv("STT_MODEL", "").strip() or "base"


def _env_first(*names: str) -> str:
    for name in names:
        value = os.getenv(name, "").strip()
        if value:
            return value
    return ""


def vlm_config_error() -> str | None:
    """Return a human-readable misconfiguration, or None when live is usable."""
    if is_mock():
        return None
    if vlm_provider() == "codex":
        return codex_config_error()
    if not vlm_model():
        return "VLM_MODEL is not configured; set it explicitly (refusing to fall back to mock)"
    provider = provider_label()
    if provider == "ollama":
        return None  # local server needs no key
    if provider == "openai-compatible" and not os.getenv("VLM_BASE_URL", "").strip():
        return "VLM_BASE_URL is required for the openai-compatible provider"
    if not _env_first("VLM_API_KEY", "OPENAI_API_KEY"):
        return "VLM_API_KEY is not configured; refusing to fall back to mock inference"
    return None


def make_vlm_client() -> AsyncOpenAI:
    provider = provider_label()
    api_key = _env_first("VLM_API_KEY", "OPENAI_API_KEY") or "ollama"
    base_url = os.getenv("VLM_BASE_URL", "").strip() or (
        "http://127.0.0.1:11434/v1" if provider == "ollama" else None
    )
    return AsyncOpenAI(api_key=api_key, base_url=base_url or None)


def build_vlm_prompt(query: str) -> str:
    return (
        "You are a visual inspection assistant. Answer the user's query about "
        "the attached image.\n\n"
        f"User query: {query}\n\n"
        "Write a concise markdown explanation. For EACH key entity you "
        "identify, emit exactly one tag on its own line, in this strict form:\n"
        "<box label=\"short label\" ymin=\"0\" xmin=\"0\" ymax=\"0\" xmax=\"0\" "
        "severity=\"LOW|MED|HIGH\" />\n"
        "Rules:\n"
        "- Coordinates are integers normalized to [0, 1000], ordered "
        "ymin, xmin, ymax, xmax (ymin is distance from the top, xmin from "
        "the left, both relative to image height/width respectively).\n"
        "- severity is LOW, MED, or HIGH.\n"
        "- Put coordinates ONLY inside <box> tags, never in prose.\n"
        "- If nothing matches, explain that and emit no box tags."
    )


def _parse_box_attrs(raw_attrs: str) -> GroundedBox | None:
    attrs: dict[str, str] = {}
    for name, single, double in _ATTR_RE.findall(raw_attrs):
        attrs[name.lower()] = single if single != "" else double
    severity_raw = (attrs.get("severity") or "LOW").strip().upper()
    severity = severity_raw if severity_raw in {"LOW", "MED", "HIGH"} else "LOW"
    try:
        return GroundedBox(
            label=attrs.get("label", "").strip(),
            box_2d=(
                int(attrs["ymin"]),
                int(attrs["xmin"]),
                int(attrs["ymax"]),
                int(attrs["xmax"]),
            ),
            severity=severity,
        )
    except (KeyError, ValueError):
        return None  # malformed/out-of-bounds boxes are dropped, never streamed


class BoxTagParser:
    """Incremental parser: feed token chunks, get (clean_text, boxes)."""

    def __init__(self) -> None:
        self._buffer = ""

    def _extract(self, text: str) -> tuple[str, list[GroundedBox]]:
        boxes = []
        for match in BOX_RE.finditer(text):
            box = _parse_box_attrs(match.group(1))
            if box is not None:
                boxes.append(box)
        return BOX_RE.sub("", text), boxes

    def feed(self, chunk: str) -> tuple[str, list[GroundedBox]]:
        self._buffer += chunk
        text, boxes = self._extract(self._buffer)
        lt, gt = text.rfind("<"), text.rfind(">")
        if lt > gt:
            # trailing "<bo…" fragment: hold until a later chunk closes it
            self._buffer, text = text[lt:], text[:lt]
        else:
            self._buffer = ""
        return text, boxes

    def flush(self) -> tuple[str, list[GroundedBox]]:
        text, boxes = self._extract(self._buffer)
        self._buffer = ""
        return text, boxes


_MOCK_TEMPLATE = (
    "## Inspection analysis\n\n"
    "Query received: \"{query}\"\n\n"
    "I inspected the image and found two regions matching your request.\n\n"
    "1. **Cracked support beam (upper left).** A diagonal fracture runs along "
    "the beam's edge. The crack pattern suggests load-path damage rather than "
    "surface crazing, so I rate this **HIGH** severity — schedule structural "
    "review before returning the asset to service.\n"
    "<box label=\"Cracked Support Beam\" ymin=\"120\" xmin=\"45\" ymax=\"380\" xmax=\"410\" severity=\"HIGH\" />\n\n"
    "2. **Water leakage marks (near conduit).** Brown staining and drip tracks "
    "surround the conduit run, consistent with slow seepage rather than a "
    "single spill. Severity **MED** — dry, re-inspect in 48h, and trace the "
    "source joint above the stain.\n"
    "<box label=\"Water Leakage Marks\" ymin=\"520\" xmin=\"600\" ymax=\"720\" xmax=\"880\" severity=\"MED\" />\n\n"
    "Overall structural severity: **HIGH**, driven by the cracked beam. "
    "Recommend immediate shoring assessment and a follow-up moisture reading "
    "at the conduit."
)


async def stream_mock(query: str) -> AsyncIterator[str]:
    """Deterministic canned analysis; one box tag is split across chunks."""
    full = _MOCK_TEMPLATE.format(query=query or DEFAULT_QUERY)
    # split inside the first <box … /> tag to prove buffer-safety end-to-end
    cut = full.index("<box") + 14
    chunks = [full[:cut], full[cut:cut + 38], full[cut + 38:]]
    # re-chunk the tail into smaller pieces so streaming is visible
    tail = chunks.pop()
    chunks.extend(tail[i:i + 24] for i in range(0, len(tail), 24))
    for chunk in chunks:
        await asyncio.sleep(0.02)
        yield chunk


async def stream_live(image_b64: str, query: str) -> AsyncIterator[str]:
    """Stream vision deltas from the configured provider."""
    prompt = build_vlm_prompt(query)
    image_url = f"data:image/jpeg;base64,{image_b64}"
    if vlm_provider() == "codex":
        async with aclosing(stream_codex(image_url, prompt, vlm_model())) as stream:
            async for delta in stream:
                yield delta
        return

    stream = await make_vlm_client().chat.completions.create(
        model=vlm_model(),
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": image_url,
                            "detail": "high",
                        },
                    },
                ],
            }
        ],
        stream=True,
        # Ember (reasoning model) burns much of the budget thinking before any
        # content: at 900 tokens it finishes with finish_reason=length and empty
        # content; 3000 lets it complete (verified live, box error <=3/1000).
        max_tokens=3000,
    )
    async for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta


_whisper_lock = threading.Lock()
_whisper_model_obj = None
_whisper_model_name = ""


def _decode_audio_pcm(data: bytes):
    # Mirrors faster-whisper's decode_audio but without the metadata_errors
    # kwarg, which PyAV 19 removed (faster-whisper 1.2.1 still passes it).
    import av
    import numpy as np

    resampler = av.audio.resampler.AudioResampler(format="s16", layout="mono", rate=16000)
    chunks = []
    with av.open(io.BytesIO(data), mode="r") as container:
        for frame in container.decode(audio=0):
            try:
                resampled = resampler.resample(frame)
            except Exception:
                continue
            for out_frame in resampled or []:
                chunks.append(out_frame.to_ndarray().reshape(-1))
    if not chunks:
        raise ValueError("no audio frames could be decoded from the upload")
    return np.concatenate(chunks).astype(np.float32) / 32768.0


def _transcribe_local_sync(data: bytes, model_name: str) -> str:
    """Blocking local faster-whisper inference (run via asyncio.to_thread)."""
    global _whisper_model_obj, _whisper_model_name
    with _whisper_lock:
        if _whisper_model_obj is None or _whisper_model_name != model_name:
            from faster_whisper import WhisperModel

            _whisper_model_obj = WhisperModel(model_name, device="cpu", compute_type="int8")
            _whisper_model_name = model_name
        model = _whisper_model_obj
    audio = _decode_audio_pcm(data)
    segments, _info = model.transcribe(audio, beam_size=1, vad_filter=True)
    return " ".join(seg.text.strip() for seg in segments).strip()


async def transcribe_audio(
    data: bytes,
    content_type: str | None,
    filename: str | None,
    fallback_query: str = "",
    mock: bool = False,
) -> str:
    """Transcribe via the configured STT provider (default: local faster-whisper)."""
    if mock or stt_is_mock():
        intent = fallback_query.strip() or DEFAULT_QUERY
        return (
            "[mock transcription — set STT_PROVIDER=faster-whisper (default) "
            f"or STT_PROVIDER=openai for real transcription] {intent}"
        )
    provider = stt_provider() or "faster-whisper"
    if provider == "openai":
        api_key = _env_first("STT_API_KEY", "OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("STT_API_KEY is not configured for STT_PROVIDER=openai")
        client = AsyncOpenAI(
            api_key=api_key, base_url=os.getenv("STT_BASE_URL", "").strip() or None
        )
        upload = prepare_audio_upload(data, content_type, filename)
        result = await client.audio.transcriptions.create(
            model=stt_model(),
            file=(upload.filename, io.BytesIO(upload.data), upload.mime),
            response_format="text",
        )
        return str(result).strip() or fallback_query.strip() or DEFAULT_QUERY
    # Local faster-whisper: PyAV decoding handles browser WebM/Opus natively.
    text = await asyncio.to_thread(_transcribe_local_sync, data, stt_model())
    return text or fallback_query.strip() or DEFAULT_QUERY
