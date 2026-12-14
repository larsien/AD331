"""Media pre-processing: Pillow image optimization and audio payload prep.

Audit-driven fixes live here:
- EXIF transpose + RGB conversion + longest-edge downsampling BEFORE base64
  encoding (bounds memory; see ai_prompt_log.md, Hardening 4).
- Audio filename/mime derived from the real content type, so browser
  ``audio/webm;codecs=opus`` is uploaded as ``audio.webm``, never ``audio.wav``
  (see ai_prompt_log.md, Bug 3).
"""

import base64
import io
from dataclasses import dataclass

from PIL import Image, ImageOps

MAX_EDGE = 2048
ALLOWED_FORMATS = {"PNG", "JPEG", "WEBP"}


@dataclass(frozen=True)
class ProcessedImage:
    base64_jpeg: str
    width: int
    height: int
    resized: bool


@dataclass(frozen=True)
class AudioUpload:
    filename: str
    data: bytes
    mime: str


def process_image(data: bytes, max_edge: int = MAX_EDGE) -> ProcessedImage:
    """Decode, EXIF-transpose, convert to RGB, downsample, JPEG+base64 encode."""
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception as exc:  # unreadable bytes are a client error, not a 500
        raise ValueError(f"could not decode image: {exc}") from exc
    if img.format not in ALLOWED_FORMATS:
        raise ValueError(f"unsupported image format: {img.format!r} (expected PNG/JPEG/WEBP)")

    img = ImageOps.exif_transpose(img).convert("RGB")
    resized = max(img.size) > max_edge
    if resized:
        img.thumbnail((max_edge, max_edge), Image.LANCZOS)

    out = io.BytesIO()
    img.save(out, format="JPEG", quality=85, optimize=True)
    return ProcessedImage(
        base64_jpeg=base64.b64encode(out.getvalue()).decode("ascii"),
        width=img.width,
        height=img.height,
        resized=resized,
    )


_MIME_TO_EXT = {
    "audio/webm": "webm",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/wave": "wav",
    "audio/mpeg": "mp3",
    "audio/mp3": "mp3",
    "audio/mp4": "m4a",
    "audio/x-m4a": "m4a",
    "audio/ogg": "ogg",
    "audio/opus": "ogg",
    "audio/flac": "flac",
}
_EXT_TO_MIME = {
    "webm": "audio/webm",
    "wav": "audio/wav",
    "mp3": "audio/mpeg",
    "m4a": "audio/mp4",
    "ogg": "audio/ogg",
    "opus": "audio/ogg",
    "flac": "audio/flac",
}


def prepare_audio_upload(
    data: bytes, content_type: str | None, filename: str | None
) -> AudioUpload:
    """Build a Whisper-ready (filename, bytes, mime) triple.

    The extension comes from the *actual* content type first (MediaRecorder
    sends ``audio/webm;codecs=opus``), then the original filename suffix,
    defaulting to ``audio.webm`` — never blindly ``audio.wav``.
    """
    ctype = (content_type or "").split(";")[0].strip().lower()
    ext = _MIME_TO_EXT.get(ctype)
    if ext is None and filename and "." in filename:
        suffix = filename.rsplit(".", 1)[-1].lower()
        if suffix in _EXT_TO_MIME:
            ext = suffix
    if ext is None:
        ext = "webm"
    mime = ctype if ctype in _MIME_TO_EXT else _EXT_TO_MIME.get(ext, "audio/webm")
    return AudioUpload(filename=f"audio.{ext}", data=data, mime=mime)
