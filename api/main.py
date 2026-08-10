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
import re
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from api.core.auth import User, get_current_user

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

# ── Text chunking ─────────────────────────────────────────────────────────────
def split_into_chunks(text: str, max_chars: int = 230) -> list[str]:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    paragraphs = re.split(r"\n{2,}", text.strip())
    sent_re = re.compile(r"(?<=[.!?])\s+")
    chunks: list[str] = []

    for para in paragraphs:
        para = " ".join(para.split())
        if not para:
            continue
        sentences = [s.strip() for s in sent_re.split(para) if s.strip()]
        current = ""

        for sentence in sentences:
            if len(sentence) > max_chars:
                if current:
                    chunks.append(current.strip())
                    current = ""
                parts = [p.strip() for p in re.split(r"(?<=,)\s+", sentence) if p.strip()]
                sub = ""
                for part in parts:
                    if len(sub) + len(part) + 1 <= max_chars:
                        sub += (" " if sub else "") + part
                    else:
                        if sub:
                            chunks.append(sub.strip())
                        sub = part
                if sub:
                    current = sub
            elif len(current) + len(sentence) + 1 <= max_chars:
                current += (" " if current else "") + sentence
            else:
                if current:
                    chunks.append(current.strip())
                current = sentence

        if current:
            chunks.append(current.strip())

    return [c for c in chunks if c]


def resolve_voice_path(voice_name: str, voices_dir: Path) -> Path | None:
    for ext in (".wav", ".mp3", ".m4a", ".flac", ".webm", ".ogg"):
        candidate = voices_dir / f"{voice_name}{ext}"
        if candidate.exists():
            return candidate
    for ext in (".wav", ".mp3", ".m4a", ".flac", ".webm", ".ogg"):
        candidate = voices_dir / voice_name / f"reference{ext}"
        if candidate.exists():
            return candidate
    return None


def ensure_wav(audio_path: Path) -> Path:
    if audio_path.suffix.lower() == ".wav":
        return audio_path
    import torchaudio
    waveform, sr = torchaudio.load(str(audio_path))
    tmp = Path(tempfile.mktemp(suffix=".wav"))
    torchaudio.save(str(tmp), waveform, sr)
    return tmp


def generate_audio(text: str, voice_name: str, voices_dir: Path, default_voice: str) -> np.ndarray:
    voice_path = resolve_voice_path(voice_name, voices_dir)
    if voice_path is None:
        voice_path = resolve_voice_path(default_voice, voices_dir)
    if voice_path is None:
        raise RuntimeError(
            f"Voice '{voice_name}' not found and no default voice available. "
            f"Add a WAV or MP3 file to {voices_dir}/"
        )

    ref_wav = ensure_wav(voice_path)
    MODEL.prepare_conditionals(str(ref_wav), norm_loudness=True)

    chunks = split_into_chunks(text)
    if not chunks:
        raise RuntimeError("No text chunks parsed from input.")

    sent_sil = np.zeros(int(MODEL.sr * 0.35), dtype=np.float32)
    segments: list[np.ndarray] = []

    for i, chunk in enumerate(chunks):
        wav = MODEL.generate(
            chunk,
            audio_prompt_path=None,
            temperature=0.8,
            min_p=0.0,
            top_p=0.95,
            top_k=1000,
            repetition_penalty=1.2,
            norm_loudness=True,
        )
        segments.append(wav.squeeze(0).numpy().astype(np.float32))
        del wav
        if i < len(chunks) - 1:
            segments.append(sent_sil)
        if DEVICE == "mps":
            torch.mps.empty_cache()

    combined = np.concatenate(segments)
    segments.clear()
    return combined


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
    global MODEL
    from api.v2.router import set_server_state, register_model

    # Wire voices_dir immediately so list/upload/delete work before model loads
    set_server_state(None, settings.voices_dir, DEVICE)

    from chatterbox.tts_turbo import ChatterboxTurboTTS
    print(f"[narrato] Loading Chatterbox Turbo on {DEVICE}…", flush=True)
    MODEL = ChatterboxTurboTTS.from_pretrained(DEVICE)
    print(f"[narrato] Turbo ready. Voices dir: {settings.voices_dir.resolve()}", flush=True)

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


@app.get("/v1/models")
async def list_models():
    return {
        "object": "list",
        "data": [
            {"id": "narrato", "object": "model", "created": 1700000000, "owned_by": "local"},
        ],
    }


@app.post("/v1/audio/speech")
async def text_to_speech(request: TTSRequest, user: User = Depends(get_current_user)):
    if not request.input or not request.input.strip():
        raise HTTPException(status_code=400, detail="'input' text is required.")

    print(
        f"[narrato] TTS request: voice={request.voice!r} "
        f"format={request.response_format} len={len(request.input)}",
        flush=True,
    )

    try:
        audio = generate_audio(
            request.input.strip(),
            request.voice,
            settings.voices_dir,
            settings.default_voice,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Generation failed: {exc}")

    fmt = request.response_format.lower()
    if fmt in ("wav", "pcm"):
        buf = io.BytesIO()
        sf.write(buf, audio, MODEL.sr, format="WAV")
        return Response(content=buf.getvalue(), media_type="audio/wav")
    elif fmt in ("mp3", "opus"):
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
            buf = io.BytesIO()
            sf.write(buf, audio, MODEL.sr, format="WAV")
            return Response(content=buf.getvalue(), media_type="audio/wav")
    else:
        buf = io.BytesIO()
        sf.write(buf, audio, MODEL.sr, format="WAV")
        return Response(content=buf.getvalue(), media_type="audio/wav")


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "device": DEVICE,
        "model_loaded": MODEL is not None,
        "app": "narrato",
        "version": "2.0.0",
    }


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    uvicorn.run(
        "api.main:app",
        host=settings.host,
        port=settings.port,
        log_level="warning",
        reload=False,
    )
