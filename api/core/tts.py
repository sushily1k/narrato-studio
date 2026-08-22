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

import hashlib
import inspect
import itertools
import os
import re
import sys
import tempfile
from collections import OrderedDict, deque
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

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
#
# Callers may override this per request, including to 0.0. That matters for
# clients whose own gap logic is punctuation-aware — storypipe gives a question
# a 35% longer beat than a comma, and adds room before a short line following a
# long one. A flat server-side gap wherever the packer happens to break would
# throw that away. At 0.0 the caller reconstructs its own gaps from the segment
# boundaries instead.
INTER_CHUNK_SILENCE_SEC = 0.35

# Guard rail on the override. Above this a "gap" is a bug, not a stylistic choice.
MAX_INTER_CHUNK_SILENCE_SEC = 5.0

# Ordered: the first extension that exists wins. Union of what the two servers
# accepted separately, so this can only ever resolve more voices than before,
# never fewer.
VOICE_EXTENSIONS = (".wav", ".mp3", ".m4a", ".flac", ".webm", ".ogg")

# Upper bound we will honour for a caller-supplied chunk size. The model is
# capped at 1000 speech tokens and exceeding it truncates SILENTLY, so this is
# a guard rail rather than a preference.
#
# Measured: 500 chars produces 678 tokens (68% of the cap); 700 chars hits the
# cap and truncates. 500 therefore keeps ~32% headroom for content that is more
# token-dense than plain narration — pause-heavy text with questions, colons
# and lists spends tokens on silence. Do not raise this without re-measuring
# that case; CHUNK_TRUNCATION_ERROR_SECONDS depends on it.
MAX_CHUNK_MAX_CHARS = 500

# What the 1000-token cap works out to in wall-clock audio. MEASURED, not
# derived: an earlier value of 40 came from multiplying the cap by
# S3_TOKEN_RATE = 25, but that constant is the INPUT tokenizer's rate, not the
# generation rate. Two independent measurements put the real rate at ~22.3
# tokens/sec:
#     500 chars ->  678 tokens (uncapped) -> 30.48s  = 22.24 tok/s
#     700 chars -> 1000 tokens (CAPPED)   -> 44.75s  = 22.35 tok/s
# Truncation begins around 700 characters of ordinary narration.
MAX_AUDIO_SECONDS_PER_CHUNK = 44.8

# Chars per token, measured (678 tokens / 500 chars). Used only to explain the
# chunk cap below; the runtime check is on duration, which is exact.
_TOKENS_PER_CHAR = 1.36

# Truncation detection. The model stops at exactly 1000 speech tokens and
# returns a chunk that ends mid-utterance, with no error — and a truncated
# chunk is still perfectly *audible*, so no downstream silence check can catch
# it. It has to be caught here or not at all.
#
# Two thresholds because the conditions differ in certainty:
#   - At/above the plateau a chunk is unambiguously cut. Hard error.
#   - Above the warn ratio it is suspicious. Report and let the caller decide,
#     since they own the render economics and we do not.
# Deliberately biased toward firing: a noisy warning is recoverable, a missed
# truncation is not.
#
# The error threshold is safe to set aggressively BECAUSE of the chunk cap: at
# MAX_CHUNK_MAX_CHARS = 500 a legitimate chunk tops out near 30s (678 tokens),
# so nothing honest ever reaches 43s. Anything that does hit the 1000-token
# plateau. Raising the chunk cap would invalidate that reasoning.
CHUNK_TRUNCATION_WARN_RATIO = 0.75
CHUNK_TRUNCATION_ERROR_SECONDS = 43.0

# There is deliberately NO pressure threshold here.
#
# An earlier revision warned at driver/recommended_max >= 0.85. Measurement on
# chunk-length work killed that idea outright:
#
#   chars  current_mb  driver_mb  pressure
#     412        3409      36052      1.41
#     421        3409      36036      1.41
#     414        3409      36059      1.41
#   baseline     3044       3488      0.136
#
# Pressure jumps to 1.41 on the FIRST long chunk and then sits there across
# consecutive healthy renders. 1.41 is what this workload looks like when
# everything is fine, so a 0.85 warning fires on every scene-level render and
# a 1.1 hard stop would abort all of them. recommended_max_memory() is
# advisory on this hardware, not a wall.
#
# Pressure also saturates immediately, so it carries no information after the
# first chunk. The signal with information is `current_mb`: flat at 3409 here
# while the driver pool inflated 10x, which is allocator caching rather than a
# leak. A leak would show as current_mb climbing across renders — hence the
# trend history below, which reports the shape instead of guessing a bound.
MEMORY_TREND_SAMPLES = 20

