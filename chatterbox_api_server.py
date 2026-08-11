#!/usr/bin/env python3
"""
Chatterbox TTS — OpenAI-compatible API Server

Exposes POST /v1/audio/speech so any client that supports the OpenAI TTS API
(OpenClaw, Open WebUI, etc.) can use Chatterbox as a drop-in speech provider.

The server loads the model once at startup and keeps it in memory.
Reference voice files live in a configurable voices/ directory; the voice
name in the API request maps to a file in that directory.

Usage:
    python chatterbox_api_server.py [--voices-dir DIR] [--default-voice NAME] [--port PORT]

OpenClaw config:
    Set the OpenAI TTS base URL to: http://host.docker.internal:8765/v1
    Set API key to anything (e.g. "chatterbox")
    Use any voice name that matches a file in your voices directory.
"""

import argparse
import io
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
import uvicorn
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from api.core import tts as tts_core
from api.core.http_errors import ERROR_HEADER, as_http_exception

os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")

# ── Device detection ──────────────────────────────────────────────────────────
if torch.cuda.is_available():
    DEVICE = "cuda"
elif torch.backends.mps.is_available():
    DEVICE = "mps"
else:
    DEVICE = "cpu"

# ── Globals (set at startup) ──────────────────────────────────────────────────
MODEL = None
# What the loaded checkpoint actually honours — see api/core/tts.py.
CAPABILITIES: tts_core.ModelCapabilities | None = None
VOICES_DIR: Path = Path("voices")
DEFAULT_VOICE: str = "default"
MODEL_VERSION: str = "unknown"
# Off by default: a silent substitution produces a complete, plausible,
# wrong-voice render. Enable with --voice-fallback for OpenAI-compatible
# clients that send their own voice names (OpenClaw sends "alloy" etc.).
VOICE_FALLBACK: bool = False

# ── Chunking, voice resolution and synthesis live in api/core/tts.py ─────────
# Re-exported here so existing importers of this module keep working.
split_into_chunks = tts_core.split_into_chunks
ensure_wav = tts_core.ensure_wav


def resolve_voice_path(voice_name: str) -> Path | None:
    """Module-global-flavoured wrapper — this server resolves against VOICES_DIR."""
    return tts_core.resolve_voice_path(voice_name, VOICES_DIR)


def generate_audio(
    text: str,
    voice_name: str,
    exaggeration: float | None = None,
    cfg_weight: float | None = None,
    seed: int | None = None,
    inter_chunk_silence: float | None = None,
) -> np.ndarray:
    return tts_core.generate_audio(
        MODEL,
        text,
        voice_name,
        VOICES_DIR,
        DEFAULT_VOICE,
        DEVICE,
        exaggeration=exaggeration,
        cfg_weight=cfg_weight,
        capabilities=CAPABILITIES,
        allow_voice_fallback=VOICE_FALLBACK,
        seed=seed,
        inter_chunk_silence=inter_chunk_silence,
    )


# ── FastAPI app ───────────────────────────────────────────────────────────────
app = FastAPI(
    title="Chatterbox TTS API",
    description="OpenAI-compatible TTS endpoint backed by Chatterbox Turbo",
    version="1.0.0",
)

from chatterbox_api_v2 import router as v2_router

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


class TTSRequest(BaseModel):
    model: str = "chatterbox"
    input: str
    voice: str = "default"
    response_format: str = "wav"
    speed: float = 1.0
    instructions: str | None = None
    # Emotion controls.
    #   exaggeration: 0.0-2.0, higher = more emotive (unstable at extremes).
    #                 Works on BOTH model classes — it is baked into
    #                 T3Cond.emotion_adv by prepare_conditionals.
    #   cfg_weight:   0.0-1.0, lower = looser, slower, warmer delivery.
    #                 Non-Turbo only; Turbo has no CFG branch at all.
    # `None` means "don't touch the model default" (0.5), so a caller that
    # omits these gets byte-identical audio to before emotion was wired up.
    exaggeration: float | None = None
    cfg_weight: float | None = None
    # Reproducibility. Same (input, voice, seed, exaggeration, cfg_weight) on
    # the same machine and build yields the same audio, so a re-render shows
    # intended changes rather than TTS drift. Omit for fresh sampling.
    seed: int | None = None
    # Inter-chunk gap in seconds. Override, including to 0.0, when your own
    # gap logic is punctuation-aware and a flat server-side pause wherever the
    # packer breaks would throw it away. Omit for the server default (0.35).
    inter_chunk_silence: float | None = None


