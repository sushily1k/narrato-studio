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
import inspect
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
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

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
# Emotion support is a property of the CHECKPOINT, not of the class. Reading
# the plumbing is misleading here: exaggeration does flow all the way into
# `T3Cond.emotion_adv` on Turbo (tts_turbo.py:244 -> :274 -> t3.py:430), and
# `t3_config.py:23` defaults `emotion_adv = True` — but the Turbo weights ship
# `t3.hp.emotion_adv = False`, which leaves `cond_enc.emotion_adv_fc` as None
# and makes the branch at cond_enc.py:86 dead. The value is stored and never
# read. Verified empirically 2026-08-05: exaggeration 0.0 / 0.5 / 1.5 produce
# byte-identical waveforms on Turbo.
#
# So detect from the loaded hparams, which stays correct if non-Turbo weights
# are swapped in later.
MODEL_SUPPORTS_EMOTION = False
# CFG is separately dead in Turbo: t3.py:434 hardcodes cfg_weight=0.0 and
# inference_turbo has no CFG branch. min_p is likewise absent from its logits
# processors.
MODEL_SUPPORTS_CFG = False
VOICES_DIR: Path = Path("voices")
DEFAULT_VOICE: str = "default"

# ── Text chunking (same algorithm as audiobook apps) ─────────────────────────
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


def resolve_voice_path(voice_name: str) -> Path | None:
    """Find a reference audio file for the given voice name."""
    for ext in (".wav", ".mp3", ".m4a", ".flac"):
        candidate = VOICES_DIR / f"{voice_name}{ext}"
        if candidate.exists():
            return candidate
    # Also check subdirectory: voices/voice_name/reference.*
    for ext in (".wav", ".mp3", ".m4a", ".flac"):
        candidate = VOICES_DIR / voice_name / f"reference{ext}"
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


def generate_audio(
    text: str,
    voice_name: str,
    exaggeration: float | None = None,
    cfg_weight: float | None = None,
) -> np.ndarray:
    """Generate audio for text using named voice. Returns float32 numpy array.

    ``exaggeration`` is applied through ``prepare_conditionals``, which bakes it
    into ``T3Cond.emotion_adv``. On checkpoints that honour it (non-Turbo) that
    is the whole mechanism. On Turbo the value is stored and never read — see
    MODEL_SUPPORTS_EMOTION — so it is dropped before the call rather than
    passed, which would only spam the "not supported" warning once per chunk.

    ``cfg_weight`` is Turbo-dead for a separate reason and gated separately.

    ``None`` means "leave the model default alone" (0.5), so callers that omit
    these fields get byte-identical audio to before emotion was wired up.
    """
    global MODEL

    # Clamp to the ranges the Gradio app exposes; out-of-range destabilises the
    # model rather than erroring.
    exag = 0.5 if exaggeration is None else min(2.0, max(0.0, float(exaggeration)))

    voice_path = resolve_voice_path(voice_name)
    if voice_path is None:
        # Fall back to default voice
        voice_path = resolve_voice_path(DEFAULT_VOICE)
    if voice_path is None:
        raise RuntimeError(
            f"Voice '{voice_name}' not found and no default voice available. "
            f"Add a WAV or MP3 file to {VOICES_DIR}/"
        )

    ref_wav = ensure_wav(voice_path)
    # Rebuilt per request, so this is where exaggeration takes effect for every
    # chunk below — on checkpoints that read emotion_adv at all. `norm_loudness`
    # exists on Turbo's signature but not on ChatterboxTTS's, so it is passed
    # only when accepted.
    cond_kwargs: dict[str, object] = {}
    if MODEL_SUPPORTS_EMOTION:
        cond_kwargs["exaggeration"] = exag
    if "norm_loudness" in inspect.signature(MODEL.prepare_conditionals).parameters:
        cond_kwargs["norm_loudness"] = True
    MODEL.prepare_conditionals(str(ref_wav), **cond_kwargs)

    chunks = split_into_chunks(text)
    if not chunks:
        raise RuntimeError("No text chunks parsed from input.")

    sent_sil = np.zeros(int(MODEL.sr * 0.35), dtype=np.float32)
    segments: list[np.ndarray] = []

    # Turbo already has `exag` baked into self.conds above; re-passing it here
    # only triggers the spurious warning. Non-Turbo re-applies at generate time
    # and is also the only class where cfg_weight does anything.
    # Sampling params are left at each checkpoint's own defaults on purpose:
    # Turbo ships min_p=0.00/top_p=0.95, the original ships min_p=0.05/top_p=1.0,
    # and forcing one model's tuning onto the other degrades it. Only the two
    # values that are identical across both are set explicitly.
    gen_kwargs: dict[str, object] = {
        "audio_prompt_path": None,
        "temperature": 0.8,
        "repetition_penalty": 1.2,
    }
    if MODEL_SUPPORTS_EMOTION:
        gen_kwargs["exaggeration"] = exag
    if MODEL_SUPPORTS_CFG and cfg_weight is not None:
        gen_kwargs["cfg_weight"] = min(1.0, max(0.0, float(cfg_weight)))

    # ChatterboxTTS.generate takes neither `top_k` nor `norm_loudness` (Turbo
    # does). Filtering by signature is what lets the non-Turbo model be dropped
    # in without a TypeError on the first chunk.
    accepted = inspect.signature(MODEL.generate).parameters
    gen_kwargs = {k: v for k, v in gen_kwargs.items() if k in accepted}

    for i, chunk in enumerate(chunks):
        wav = MODEL.generate(chunk, **gen_kwargs)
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