# `prepare_conditionals` asserts the reference prompt is longer than this.
# Surfaced in the voice listing so callers can preflight instead of failing
# mid-render.
MIN_VOICE_SECONDS = 5.0


# ── Errors ────────────────────────────────────────────────────────────────────
# These exist so HTTP handlers can tell "retry after a reset" from "this text
# will never work" from "you asked for a voice that does not exist". Previously
# all three arrived as RuntimeError and were mapped to 422, which made an
# out-of-memory wedge indistinguishable from malformed input.


class VoiceNotFoundError(Exception):
    """The requested voice does not exist -> 404."""

    def __init__(self, voice_name: str, available: list[str] | None = None):
        self.voice_name = voice_name
        self.available = available or []
        detail = f"Voice '{voice_name}' not found."
        if self.available:
            shown = ", ".join(self.available[:20])
            more = "" if len(self.available) <= 20 else f" (+{len(self.available) - 20} more)"
            detail += f" Available voices: {shown}{more}"
        else:
            detail += " No voices are installed."
        super().__init__(detail)


class InvalidInputError(Exception):
    """Input is genuinely unusable -> 422."""


class ModelNotReadyError(Exception):
    """Model is not loaded yet -> 503."""


class BackendExhaustedError(Exception):
    """Out of memory, or the accelerator is wedged -> 503, retry after reset."""


class ChunkTruncatedError(Exception):
    """A chunk hit the token ceiling and was cut mid-utterance -> 422.

    Not a judgement call at this threshold: the audio sits at the plateau where
    the model stops generating regardless of remaining text. Names the chunk so
    the caller can split it rather than guess which sentence vanished.
    """

    def __init__(self, index: int, total: int, seconds: float, text: str):
        self.index = index
        self.total = total
        self.seconds = seconds
        self.text = text
        preview = text if len(text) <= 120 else text[:117] + "..."
        super().__init__(
            f"Chunk {index + 1}/{total} hit the {MAX_AUDIO_SECONDS_PER_CHUNK}s "
            f"model ceiling at {seconds:.2f}s and was truncated mid-utterance. "
            f"Reduce chunk_max_chars or shorten this passage. Chunk text: {preview!r}"
        )


# Substrings that identify an allocator failure rather than a logic error.
# MPS surfaces these as bare RuntimeError, which is why the old catch-all
# mapped a memory wedge to 422.
_EXHAUSTION_MARKERS = (
    "out of memory",
    "insufficient memory",
    "invalid buffer size",
    "failed to allocate",
    "cannot allocate",
    "mps backend out of memory",
    "unable to allocate",
)


def is_backend_exhaustion(exc: BaseException) -> bool:
    """True if `exc` looks like an allocator failure rather than bad input."""
    if isinstance(exc, MemoryError):
        return True
    for cls_name in ("OutOfMemoryError",):
        cuda_err = getattr(torch.cuda, cls_name, None)
        if cuda_err is not None and isinstance(exc, cuda_err):
            return True
    text = str(exc).lower()
    return any(marker in text for marker in _EXHAUSTION_MARKERS)


# ── Usage counters ────────────────────────────────────────────────────────────
# `syntheses_since_start` lets callers restart on actual memory pressure rather
# than a hardcoded every-N-calls guess.
_SYNTHESES_SINCE_START = itertools.count()
_synthesis_total = 0


def note_synthesis() -> int:
    global _synthesis_total
    _synthesis_total = next(_SYNTHESES_SINCE_START) + 1
    return _synthesis_total


def syntheses_since_start() -> int:
    return _synthesis_total


def reset_counters() -> None:
    global _SYNTHESES_SINCE_START, _synthesis_total
    _SYNTHESES_SINCE_START = itertools.count()
    _synthesis_total = 0
    _memory_samples.clear()


# Live-usage history. `current_mb` is the metric that distinguishes allocator
# caching from a leak: it stayed flat at 3409 MB across three chunk-length
# renders while the driver pool inflated 10x. A leak shows up as this climbing.
_memory_samples: "deque[dict]" = deque(maxlen=MEMORY_TREND_SAMPLES)


def note_memory_sample(device: str) -> None:
    mem = memory_report(device)
    if mem.get("current_mb") is None:
        return
    _memory_samples.append({
        "synthesis": syntheses_since_start(),
        "current_mb": mem["current_mb"],
        "driver_mb": mem.get("driver_mb"),
    })