@app.on_event("startup")
async def startup_event():
    global MODEL, CAPABILITIES, MODEL_VERSION
    from chatterbox.tts import ChatterboxTTS
    print(f"[chatterbox-api] Loading model on {DEVICE}…", flush=True)
    # Original Chatterbox, not Turbo: Turbo's weights ship emotion_adv=False and
    # it has no CFG branch, so exaggeration/cfg_weight are both inert there
    # (measured 2026-08-05). The original trades inference speed for those
    # controls, which is the trade we want for narration.
    MODEL = ChatterboxTTS.from_pretrained(DEVICE)
    CAPABILITIES = tts_core.detect_capabilities(MODEL)
    MODEL_VERSION = tts_core.model_fingerprint(MODEL)
    print(
        f"[chatterbox-api] Model ready ({type(MODEL).__name__}, "
        f"emotion={'yes' if CAPABILITIES.emotion else 'NOT SUPPORTED by these weights'}, "
        f"cfg={'yes' if CAPABILITIES.cfg else 'no (Turbo)'}, "
        f"version={MODEL_VERSION}). "
        f"Voices dir: {VOICES_DIR.resolve()}",
        flush=True,
    )
    from chatterbox_api_v2 import set_server_state
    set_server_state(MODEL, VOICES_DIR)
    voices = list(VOICES_DIR.glob("*")) if VOICES_DIR.exists() else []
    if voices:
        print(f"[chatterbox-api] Available voices: {[v.stem for v in voices]}", flush=True)
    else:
        print(f"[chatterbox-api] WARNING: No voices found in {VOICES_DIR.resolve()}", flush=True)
        print(f"[chatterbox-api]   Add a WAV or MP3 file, e.g.: voices/default.wav", flush=True)


app.include_router(v2_router)


@app.get("/v1/models")
async def list_models():
    """Returns a minimal model list so OpenClaw's model picker doesn't error."""
    return {
        "object": "list",
        "data": [
            {"id": "chatterbox", "object": "model", "created": 1700000000, "owned_by": "local"},
        ],
    }


@app.get("/v1/voices")
async def list_voices_v1():
    """Installed voices, for preflight validation before committing a render.

    `seconds` is not decoration: a reference prompt shorter than
    MIN_VOICE_SECONDS fails inside prepare_conditionals at synthesis time, so
    `too_short` lets a caller catch that before starting.
    """
    return {"voices": tts_core.list_voices(VOICES_DIR)}


@app.post("/v1/audio/speech")
async def text_to_speech(request: TTSRequest):
    if not request.input or not request.input.strip():
        raise HTTPException(
            status_code=400,
            detail="'input' text is required.",
            headers={ERROR_HEADER: "empty_input"},
        )

    print(f"[chatterbox-api] TTS request: voice={request.voice!r} "
          f"format={request.response_format} len={len(request.input)} "
          f"exag={request.exaggeration} cfg={request.cfg_weight} "
          f"seed={request.seed}", flush=True)

    try:
        audio = generate_audio(
            request.input.strip(),
            request.voice,
            exaggeration=request.exaggeration,
            cfg_weight=request.cfg_weight,
            seed=request.seed,
            inter_chunk_silence=request.inter_chunk_silence,
        )
    except Exception as exc:
        raise as_http_exception(exc) from exc

    fmt = request.response_format.lower()
    if fmt in ("wav", "pcm"):
        buf = io.BytesIO()
        sf.write(buf, audio, MODEL.sr, format="WAV")
        return Response(content=buf.getvalue(), media_type="audio/wav")
    elif fmt in ("mp3", "opus"):
        # Write WAV to temp file, convert to MP3 via pydub if available
        try:
            from pydub import AudioSegment
            wav_buf = io.BytesIO()
            sf.write(wav_buf, audio, MODEL.sr, format="WAV")
            wav_buf.seek(0)
            seg = AudioSegment.from_wav(wav_buf)
            mp3_buf = io.BytesIO()
            seg.export(mp3_buf, format="mp3", bitrate="192k")
            return Response(content=mp3_buf.getvalue(), media_type="audio/mpeg")
        except ImportError:
            # pydub not installed — fall back to WAV
            buf = io.BytesIO()
            sf.write(buf, audio, MODEL.sr, format="WAV")
            return Response(content=buf.getvalue(), media_type="audio/wav")
    else:
        buf = io.BytesIO()
        sf.write(buf, audio, MODEL.sr, format="WAV")
        return Response(content=buf.getvalue(), media_type="audio/wav")


