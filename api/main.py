#!/usr/bin/env python3
"""
Narrato API Server

Exposes:
  - POST /v1/audio/speech   — OpenAI-compatible TTS (for OpenClaw / any OpenAI TTS client)
  - /v2/*                   — Narrato audiobook pipeline endpoints
  - GET  /health            — liveness check

Usage:
    python -m api.main
    # or via Docker Compose: docker compose up
"""

import io
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from api.core import tts as tts_core
from api.core.auth import User, get_current_user
from api.core.http_errors import ERROR_HEADER, as_http_exception
from api.core.responses import audio_response, timestamped_response

os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")

# ── Device detection ──────────────────────────────────────────────────────────
if torch.cuda.is_available():
    DEVICE = "cuda"
elif torch.backends.mps.is_available():
    DEVICE = "mps"
else:
    DEVICE = "cpu"

# ── Server state (populated at startup) ──────────────────────────────────────
MODEL = None

# ── Chunking, voice resolution and synthesis live in api/core/tts.py ─────────
# Re-exported so existing importers keep working.
split_into_chunks = tts_core.split_into_chunks
resolve_voice_path = tts_core.resolve_voice_path
ensure_wav = tts_core.ensure_wav

# What the loaded checkpoint honours; set at startup alongside MODEL.
CAPABILITIES: tts_core.ModelCapabilities | None = None
MODEL_VERSION: str = "unknown"


def generate_audio(text: str, voice_name: str, voices_dir: Path, default_voice: str,
                   seed: int | None = None,
                   inter_chunk_silence: float | None = None,
                   warnings_out: list | None = None,
                   segments_out: list | None = None,
                   max_chars: int | None = None) -> np.ndarray:
    return tts_core.generate_audio(
        MODEL, text, voice_name, voices_dir, default_voice, DEVICE,
        capabilities=CAPABILITIES,
        allow_voice_fallback=settings.voice_fallback,
        seed=seed,
        inter_chunk_silence=inter_chunk_silence,
        warnings_out=warnings_out,
        segments_out=segments_out,
        **({"max_chars": max_chars} if max_chars is not None else {}),
    )


# ── FastAPI app ───────────────────────────────────────────────────────────────
from api.core.settings import settings  # noqa: E402