def memory_trend() -> dict:
    """Live-usage history, so a caller can see whether it is climbing.

    Reported rather than alerted on: the shape of a real leak on this workload
    has not been measured, and a guessed threshold here would repeat the
    pressure-warning mistake.
    """
    samples = list(_memory_samples)
    if not samples:
        return {"samples": [], "current_mb_delta": None}
    return {
        "samples": samples,
        "current_mb_first": samples[0]["current_mb"],
        "current_mb_last": samples[-1]["current_mb"],
        # Flat across renders => allocator caching. Climbing => investigate.
        "current_mb_delta": round(
            samples[-1]["current_mb"] - samples[0]["current_mb"], 1
        ),
    }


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


def list_voices(voices_dir: Path) -> list[dict]:
    """Every installed voice with the metadata needed to preflight a render.

    `seconds` matters beyond display: `prepare_conditionals` asserts the prompt
    is longer than MIN_VOICE_SECONDS, so `too_short` marks voices that would
    fail at synthesis time — after a render has already started.
    """
    import soundfile as sf

    if not voices_dir.exists():
        return []

    out: list[dict] = []
    seen: set[str] = set()

    def describe(name: str, path: Path) -> dict:
        entry: dict = {"name": name, "file": str(path.relative_to(voices_dir))}
        try:
            info = sf.info(str(path))
            entry["seconds"] = round(info.duration, 2)
            entry["sample_rate"] = info.samplerate
            entry["channels"] = info.channels
            entry["too_short"] = info.duration <= MIN_VOICE_SECONDS
        except Exception as exc:  # unreadable/corrupt file — say so, do not hide it
            entry["seconds"] = None
            entry["sample_rate"] = None
            entry["channels"] = None
            entry["too_short"] = None
            entry["error"] = f"{type(exc).__name__}: {exc}"
        return entry

    for ext in VOICE_EXTENSIONS:
        for path in sorted(voices_dir.glob(f"*{ext}")):
            if path.stem not in seen:
                seen.add(path.stem)
                out.append(describe(path.stem, path))

    for subdir in sorted(p for p in voices_dir.iterdir() if p.is_dir()):
        if subdir.name in seen:
            continue
        for ext in VOICE_EXTENSIONS:
            ref = subdir / f"reference{ext}"
            if ref.exists():
                seen.add(subdir.name)
                out.append(describe(subdir.name, ref))
                break

    return sorted(out, key=lambda v: v["name"])


def voice_names(voices_dir: Path) -> list[str]:
    """Just the names — used to make a 404 actionable."""
    return [v["name"] for v in list_voices(voices_dir)]


def _fingerprint(paths: list[Path]) -> str:
    """Cheap change-detector over file identity, not content.

    Hashing ~1 GB of safetensors at startup would be too slow to be worth it,
    so this hashes (name, size, mtime). It reliably detects a weights swap or
    an edited voice sample, which is the question being asked; it is not a
    content hash and is not claimed to be one.
    """
    h = hashlib.sha256()
    for p in sorted(paths):
        try:
            st = p.stat()
        except OSError:
            continue
        h.update(p.name.encode())
        h.update(str(st.st_size).encode())
        h.update(str(st.st_mtime_ns).encode())
    return h.hexdigest()[:12]


def voices_fingerprint(voices_dir: Path) -> str:
    if not voices_dir.exists():
        return "none"
    files = [p for p in voices_dir.rglob("*") if p.is_file() and p.suffix.lower() in VOICE_EXTENSIONS]
    return _fingerprint(files) if files else "none"


def model_fingerprint(model) -> str:
    """Identify the loaded checkpoint so a weights change is visible downstream.

    Never raises: an unidentifiable model reports "unknown" rather than
    breaking startup.
    """
    try:
        module = sys.modules.get(type(model).__module__)
        repo_id = getattr(module, "REPO_ID", None)
        if repo_id is None:
            return "unknown"
        from huggingface_hub import hf_hub_download

        # Already cached — this resolves the local path without a download.
        anchor = Path(hf_hub_download(repo_id=repo_id, filename="tokenizer.json"))
        ckpt_dir = anchor.parent
        files = [p for p in ckpt_dir.iterdir() if p.is_file()]
        return f"{type(model).__name__.lower()}-{_fingerprint(files)}"
    except Exception:
        return "unknown"


_MB = 1024 * 1024