@app.post("/v1/admin/reset")
async def admin_reset():
    """Free the model in-process and reload it, without a process restart.

    Every reference must go or Python frees nothing: this module's MODEL (which
    is `__main__` when run as a script, and is also what chatterbox_api_v2
    falls back to reading), plus the v2 router's own _MODEL.
    """
    global MODEL, CAPABILITIES, MODEL_VERSION

    def release():
        global MODEL
        import chatterbox_api_v2

        MODEL = None
        chatterbox_api_v2.set_server_state(None, VOICES_DIR)
        main_mod = sys.modules.get("__main__")
        if main_mod is not None and getattr(main_mod, "MODEL", None) is not None:
            main_mod.MODEL = None

    # The reloaded instance is captured here rather than rebuilt afterwards —
    # loading twice would double both the time and the peak memory.
    holder: dict = {}

    def reload():
        from chatterbox.tts import ChatterboxTTS

        holder["model"] = ChatterboxTTS.from_pretrained(DEVICE)
        return holder["model"]

    try:
        report = tts_core.reset_model(DEVICE, release, reload)
    except Exception as exc:
        raise as_http_exception(exc) from exc

    import chatterbox_api_v2

    MODEL = holder["model"]
    CAPABILITIES = tts_core.detect_capabilities(MODEL)
    MODEL_VERSION = report["model_version"]
    chatterbox_api_v2.set_server_state(MODEL, VOICES_DIR)
    main_mod = sys.modules.get("__main__")
    if main_mod is not None:
        main_mod.MODEL = MODEL

    print(f"[chatterbox-api] Reset complete: {report}", flush=True)
    return report


@app.get("/health")
async def health():
    return tts_core.health_payload(
        MODEL, DEVICE, VOICES_DIR, MODEL_VERSION,
        extra={"voice_fallback": VOICE_FALLBACK},
    )


# ── Entry point ───────────────────────────────────────────────────────────────
def main():
    global VOICES_DIR, DEFAULT_VOICE, VOICE_FALLBACK

    ap = argparse.ArgumentParser(
        description="Chatterbox TTS — OpenAI-compatible API server",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument("--voices-dir", type=Path, default=Path("voices"),
                    metavar="DIR",
                    help="Directory containing reference voice files (name.wav / name.mp3)")
    ap.add_argument("--default-voice", type=str, default="default",
                    metavar="NAME",
                    help="Voice used when --voice-fallback is enabled and the "
                         "requested voice is not found")
    ap.add_argument("--voice-fallback", action="store_true",
                    help="Substitute --default-voice for an unknown voice name "
                         "instead of returning 404. Off by default: the "
                         "substitution is silent, so a typo yields a complete "
                         "wrong-voice render. Enable for OpenAI-compatible "
                         "clients that send their own voice names.")
    ap.add_argument("--port", type=int, default=8765,
                    help="Port to listen on")
    ap.add_argument("--host", type=str, default="127.0.0.1",
                    help="Host to bind to (default localhost only; "
                         "pass 0.0.0.0 explicitly to expose on the network)")
    args = ap.parse_args()

    VOICES_DIR = args.voices_dir
    DEFAULT_VOICE = args.default_voice
    VOICE_FALLBACK = args.voice_fallback

    print(f"[chatterbox-api] Starting on {args.host}:{args.port}", flush=True)
    print(f"[chatterbox-api] OpenClaw base URL: http://host.docker.internal:{args.port}/v1", flush=True)

    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
