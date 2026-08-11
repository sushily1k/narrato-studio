"""Translate TTS core errors into HTTP status codes.

Shared so both entry points answer identically. The taxonomy exists because
everything used to arrive as RuntimeError and get mapped to 422 — which told a
client that an out-of-memory wedge was a malformed-input problem, i.e. that
retrying would never help when in fact retrying after a reset was the only
thing that would.

    503  model wedged, out of memory, or still loading  -> retry after reset
    422  genuinely invalid input                        -> do not retry
    404  named voice does not exist                     -> fix the request
    500  anything unclassified                          -> a real bug
"""

from __future__ import annotations

from fastapi import HTTPException

from api.core import tts as tts_core


# Machine-readable error marker on every error this server originates.
#
# Requested by the storypipe client, for a concrete reason: their port-collision
# guard treats any 404 on /v1/audio/speech as "a different service is listening
# on this port" (it once was). Our voice-404 tripped it and reported the wrong
# cause. The presence of this header distinguishes "Narrato said no" from "you
# reached something that is not Narrato", without anyone matching on prose.
#
# A header rather than a structured `detail` body, so existing clients reading
# `detail` as a string keep working.
ERROR_HEADER = "X-Narrato-Error"

# Non-fatal conditions on a 200. Exists as a header rather than only as a field
# in the timestamps envelope, because a plain WAV response has no envelope to
# put it in — and a truncation you can only learn about by opting into
# timestamps is a silent truncation for everyone who does not.
WARNING_HEADER = "X-Narrato-Warning"


def warning_header_value(warnings: list) -> str | None:
    """Render warnings compactly for a response header.

    `chunk_near_ceiling;index=3;seconds=33.10` — parseable without JSON, and
    the richer per-chunk detail (including the offending text) still travels in
    the timestamps envelope when the caller asked for one.
    """
    if not warnings:
        return None
    parts = []
    for w in warnings:
        fields = [str(w.get("code", "warning"))]
        for key in ("index", "seconds", "pressure"):
            if key in w:
                fields.append(f"{key}={w[key]}")
        parts.append(";".join(fields))
    return ", ".join(parts)


def _http(status: int, detail: str, code: str, retry_after: str | None = None) -> HTTPException:
    headers = {ERROR_HEADER: code}
    if retry_after is not None:
        headers["Retry-After"] = retry_after
    return HTTPException(status_code=status, detail=detail, headers=headers)


def as_http_exception(exc: Exception) -> HTTPException:
    if isinstance(exc, tts_core.VoiceNotFoundError):
        return _http(404, str(exc), "voice_not_found")

    if isinstance(exc, tts_core.ChunkTruncatedError):
        return _http(422, str(exc), "chunk_truncated")

    if isinstance(exc, tts_core.ModelNotReadyError):
        return _http(503, str(exc), "model_not_ready", retry_after="10")

    if isinstance(exc, tts_core.BackendExhaustedError):
        return _http(503, str(exc), "backend_exhausted", retry_after="5")

    if isinstance(exc, tts_core.InvalidInputError):
        return _http(422, str(exc), "invalid_input")

    # A RuntimeError that never got classified can still be an allocator
    # failure raised outside the generate loop — check before defaulting to 500.
    if tts_core.is_backend_exhaustion(exc):
        return _http(503, f"Backend unavailable: {exc}", "backend_exhausted", retry_after="5")

    return _http(500, f"Generation failed: {exc}", "internal_error")