def memory_used_mb(device: str) -> float | None:
    """Accelerator memory in use. Kept for callers already reading this field.

    This is the DRIVER pool high-water, not live usage — see memory_report()
    for the breakdown. On its own it cannot support a restart threshold,
    because it has no denominator.
    """
    try:
        if device == "mps":
            fn = getattr(torch.mps, "driver_allocated_memory", None) or getattr(
                torch.mps, "current_allocated_memory", None
            )
            return round(fn() / _MB, 1) if fn else None
        if device == "cuda":
            return round(torch.cuda.memory_allocated() / _MB, 1)
        import resource

        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        # macOS reports bytes, Linux kibibytes.
        divisor = _MB if sys.platform == "darwin" else 1024
        return round(rss / divisor, 1)
    except Exception:
        return None


# PyTorch's own defaults when the variables are unset. Named because the
# numbers are load-bearing: at a high ratio of 1.7 the MPS allocator may
# reserve 42 GB on a 32 GB machine before it is required to free anything,
# which is not a limit at all on this hardware. `start_api_server.sh` sets both
# and explains why.
#
# They are a pair, and that is not cosmetic: torch refuses to initialise MPS at
# all when high < low ("invalid low watermark ratio 1.4"), so lowering only the
# high one takes the server down on boot instead of making it leaner.
DEFAULT_MPS_HIGH_WATERMARK_RATIO = 1.7
DEFAULT_MPS_LOW_WATERMARK_RATIO = 1.4


def _ratio(name: str, default: float) -> float | None:
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        return None


def high_watermark_ratio() -> float | None:
    """The allocator's hard heap ceiling, as a fraction of recommended_max.

    Read from the environment rather than from torch, which exposes no getter.
    That is honest about what this is: a value the allocator read once at init.
    Setting the variable in a running process changes nothing, so this reports
    what the process was *started* with — the question worth asking when a
    render is crawling.
    """
    return _ratio("PYTORCH_MPS_HIGH_WATERMARK_RATIO", DEFAULT_MPS_HIGH_WATERMARK_RATIO)


def low_watermark_ratio() -> float | None:
    """Where the allocator begins returning cached blocks instead of growing."""
    return _ratio("PYTORCH_MPS_LOW_WATERMARK_RATIO", DEFAULT_MPS_LOW_WATERMARK_RATIO)


def memory_report(device: str) -> dict:
    """Live usage, pool high-water, and the device limit — with a ratio.

    A single "memory used" number is not enough to drive a restart policy, and
    reporting only one was a real gap: the driver pool can sit far above live
    usage, and neither means anything without the ceiling to compare against.

    `recommended_max_mb` is what MPS considers safe for this process.
    `pressure` is driver/recommended_max. At or above 1.0 the allocator is past
    what the device wants to give it, which is the condition that precedes the
    wedge — that is the number worth alerting on, not raw megabytes, because
    the raw figure is meaningless across machines with different memory.

    `high_watermark_ratio` is the ceiling the allocator is actually working
    under, and it is reported because it is the number that explains all the
    others — it was invisible through the whole 2026-08-16 investigation. A
    pressure of 1.41 is not a misbehaving allocator when the ratio is PyTorch's
    default 1.7; it is an allocator doing exactly what it was permitted to do,
    on a machine with less RAM than the permission implies.
    """
    out: dict = {
        "current_mb": None,
        "driver_mb": None,
        "recommended_max_mb": None,
        "pressure": None,
        "high_watermark_ratio": high_watermark_ratio(),
        "low_watermark_ratio": low_watermark_ratio(),
    }
    try:
        if device == "mps":
            cur = getattr(torch.mps, "current_allocated_memory", None)
            drv = getattr(torch.mps, "driver_allocated_memory", None)
            rec = getattr(torch.mps, "recommended_max_memory", None)
            if cur:
                out["current_mb"] = round(cur() / _MB, 1)
            if drv:
                out["driver_mb"] = round(drv() / _MB, 1)
            if rec:
                out["recommended_max_mb"] = round(rec() / _MB, 1)
        elif device == "cuda":
            out["current_mb"] = round(torch.cuda.memory_allocated() / _MB, 1)
            out["driver_mb"] = round(torch.cuda.memory_reserved() / _MB, 1)
            free, total = torch.cuda.mem_get_info()
            out["recommended_max_mb"] = round(total / _MB, 1)

        if out["driver_mb"] and out["recommended_max_mb"]:
            out["pressure"] = round(out["driver_mb"] / out["recommended_max_mb"], 3)
    except Exception:
        pass
    return out


