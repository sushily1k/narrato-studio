"""Shared TTS core.

Chunking, voice resolution and synthesis, in one place. Both API entry points
import from here — `api/main.py` (Turbo) and `chatterbox_api_server.py`
(Standard) — so the OpenAI-compatible surface behaves identically regardless of
which server is running and which checkpoint it loaded.

The hard requirement of this module is that it adapts to the *loaded
checkpoint* rather than assuming one. Turbo and Standard have genuinely
different `generate` signatures and different sampling defaults, and forcing
one model's tuning onto the other degrades it (or raises TypeError). Every
capability decision below is therefore read off the model at runtime.

Nothing here reads module-level server state; the model and device are passed
in. That is what makes this importable from both servers, the v2 routers and
the CLIs without a circular import.
"""

from __future__ import annotations

import inspect
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch

# Conservative default. The model is capped at 1000 speech tokens ≈ 40 s of
# audio per generate call, and exceeding that truncates the audio *silently*
# rather than erroring — chunking is what protects callers from that. 230 is
# the value the 533-minute audiobook back catalogue was produced with, so it
# must remain the default for renders to stay reproducible.
DEFAULT_CHUNK_MAX_CHARS = 230

# Butt-joined between chunks. No crossfade: a crossfade would overlap two
# independently-generated utterances, which sounds worse than the gap.
INTER_CHUNK_SILENCE_SEC = 0.35

# Ordered: the first extension that exists wins. Union of what the two servers
# accepted separately, so this can only ever resolve more voices than before,
# never fewer.
VOICE_EXTENSIONS = (".wav", ".mp3", ".m4a", ".flac", ".webm", ".ogg")


@dataclass(frozen=True)
class ModelCapabilities:
    """What the loaded checkpoint actually honours.

    Reading the plumbing is misleading here: `exaggeration` flows all the way
    into `T3Cond.emotion_adv` on Turbo, and `t3_config.py` defaults
    `emotion_adv = True` — but the Turbo weights ship `t3.hp.emotion_adv =
    False`, which leaves `cond_enc.emotion_adv_fc` as None and makes the branch
    dead. The value is stored and never read. Verified empirically 2026-08-05:
    exaggeration 0.0 / 0.5 / 1.5 produce byte-identical waveforms on Turbo.

    CFG is separately dead on Turbo: `t3.py` hardcodes cfg_weight=0.0 and
    `inference_turbo` has no CFG branch.

    So `emotion` is read from the loaded hparams (which stays correct if other
    weights are swapped in) and `cfg` from the class.
    """

    emotion: bool
    cfg: bool


def detect_capabilities(model) -> ModelCapabilities:
    from chatterbox.tts_turbo import ChatterboxTurboTTS

    return ModelCapabilities(
        emotion=bool(getattr(model.t3.hp, "emotion_adv", False)),
        cfg=not isinstance(model, ChatterboxTurboTTS),
    )


def split_into_chunks(text: str, max_chars: int = DEFAULT_CHUNK_MAX_CHARS) -> list[str]:
    """Split text on sentence boundaries, packing sentences up to `max_chars`.

    Packing rather than isolating is deliberate: sentences that share a chunk
    share a single pitch contour, which is the whole prosody benefit. Sentences
    longer than `max_chars` on their own are split at commas as a fallback.
    """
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
    """Find a reference audio file for `voice_name`, or None."""
    for ext in VOICE_EXTENSIONS:
        candidate = voices_dir / f"{voice_name}{ext}"
        if candidate.exists():
            return candidate
    # Also check subdirectory form: voices/<name>/reference.*
    for ext in VOICE_EXTENSIONS:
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


def generate_audio(
    model,
    text: str,
    voice_name: str,
    voices_dir: Path,
    default_voice: str,
    device: str,
    exaggeration: float | None = None,
    cfg_weight: float | None = None,
    max_chars: int = DEFAULT_CHUNK_MAX_CHARS,
    capabilities: ModelCapabilities | None = None,
) -> np.ndarray:
    """Synthesize `text` in `voice_name`. Returns a float32 mono array.

    `exaggeration` is applied through `prepare_conditionals`, which bakes it
    into `T3Cond.emotion_adv`. On checkpoints that honour it that is the whole
    mechanism; on those that do not it is dropped before the call rather than
    passed, which would only spam a "not supported" warning once per chunk.
    `cfg_weight` is gated separately — see ModelCapabilities.

    `None` for either means "leave the model default alone", so callers that
    omit them get byte-identical audio to before these were wired up.

    Sampling parameters are deliberately left at each checkpoint's own defaults.
    Turbo ships min_p=0.00/top_p=0.95/top_k=1000, Standard ships
    min_p=0.05/top_p=1.0 and accepts neither top_k nor norm_loudness. Only the
    two values identical across both are set explicitly.
    """
    caps = capabilities if capabilities is not None else detect_capabilities(model)

    # Clamp to the ranges the Gradio app exposes; out-of-range destabilises the
    # model rather than erroring.
    exag = 0.5 if exaggeration is None else min(2.0, max(0.0, float(exaggeration)))

    voice_path = resolve_voice_path(voice_name, voices_dir)
    if voice_path is None:
        voice_path = resolve_voice_path(default_voice, voices_dir)
    if voice_path is None:
        raise RuntimeError(
            f"Voice '{voice_name}' not found and no default voice available. "
            f"Add a WAV or MP3 file to {voices_dir}/"
        )

    ref_wav = ensure_wav(voice_path)

    # Rebuilt per request, so this is where exaggeration takes effect for every
    # chunk below — on checkpoints that read emotion_adv at all. `norm_loudness`
    # exists on Turbo's signature but not on Standard's, so it is passed only
    # when accepted.
    cond_kwargs: dict[str, object] = {}
    if caps.emotion:
        cond_kwargs["exaggeration"] = exag
    if "norm_loudness" in inspect.signature(model.prepare_conditionals).parameters:
        cond_kwargs["norm_loudness"] = True
    model.prepare_conditionals(str(ref_wav), **cond_kwargs)

    chunks = split_into_chunks(text, max_chars=max_chars)
    if not chunks:
        raise RuntimeError("No text chunks parsed from input.")

    gen_kwargs: dict[str, object] = {
        "audio_prompt_path": None,
        "temperature": 0.8,
        "repetition_penalty": 1.2,
    }
    if caps.emotion:
        gen_kwargs["exaggeration"] = exag
    if caps.cfg and cfg_weight is not None:
        gen_kwargs["cfg_weight"] = min(1.0, max(0.0, float(cfg_weight)))

    # Filtering by signature is what lets either model be dropped in without a
    # TypeError on the first chunk.
    accepted = inspect.signature(model.generate).parameters
    gen_kwargs = {k: v for k, v in gen_kwargs.items() if k in accepted}

    sent_sil = np.zeros(int(model.sr * INTER_CHUNK_SILENCE_SEC), dtype=np.float32)
    segments: list[np.ndarray] = []

    for i, chunk in enumerate(chunks):
        wav = model.generate(chunk, **gen_kwargs)
        segments.append(wav.squeeze(0).numpy().astype(np.float32))
        del wav
        if i < len(chunks) - 1:
            segments.append(sent_sil)
        if device == "mps":
            torch.mps.empty_cache()

    combined = np.concatenate(segments)
    segments.clear()
    return combined
