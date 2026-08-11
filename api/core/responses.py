"""Turn generated audio into an HTTP response.

One encoder rather than a block per format per server. That is not only
tidiness: the truncation warning has to ride on EVERY success path, including
the mp3 branch and the pydub-missing fallback. Four hand-written return points
is four chances to omit it, and an omitted warning is a silent truncation for
whoever hits that branch.
"""

from __future__ import annotations

import base64
import io

import numpy as np
import soundfile as sf
from fastapi import Response

from api.core.http_errors import WARNING_HEADER, warning_header_value


def encode_audio(audio: np.ndarray, sample_rate: int, response_format: str = "wav"):
    """Encode to (bytes, media_type). Falls back to WAV if pydub is absent."""
    fmt = (response_format or "wav").lower()

    if fmt in ("mp3", "opus"):
        try:
            from pydub import AudioSegment

            wav_buf = io.BytesIO()
            sf.write(wav_buf, audio, sample_rate, format="WAV")
            wav_buf.seek(0)
            mp3_buf = io.BytesIO()
            AudioSegment.from_wav(wav_buf).export(mp3_buf, format="mp3", bitrate="192k")
            return mp3_buf.getvalue(), "audio/mpeg"
        except ImportError:
            # pydub absent — fall through to WAV rather than failing the render.
            pass

    buf = io.BytesIO()
    sf.write(buf, audio, sample_rate, format="WAV")
    return buf.getvalue(), "audio/wav"


def _warning_headers(warnings: list | None) -> dict:
    value = warning_header_value(warnings or [])
    return {WARNING_HEADER: value} if value else {}


def audio_response(
    audio: np.ndarray,
    sample_rate: int,
    response_format: str = "wav",
    warnings: list | None = None,
) -> Response:
    """Raw audio bytes — the default shape, unchanged since before timestamps."""
    content, media_type = encode_audio(audio, sample_rate, response_format)
    return Response(
        content=content, media_type=media_type, headers=_warning_headers(warnings)
    )


def timestamped_response(
    audio: np.ndarray,
    sample_rate: int,
    segments: list,
    response_format: str = "wav",
    warnings: list | None = None,
) -> dict:
    """JSON envelope with base64 audio alongside segment boundaries.

    Opt-in via `timestamps: true`; without it callers keep getting raw bytes.
    The warning header rides this shape too — a warning that only appears in
    the envelope would be a silent truncation for everyone on the raw path,
    and vice versa.
    """
    content, _ = encode_audio(audio, sample_rate, response_format)
    body = {
        "audio": base64.b64encode(content).decode("ascii"),
        "sample_rate": sample_rate,
        "segments": segments,
    }
    if warnings:
        body["warnings"] = warnings
    return body