# Accepted by the OpenAI-compatible request model but not implemented. Declared
# so a caller can discover the no-op instead of inferring it from output that
# never changes.
UNSUPPORTED_PARAMS = ("speed", "instructions")


def reclaim_memory(device: str) -> None:
    """Drop cached allocator blocks after references have been released.

    Order matters: collect first so the allocator sees the freed tensors, then
    empty the cache, then collect again for anything the release surfaced.
    """
    import gc

    gc.collect()
    try:
        if device == "mps":
            torch.mps.empty_cache()
            torch.mps.synchronize()
        elif device == "cuda":
            torch.cuda.empty_cache()
            torch.cuda.synchronize()
    except Exception:
        pass
    gc.collect()


def reset_model(
    device: str,
    release: "Callable[[], None]",
    reload: "Callable[[], object]",
) -> dict:
    """Free the model in-process and load a fresh one.

    `release` must drop EVERY reference the server holds. This matters more
    than it looks: the model is referenced from the server module, from the v2
    router's `_MODEL`, and from its `_LOADED_MODELS` registry. Python frees
    nothing while any one of those survives, so a partial release produces a
    reset that reports success and reclaims zero bytes.

    Returns a report including whether reclamation was actually observed, so a
    caller can escalate to a process restart instead of trusting a no-op. A
    driver-level MPS wedge is not always recoverable in-process, and saying so
    is more useful than pretending otherwise.
    """
    before = memory_report(device)

    clear_caches()
    release()
    reclaim_memory(device)
    at_release = memory_report(device)

    model = reload()

    after_reload = memory_report(device)
    reset_counters()

    # `reclaimed` is judged on LIVE memory, not the driver pool. Measured at
    # chunk length: a reset freed 2568 MB of a 36,092 MB driver pool — 7% —
    # and the previous implementation called that success because it only
    # asked whether the number went down at all. That made the flag useless
    # exactly where it mattered: at chunk length it could never be false, so a
    # client told to escalate to a process restart on `false` would never
    # escalate.
    #
    # The driver pool inflates once to fit the largest allocation a long chunk
    # needs and is not reclaimable in-process. It is also inert — eight
    # consecutive chunk-length renders showed no degradation with the pool at
    # 36 GB. So it is reported, but it is not the health signal.
    #
    # Live usage is the real test of whether release() actually dropped every
    # reference. If references were retained, current_mb stays put.
    live_before = before.get("current_mb")
    live_at_release = at_release.get("current_mb")

    live_freed = None
    reclaimed = None
    if live_before is not None and live_at_release is not None:
        live_freed = round(live_before - live_at_release, 1)
        # Releasing the model should return most of live memory. A token drop
        # means something is still holding a reference.
        reclaimed = live_before <= 0 or live_freed >= 0.5 * live_before

    driver_before = before.get("driver_mb")
    driver_at_release = at_release.get("driver_mb")
    driver_freed = (
        round(driver_before - driver_at_release, 1)
        if driver_before is not None and driver_at_release is not None
        else None
    )

    note = None
    if reclaimed is False:
        note = (
            "Live memory was not released — something is still holding a "
            "reference to the model. Restart the process."
        )
    elif driver_freed is not None and driver_before and driver_freed < 0.2 * driver_before:
        note = (
            "Live memory was reclaimed, but the driver pool was retained "
            f"({driver_at_release} MB). That is expected at chunk length and "
            "is not a fault: the pool inflates once and is reused. Judge health "
            "by current_mb, not by the pool."
        )

    return {
        "reset": True,
        "reclaimed": reclaimed,
        # The signal.
        "current_before_mb": live_before,
        "current_after_release_mb": live_at_release,
        "current_after_reload_mb": after_reload.get("current_mb"),
        "current_freed_mb": live_freed,
        # Reported for visibility; NOT the health signal. See note above.
        "driver_before_mb": driver_before,
        "driver_after_release_mb": driver_at_release,
        "driver_after_reload_mb": after_reload.get("driver_mb"),
        "driver_freed_mb": driver_freed,
        # Back-compat: earlier clients read these two names.
        "memory_before_mb": driver_before,
        "freed_mb": driver_freed,
        "model_version": model_fingerprint(model),
        "note": note,
    }


