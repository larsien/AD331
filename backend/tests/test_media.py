"""Test 1/2: image downsampling, EXIF orientation, WebM audio payload prep."""

import base64
import io

from PIL import Image

from src.media_processor import prepare_audio_upload, process_image


def _jpeg_bytes(size: tuple[int, int], color: str = "steelblue") -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def test_downsizes_4000x3000_to_2048_longest_edge_rgb():
    processed = process_image(_jpeg_bytes((4000, 3000)))
    assert processed.resized is True
    assert processed.width == 2048
    assert processed.height == 1536  # aspect ratio preserved
    decoded = Image.open(io.BytesIO(base64.b64decode(processed.base64_jpeg)))
    assert decoded.mode == "RGB"
    assert decoded.size == (2048, 1536)


def test_small_image_not_resized():
    processed = process_image(_jpeg_bytes((640, 480)))
    assert processed.resized is False
    assert (processed.width, processed.height) == (640, 480)


def test_exif_orientation_is_applied():
    img = Image.new("RGB", (200, 100), "navy")
    exif = img.getexif()
    exif[274] = 6  # Orientation: rotate 90° CW
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90, exif=exif)
    processed = process_image(buf.getvalue())
    assert (processed.width, processed.height) == (100, 200)


def test_rejects_unsupported_format():
    buf = io.BytesIO()
    Image.new("RGB", (10, 10)).save(buf, format="GIF")
    try:
        process_image(buf.getvalue())
    except ValueError as exc:
        assert "unsupported" in str(exc)
    else:
        raise AssertionError("GIF input must be rejected")


def test_webm_audio_from_mediarecorder_gets_webm_filename():
    upload = prepare_audio_upload(b"\x1a\x45\xdf\xa3fake", "audio/webm;codecs=opus", "audio.wav")
    assert upload.filename == "audio.webm"
    assert upload.mime == "audio/webm"


def test_wav_and_mp3_uploads_keep_extensions():
    assert prepare_audio_upload(b"x", "audio/wav", "a.wav").filename == "audio.wav"
    assert prepare_audio_upload(b"x", "audio/mpeg", "a.mp3").filename == "audio.mp3"
    assert prepare_audio_upload(b"x", None, "a.m4a").filename == "audio.m4a"
    assert prepare_audio_upload(b"x", None, None).filename == "audio.webm"
