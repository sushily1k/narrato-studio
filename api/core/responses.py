"""Turn generated audio into an HTTP response.

One helper rather than an encode block per format per server. That is not only
tidiness: the truncation warning has to ride on EVERY success path, including
the mp3 branch and the pydub-missing fallback. Four hand-written return points
is four chances to omit it, and an omitted warning is a silent truncation for
whoever hits that branch.
"""

from __future__ import annotations

import io

import numpy as np
import soundfile as sf
from fastapi import Response

from api.core.http_errors import WARNING_HEADER, warning_header_value


def audio_response(
    audio: np.ndarray,
    sample_rate: int,
    response_format: str = "wav",
    warnings: list | None = None,
) -> Response:
    """Encode `audio` and attach any non-fatal warnings as a header."""
    headers = {}
    value = warning_header_value(warnings or [])
    if value:
        headers[WARNING_HEADER] = value

    fmt = (response_format or "wav").lower()

    if fmt in ("mp3", "opus"):
        try:
            from pydub import AudioSegment

            wav_buf = io.BytesIO()
            sf.write(wav_buf, audio, sample_rate, format="WAV")
            wav_buf.seek(0)
            mp3_buf = io.BytesIO()
            AudioSegment.from_wav(wav_buf).export(mp3_buf, format="mp3", bitrate="192k")
            return Response(
                content=mp3_buf.getvalue(), media_type="audio/mpeg", headers=headers
            )
        except ImportError:
            # pydub absent — fall through to WAV rather than failing the render.
            pass

    buf = io.BytesIO()
    sf.write(buf, audio, sample_rate, format="WAV")
    return Response(content=buf.getvalue(), media_type="audio/wav", headers=headers)