def health_payload(
    model,
    device: str,
    voices_dir: Path,
    model_version: str | None = None,
    extra: dict | None = None,
) -> dict:
    """The diagnostic /health body shared by both servers."""
    payload = {
        "unsupported_params": list(UNSUPPORTED_PARAMS),
        "status": "ok" if model is not None else "loading",
        "device": device,
        "model_loaded": model is not None,
        "syntheses_since_start": syntheses_since_start(),
        "memory_used_mb": memory_used_mb(device),
        "memory": memory_report(device),
        "memory_trend": memory_trend(),
        "model_version": model_version or "unknown",
        "voices_version": voices_fingerprint(voices_dir),
        "chunk_max_chars_default": DEFAULT_CHUNK_MAX_CHARS,
        "chunk_max_chars_limit": MAX_CHUNK_MAX_CHARS,
        "max_audio_seconds_per_chunk": MAX_AUDIO_SECONDS_PER_CHUNK,
        "inter_chunk_silence_default": INTER_CHUNK_SILENCE_SEC,
        "inter_chunk_silence_limit": MAX_INTER_CHUNK_SILENCE_SEC,
        "cache": cache_stats(),
    }
    if extra:
        payload.update(extra)
    return payload


# ── Caches ────────────────────────────────────────────────────────────────────
# Both of these exist because the per-request path was doing work that only
# depends on the reference voice, which changes far less often than the text.

# Converted non-WAV references. Previously each request wrote a fresh
# tempfile.mktemp() that nothing ever deleted — measured at 951 orphaned files
# / 6.1 GB on the dev machine. Keyed on file identity so a re-recorded voice
# produces a new entry rather than serving a stale conversion.
VOICE_WAV_CACHE_DIR = Path(tempfile.gettempdir()) / "narrato-voice-cache"

# Prepared conditionals, keyed on (model, voice identity, cond kwargs).
# Bounded because each entry pins tensors on the accelerator, and the whole
# point is to reduce memory pressure rather than add to it.
CONDS_CACHE_MAX_ENTRIES = 4
_conds_cache: "OrderedDict[tuple, object]" = OrderedDict()
_conds_hits = 0
_conds_misses = 0


def _file_identity(path: Path) -> tuple:
    """(path, size, mtime) — changes when the file is edited or replaced."""
    try:
        st = path.stat()
        return (str(path.resolve()), st.st_size, st.st_mtime_ns)
    except OSError:
        return (str(path), None, None)


def ensure_wav(audio_path: Path, cache_dir: Path | None = None) -> Path:
    """Return a WAV path for `audio_path`, converting non-WAV inputs.

    Conversions are cached on disk under a deterministic name. The previous
    implementation used tempfile.mktemp() per call, which re-decoded the same
    reference on every request and left the result behind forever.
    """
    if audio_path.suffix.lower() == ".wav":
        return audio_path

    import torchaudio

    cache_dir = cache_dir or VOICE_WAV_CACHE_DIR
    ident = _file_identity(audio_path)
    digest = hashlib.sha256(repr(ident).encode()).hexdigest()[:16]
    target = cache_dir / f"{audio_path.stem}-{digest}.wav"

    if target.exists():
        return target

    cache_dir.mkdir(parents=True, exist_ok=True)
    waveform, sr = torchaudio.load(str(audio_path))
    # Write then rename so a concurrent reader never sees a partial file.
    # Staging name keeps the .wav suffix — the soundfile backend picks its
    # subtype from the extension, not from the `format` argument — and leads
    # with a dot so a crashed run leaves something obviously partial.
    staging = cache_dir / f".{target.stem}.{os.getpid()}.partial.wav"
    torchaudio.save(str(staging), waveform, sr)
    staging.replace(target)
    return target


def seed_everything(seed: int) -> None:
    """Seed every RNG the synthesis path draws from.

    Two independent consumers: `torch.multinomial` for T3 token sampling, and
    `torch.randn` in the s3gen flow-matching vocoder. Both are torch RNG, so
    torch.manual_seed covers them (it seeds MPS and CUDA generators too).
    random/numpy are seeded as well because they cost nothing here and remove a
    class of surprise if a dependency reaches for them.
    """
    import random

    random.seed(seed)
    np.random.seed(seed % (2**32))
    torch.manual_seed(seed)


def _copy_conditionals(conds):
    """Shallow copy sharing tensors but not the containers.

    Required for correctness, not tidiness: ChatterboxTTS.generate reassigns
    `self.conds.t3` whenever the requested exaggeration differs from the baked
    one, and Conditionals.to() mutates `self.gen` in place. Handing out the
    cached object directly would let a request corrupt the cache for the next.
    """
    return type(conds)(conds.t3, dict(conds.gen))