app = FastAPI(
    title="Narrato API",
    description="Narrato — voice-cloning audiobook studio API",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    # Local single-user service: only browser pages served from this machine
    # may call it. Non-browser clients (curl, storypipe, Docker) are unaffected.
    allow_origins=[
        "http://127.0.0.1:8765",
        "http://localhost:8765",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve generated audio files
output_dir = settings.output_dir
output_dir.mkdir(parents=True, exist_ok=True)
app.mount("/files", StaticFiles(directory=str(output_dir)), name="files")


@app.on_event("startup")
async def startup_event():
    global MODEL, CAPABILITIES, MODEL_VERSION
    from api.v2.router import set_server_state, register_model

    # Wire voices_dir immediately so list/upload/delete work before model loads
    set_server_state(None, settings.voices_dir, DEVICE)

    from chatterbox.tts_turbo import ChatterboxTurboTTS
    print(f"[narrato] Loading Chatterbox Turbo on {DEVICE}…", flush=True)
    MODEL = ChatterboxTurboTTS.from_pretrained(DEVICE)
    CAPABILITIES = tts_core.detect_capabilities(MODEL)
    MODEL_VERSION = tts_core.model_fingerprint(MODEL)
    print(
        f"[narrato] Turbo ready (emotion={'yes' if CAPABILITIES.emotion else 'no'}, "
        f"cfg={'yes' if CAPABILITIES.cfg else 'no'}, version={MODEL_VERSION}). "
        f"Voices dir: {settings.voices_dir.resolve()}",
        flush=True,
    )

    set_server_state(MODEL, settings.voices_dir, DEVICE)
    register_model("turbo", MODEL)

    voices = list(settings.voices_dir.glob("*")) if settings.voices_dir.exists() else []
    if voices:
        print(f"[narrato] Available voices: {[v.stem for v in voices]}", flush=True)
    else:
        print(f"[narrato] WARNING: No voices found in {settings.voices_dir.resolve()}", flush=True)

    # Standard + Multilingual can be preloaded in a background thread, but on
    # 32 GB Apple Silicon preloading all three models overcommits shared RAM and
    # forces heavy swapping that starves the GPU. By default we load them ON
    # DEMAND (first use auto-loads via _get_model_for_id), keeping RAM free for
    # Turbo. Set NARRATO_PRELOAD_ALL_MODELS=1 to preload eagerly.
    import asyncio, concurrent.futures
    _executor = concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix="model-loader")

    async def _load_extra_models():
        loop = asyncio.get_event_loop()
        from api.v2.router import _check_model_downloaded

        if _check_model_downloaded("standard"):
            print("[narrato] Loading Chatterbox standard model…", flush=True)
            try:
                from chatterbox.tts import ChatterboxTTS
                std = await loop.run_in_executor(_executor, ChatterboxTTS.from_pretrained, DEVICE)
                register_model("standard", std)
                print("[narrato] Standard model ready.", flush=True)
            except Exception as e:
                print(f"[narrato] Standard model load failed: {e}", flush=True)

        if _check_model_downloaded("multilingual"):
            print("[narrato] Loading Chatterbox Multilingual model…", flush=True)
            try:
                from chatterbox.mtl_tts import ChatterboxMultilingualTTS
                mtl = await loop.run_in_executor(_executor, ChatterboxMultilingualTTS.from_pretrained, DEVICE)
                register_model("multilingual", mtl)
                print("[narrato] Multilingual model ready (23 languages).", flush=True)
            except Exception as e:
                print(f"[narrato] Multilingual model load failed: {e}", flush=True)

    if os.environ.get("NARRATO_PRELOAD_ALL_MODELS") == "1":
        asyncio.create_task(_load_extra_models())
    else:
        print(
            "[narrato] Standard/Multilingual will load on first use "
            "(set NARRATO_PRELOAD_ALL_MODELS=1 to preload all three).",
            flush=True,
        )


# ── Mount v2 router ───────────────────────────────────────────────────────────
from api.v2.router import router as v2_router  # noqa: E402  # type: ignore[import]
app.include_router(v2_router)

from api.v2.translate import router as translate_router  # noqa: E402
app.include_router(translate_router)


# ── OpenAI-compatible v1 endpoint (for OpenClaw etc.) ────────────────────────
class TTSRequest(BaseModel):
    model: str = "narrato"
    input: str
    voice: str = "default"
    response_format: str = "wav"
    speed: float = 1.0
    instructions: str | None = None
    # Same (input, voice, seed) on the same machine and build reproduces the
    # audio, so a re-render shows intended changes rather than TTS drift.
    seed: int | None = None
    # Inter-chunk gap in seconds. Override, including to 0.0, when your own
    # gap logic is punctuation-aware and a flat server-side pause wherever the
    # packer breaks would throw it away. Omit for the server default (0.35).
    inter_chunk_silence: float | None = None
    # Return segment boundaries alongside the audio. Opt-in: without it the
    # response is raw audio bytes exactly as before.
    timestamps: bool = False
    # Prosodic window. Larger = more sentences sharing one pitch contour, at
    # the cost of coarser caption anchors. Capped server-side; see /health.
    chunk_max_chars: int | None = None


@app.get("/v1/models")
async def list_models():
    return {
        "object": "list",
        "data": [
            {"id": "narrato", "object": "model", "created": 1700000000, "owned_by": "local"},
        ],
    }


@app.get("/v1/voices")
async def list_voices_v1():
    """Installed voices, for preflight validation before committing a render.

    Mirrors /v2/voices with the duration and sample-rate fields that make it
    usable as a preflight check — a prompt shorter than MIN_VOICE_SECONDS fails
    inside prepare_conditionals once synthesis has already started.
    """
    return {"voices": tts_core.list_voices(settings.voices_dir)}


@app.post("/v1/audio/speech")
async def text_to_speech(request: TTSRequest, user: User = Depends(get_current_user)):
    if not request.input or not request.input.strip():
        raise HTTPException(
            status_code=400,
            detail="'input' text is required.",
            headers={ERROR_HEADER: "empty_input"},
        )

    print(
        f"[narrato] TTS request: voice={request.voice!r} "
        f"format={request.response_format} len={len(request.input)}",
        flush=True,
    )

    warnings: list = []
    segments: list = [] if request.timestamps else None
    try:
        audio = generate_audio(
            request.input.strip(),
            request.voice,
            settings.voices_dir,
            settings.default_voice,
            seed=request.seed,
            inter_chunk_silence=request.inter_chunk_silence,
            warnings_out=warnings,
            segments_out=segments,
            max_chars=request.chunk_max_chars,
        )
    except Exception as exc:
        raise as_http_exception(exc) from exc

    if request.timestamps:
        return timestamped_response(
            audio, MODEL.sr, segments, request.response_format, warnings
        )
    return audio_response(audio, MODEL.sr, request.response_format, warnings)


@app.post("/v1/admin/reset")
async def admin_reset(user: User = Depends(get_current_user)):
    """Free the model in-process and reload it, without a process restart.

    Releases every reference: this module's MODEL, the v2 router's _MODEL, and
    its _LOADED_MODELS registry. Missing any one of them leaves the old model
    alive and reclaims nothing. Standard/Multilingual are dropped too — they
    reload on demand — since holding them defeats the point of the reset.
    """
    global MODEL, CAPABILITIES, MODEL_VERSION

    def release():
        global MODEL
        from api.v2 import router as v2

        MODEL = None
        v2.set_server_state(None, settings.voices_dir, DEVICE)
        v2._MODEL = None
        v2._LOADED_MODELS.clear()

    holder: dict = {}

    def reload():
        from chatterbox.tts_turbo import ChatterboxTurboTTS

        holder["model"] = ChatterboxTurboTTS.from_pretrained(DEVICE)
        return holder["model"]

    try:
        report = tts_core.reset_model(DEVICE, release, reload)
    except Exception as exc:
        raise as_http_exception(exc) from exc

    from api.v2.router import register_model, set_server_state

    MODEL = holder["model"]
    CAPABILITIES = tts_core.detect_capabilities(MODEL)
    MODEL_VERSION = report["model_version"]
    set_server_state(MODEL, settings.voices_dir, DEVICE)
    register_model("turbo", MODEL)

    print(f"[narrato] Reset complete: {report}", flush=True)
    return report


@app.get("/health")
async def health():
    return tts_core.health_payload(
        MODEL, DEVICE, settings.voices_dir, MODEL_VERSION,
        extra={
            "app": "narrato",
            "version": "2.0.0",
            "voice_fallback": settings.voice_fallback,
        },
    )


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    uvicorn.run(
        "api.main:app",
        host=settings.host,
        port=settings.port,
        log_level="warning",
        reload=False,
    )
