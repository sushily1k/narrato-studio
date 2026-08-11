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


def as_http_exception(exc: Exception) -> HTTPException:
    if isinstance(exc, tts_core.VoiceNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))

    if isinstance(exc, tts_core.ModelNotReadyError):
        return HTTPException(
            status_code=503,
            detail=str(exc),
            headers={"Retry-After": "10"},
        )

    if isinstance(exc, tts_core.BackendExhaustedError):
        return HTTPException(
            status_code=503,
            detail=str(exc),
            headers={"Retry-After": "5"},
        )

    if isinstance(exc, tts_core.InvalidInputError):
        return HTTPException(status_code=422, detail=str(exc))

    # A RuntimeError that never got classified can still be an allocator
    # failure raised outside the generate loop — check before defaulting to 500.
    if tts_core.is_backend_exhaustion(exc):
        return HTTPException(
            status_code=503,
            detail=f"Backend unavailable: {exc}",
            headers={"Retry-After": "5"},
        )

    return HTTPException(status_code=500, detail=f"Generation failed: {exc}")