def prepare_conditionals_cached(
    model, ref_wav: Path, cond_kwargs: dict, voice_identity: tuple
) -> bool:
    """Populate `model.conds`, reusing a cached embedding when possible.

    Returns True on a cache hit. Saves roughly 300 ms per request — real, but
    modest against ~7 s of generation for a single sentence, so this is a few
    percent rather than a step change.
    """
    global _conds_hits, _conds_misses

    key = (id(model), voice_identity, tuple(sorted(cond_kwargs.items())))
    cached = _conds_cache.get(key)
    if cached is not None:
        _conds_cache.move_to_end(key)
        model.conds = _copy_conditionals(cached)
        _conds_hits += 1
        return True

    model.prepare_conditionals(str(ref_wav), **cond_kwargs)
    _conds_cache[key] = _copy_conditionals(model.conds)
    while len(_conds_cache) > CONDS_CACHE_MAX_ENTRIES:
        _conds_cache.popitem(last=False)
    _conds_misses += 1
    return False


def cache_stats() -> dict:
    return {
        "conds_entries": len(_conds_cache),
        "conds_hits": _conds_hits,
        "conds_misses": _conds_misses,
    }


def clear_caches() -> None:
    """Drop cached conditionals. Frees the tensors they pin."""
    global _conds_hits, _conds_misses
    _conds_cache.clear()
    _conds_hits = 0
    _conds_misses = 0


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
    allow_voice_fallback: bool = False,
    seed: int | None = None,
    inter_chunk_silence: float | None = None,
    warnings_out: list | None = None,
    segments_out: list | None = None,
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

    `seed` makes a render reproducible: the same (text, voice, seed, and
    emotion settings) on the same machine and build produces the same audio.
    Each chunk is seeded from `seed + index` so that editing one sentence does
    not re-roll the others.

    `allow_voice_fallback` restores the old behaviour of quietly substituting
    the default voice for an unknown name. It defaults to off because the
    failure was silent: a typo produced a complete, plausible, wrong-voice
    render that nobody noticed until they listened.

    Raises VoiceNotFoundError, InvalidInputError, ModelNotReadyError or
    BackendExhaustedError — see the error classes above for the HTTP mapping.
    """
    # Request validation first, server state second: a voice name that does not
    # exist is wrong whether or not the model happens to be loaded, and a caller
    # retrying a 503 forever because their voice was misspelled is exactly the
    # confusion this taxonomy exists to prevent.
    voice_path = resolve_voice_path(voice_name, voices_dir)
    if voice_path is None:
        if not allow_voice_fallback:
            raise VoiceNotFoundError(voice_name, voice_names(voices_dir))
        voice_path = resolve_voice_path(default_voice, voices_dir)
        if voice_path is None:
            raise VoiceNotFoundError(voice_name, voice_names(voices_dir))
        print(
            f"[tts] WARNING: voice {voice_name!r} not found — falling back to "
            f"{default_voice!r}. This render will not be in the requested voice.",
            flush=True,
        )

    if model is None:
        raise ModelNotReadyError("Model is still loading; retry shortly.")

    caps = capabilities if capabilities is not None else detect_capabilities(model)

    # Clamp to the ranges the Gradio app exposes; out-of-range destabilises the
    # model rather than erroring.
    exag = 0.5 if exaggeration is None else min(2.0, max(0.0, float(exaggeration)))

    # Guard rail, not a preference: past MAX_CHUNK_MAX_CHARS a chunk can exceed
    # the 1000-token cap, which truncates the audio without an error.
    max_chars = max(1, min(MAX_CHUNK_MAX_CHARS, int(max_chars)))

    # Captured before conversion: the cache must key on the file the caller
    # actually named, so re-recording a voice invalidates both caches.
    voice_identity = _file_identity(voice_path)
    ref_wav = ensure_wav(voice_path)

    # This is where exaggeration takes effect for every chunk below — on
    # checkpoints that read emotion_adv at all. `norm_loudness` exists on
    # Turbo's signature but not on Standard's, so it is passed only when
    # accepted. Part of the cache key, since it changes the embedding.
    cond_kwargs: dict[str, object] = {}
    if caps.emotion:
        cond_kwargs["exaggeration"] = exag
    if "norm_loudness" in inspect.signature(model.prepare_conditionals).parameters:
        cond_kwargs["norm_loudness"] = True
    prepare_conditionals_cached(model, ref_wav, cond_kwargs, voice_identity)

    chunks = split_into_chunks(text, max_chars=max_chars)
    if not chunks:
        raise InvalidInputError("No text chunks parsed from input.")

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

    gap_sec = (
        INTER_CHUNK_SILENCE_SEC
        if inter_chunk_silence is None
        else min(MAX_INTER_CHUNK_SILENCE_SEC, max(0.0, float(inter_chunk_silence)))
    )
    sent_sil = np.zeros(int(model.sr * gap_sec), dtype=np.float32)
    segments: list[np.ndarray] = []
    cursor = 0  # samples emitted so far, for exact segment offsets

    for i, chunk in enumerate(chunks):
        # Per-chunk derived seed rather than one seed for the whole call. With
        # a single seed, chunk N's audio depends on how much RNG chunks 1..N-1
        # consumed, so fixing a typo in the first sentence would re-roll every
        # sentence after it. Deriving per chunk keeps untouched chunks stable
        # across a re-render, which is the point of having a seed at all.
        if seed is not None:
            seed_everything(seed + i)
        try:
            wav = model.generate(chunk, **gen_kwargs)
        except Exception as exc:
            # An allocator failure mid-render is a retry-after-reset condition,
            # not bad input. Distinguishing them is the whole point.
            if is_backend_exhaustion(exc):
                raise BackendExhaustedError(
                    f"Backend out of memory at chunk {i + 1}/{len(chunks)}: {exc}"
                ) from exc
            raise
        chunk_audio = wav.squeeze(0).numpy().astype(np.float32)
        del wav

        # Truncation check, per chunk, before the audio is concatenated away.
        chunk_seconds = len(chunk_audio) / model.sr
        if chunk_seconds >= CHUNK_TRUNCATION_ERROR_SECONDS:
            raise ChunkTruncatedError(i, len(chunks), chunk_seconds, chunk)
        if chunk_seconds >= MAX_AUDIO_SECONDS_PER_CHUNK * CHUNK_TRUNCATION_WARN_RATIO:
            if warnings_out is not None:
                warnings_out.append({
                    "code": "chunk_near_ceiling",
                    "index": i,
                    "chunk_count": len(chunks),
                    "seconds": round(chunk_seconds, 2),
                    "ceiling_seconds": MAX_AUDIO_SECONDS_PER_CHUNK,
                    "text": chunk,
                })
            print(
                f"[tts] WARNING: chunk {i + 1}/{len(chunks)} ran {chunk_seconds:.2f}s, "
                f"within {100 - CHUNK_TRUNCATION_WARN_RATIO * 100:.0f}% of the "
                f"{MAX_AUDIO_SECONDS_PER_CHUNK}s ceiling — may be truncated.",
                flush=True,
            )

        # Segment boundaries are the actual concatenation offsets, so captions
        # cannot drift. `end` is the last SPEECH sample: inter-chunk silence
        # falls in the gap between segments, never inside one. At
        # inter_chunk_silence=0 the gaps vanish and segments abut exactly,
        # which is what lets a caller apply its own punctuation-aware pauses.
        if segments_out is not None:
            start = cursor / model.sr
            segments_out.append({
                # The EXACT chunked string. Not normalized: the model applies
                # punc_norm internally (capitalises, collapses whitespace,
                # rewrites "..." and ":"), so the spoken text already differs
                # from this. Callers join captions on what they sent.
                "text": chunk,
                "start": round(start, 3),
                "end": round(start + len(chunk_audio) / model.sr, 3),
            })
        cursor += len(chunk_audio)

        segments.append(chunk_audio)
        if i < len(chunks) - 1 and len(sent_sil):
            segments.append(sent_sil)
            cursor += len(sent_sil)
        if device == "mps":
            torch.mps.empty_cache()

    combined = np.concatenate(segments)
    segments.clear()
    note_synthesis()

    # The per-chunk `empty_cache()` above runs while the chunk's own tensors are
    # still referenced, so it can only return blocks nothing is holding. Once
    # the audio is out of torch and into numpy there is far more to give back,
    # and a collect-then-flush here is what actually returns it. It does not
    # shrink the driver heap on MPS — nothing does, which is why the ceiling is
    # set at launch — but it keeps live usage flat across a long render instead
    # of letting each request start from the last one's high-water mark.
    reclaim_memory(device)

    # Record live usage after each render. No threshold is applied: what a
    # leak looks like here has not been characterised, and a guessed bound on
    # this metric would repeat the mistake the pressure warning made. The
    # trend is reported via /health so a caller can see the shape and set
    # policy against their own measurements.
    note_memory_sample(device)

    return combined