@app.on_event("startup")
async def startup_event():
    global MODEL, MODEL_SUPPORTS_EMOTION, MODEL_SUPPORTS_CFG
    from chatterbox.tts import ChatterboxTTS
    from chatterbox.tts_turbo import ChatterboxTurboTTS
    print(f"[chatterbox-api] Loading model on {DEVICE}…", flush=True)
    # Original Chatterbox, not Turbo: Turbo's weights ship emotion_adv=False and
    # it has no CFG branch, so exaggeration/cfg_weight are both inert there
    # (measured 2026-08-05). The original trades inference speed for those
    # controls, which is the trade we want for narration.
    MODEL = ChatterboxTTS.from_pretrained(DEVICE)
    # Ask the checkpoint, not the class — that is what actually decides whether
    # exaggeration does anything.
    MODEL_SUPPORTS_EMOTION = bool(getattr(MODEL.t3.hp, "emotion_adv", False))
    MODEL_SUPPORTS_CFG = not isinstance(MODEL, ChatterboxTurboTTS)
    print(
        f"[chatterbox-api] Model ready ({type(MODEL).__name__}, "
        f"emotion={'yes' if MODEL_SUPPORTS_EMOTION else 'NOT SUPPORTED by these weights'}, "
        f"cfg={'yes' if MODEL_SUPPORTS_CFG else 'no (Turbo)'}). "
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


@app.post("/v1/audio/speech")
async def text_to_speech(request: TTSRequest):
    if not request.input or not request.input.strip():
        raise HTTPException(status_code=400, detail="'input' text is required.")

    print(f"[chatterbox-api] TTS request: voice={request.voice!r} "
          f"format={request.response_format} len={len(request.input)} "
          f"exag={request.exaggeration} cfg={request.cfg_weight}", flush=True)

    try:
        audio = generate_audio(
            request.input.strip(),
            request.voice,
            exaggeration=request.exaggeration,
            cfg_weight=request.cfg_weight,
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


@app.get("/health")
async def health():
    return {"status": "ok", "device": DEVICE, "model_loaded": MODEL is not None}


# ── Entry point ───────────────────────────────────────────────────────────────
def main():
    global VOICES_DIR, DEFAULT_VOICE

    ap = argparse.ArgumentParser(
        description="Chatterbox TTS — OpenAI-compatible API server",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument("--voices-dir", type=Path, default=Path("voices"),
                    metavar="DIR",
                    help="Directory containing reference voice files (name.wav / name.mp3)")
    ap.add_argument("--default-voice", type=str, default="default",
                    metavar="NAME",
                    help="Voice name to use when the requested voice is not found")
    ap.add_argument("--port", type=int, default=8765,
                    help="Port to listen on")
    ap.add_argument("--host", type=str, default="127.0.0.1",
                    help="Host to bind to (default localhost only; "
                         "pass 0.0.0.0 explicitly to expose on the network)")
    args = ap.parse_args()

    VOICES_DIR = args.voices_dir
    DEFAULT_VOICE = args.default_voice

    print(f"[chatterbox-api] Starting on {args.host}:{args.port}", flush=True)
    print(f"[chatterbox-api] OpenClaw base URL: http://host.docker.internal:{args.port}/v1", flush=True)

    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
