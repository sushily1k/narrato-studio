#!/usr/bin/env python3
"""
Chatterbox Audiobook — Batch CLI Generator

Converts numbered audiobook script .txt files to WAV audio in one shot.
The TTS model and reference voice are loaded once and reused for every chapter.

Usage examples
──────────────
# Convert all chapters:
python generate_audiobook_cli.py \
    --scripts-dir  /path/to/audiobook_scripts \
    --reference    /path/to/voice.mp3 \
    --output-dir   /path/to/output_wav

# Resume after interruption (skip already-generated WAVs):
python generate_audiobook_cli.py ... --resume

# Convert only chapters 4 through 8:
python generate_audiobook_cli.py ... --start 04 --end 08

# Convert a specific list of files:
python generate_audiobook_cli.py ... --only 04,07,21

# Start from a given file and go to the end:
python generate_audiobook_cli.py ... --start 21
"""

import argparse
import os
import re
import sys
import random
import tempfile
import time
from pathlib import Path

import numpy as np
import torch
import soundfile as sf

# Allow MPS ops that aren't yet implemented to fall back to CPU silently.
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")

# ── Device detection ──────────────────────────────────────────────────────────
if torch.cuda.is_available():
    DEVICE = "cuda"
    DEVICE_LABEL = f"CUDA  ({torch.cuda.get_device_name(0)})"
elif torch.backends.mps.is_available():
    DEVICE = "mps"
    DEVICE_LABEL = "Apple Silicon GPU (MPS)"
else:
    DEVICE = "cpu"
    DEVICE_LABEL = "CPU"


# ── Text chunking (mirrors gradio_audiobook_app.py) ───────────────────────────
def split_into_chunks(text: str, max_chars: int = 230) -> list[tuple[str, bool]]:
    """
    Split text into (chunk_text, is_paragraph_end) pairs.
    Respects sentence boundaries; falls back to comma splits for long sentences.
    is_paragraph_end=True means the NEXT chunk starts a new paragraph
    → use a longer silence gap between them.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    paragraphs = re.split(r"\n{2,}", text.strip())
    sent_re = re.compile(r"(?<=[.!?])\s+")
    result: list[tuple[str, bool]] = []

    for p_idx, para in enumerate(paragraphs):
        para = " ".join(para.split())
        if not para:
            continue
        is_last_para = p_idx == len(paragraphs) - 1
        sentences = [s.strip() for s in sent_re.split(para) if s.strip()]
        current = ""

        for sentence in sentences:
            if len(sentence) > max_chars:
                if current:
                    result.append((current.strip(), False))
                    current = ""
                parts = [p.strip() for p in re.split(r"(?<=,)\s+", sentence) if p.strip()]
                sub = ""
                for part in parts:
                    if len(sub) + len(part) + 1 <= max_chars:
                        sub += (" " if sub else "") + part
                    else:
                        if sub:
                            result.append((sub.strip(), False))
                        sub = part
                if sub:
                    current = sub
            elif len(current) + len(sentence) + 1 <= max_chars:
                current += (" " if current else "") + sentence
            else:
                if current:
                    result.append((current.strip(), False))
                current = sentence

        if current:
            result.append((current.strip(), not is_last_para))

    return [(c, b) for c, b in result if c]


# ── Audio helpers ─────────────────────────────────────────────────────────────
def ensure_wav(audio_path: Path) -> Path:
    """
    Return the path to a WAV file.
    If the input is already WAV, return it as-is.
    Otherwise convert via torchaudio (handles MP3, M4A, FLAC, etc.)
    and write a temp file.
    """
    if audio_path.suffix.lower() == ".wav":
        return audio_path

    import torchaudio
    print(f"  Converting {audio_path.suffix} → WAV …", flush=True)
    waveform, sr = torchaudio.load(str(audio_path))
    tmp = Path(tempfile.mktemp(suffix=".wav"))
    torchaudio.save(str(tmp), waveform, sr)
    return tmp


def fmt_time(seconds: float) -> str:
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    return f"{h}h{m:02d}m{s:02d}s" if h else f"{m}m{s:02d}s"


# ── Per-chapter generation ────────────────────────────────────────────────────
def generate_chapter(
    model,
    script_path: Path,
    output_path: Path,
    chunk_size: int,
    sentence_silence: float,
    paragraph_silence: float,
    temperature: float,
    min_p: float,
    top_p: float,
    top_k: int,
    repetition_penalty: float,
) -> dict:
    """Generate WAV for one script file. Returns a result dict."""
    text = script_path.read_text(encoding="utf-8")
    chunks = split_into_chunks(text, max_chars=chunk_size)

    if not chunks:
        return {"ok": False, "reason": "no text chunks parsed"}

    total    = len(chunks)
    sent_sil = np.zeros(int(model.sr * sentence_silence), dtype=np.float32)
    para_sil = np.zeros(int(model.sr * paragraph_silence), dtype=np.float32)
    segments: list[np.ndarray] = []
    failed   = 0
    t0       = time.time()
    chunk_times: list[float] = []

    for i, (chunk, is_para_end) in enumerate(chunks):
        preview = chunk[:65] + ("…" if len(chunk) > 65 else "")
        # ETA estimate once we have at least one sample
        eta_str = ""
        if chunk_times:
            avg_t = sum(chunk_times) / len(chunk_times)
            eta   = avg_t * (total - i)
            eta_str = f"  ETA {fmt_time(eta)}"
        print(f"    chunk {i+1:3d}/{total}  {preview}{eta_str}", flush=True)

        ct0 = time.time()
        try:
            wav = model.generate(
                chunk,
                audio_prompt_path=None,   # conditionals already prepared
                temperature=temperature,
                min_p=min_p,
                top_p=top_p,
                top_k=top_k,
                repetition_penalty=repetition_penalty,
                norm_loudness=True,
            )
            segments.append(wav.squeeze(0).numpy().astype(np.float32))
            del wav  # release tensor immediately; don't wait for next loop iteration
            if i < total - 1:
                segments.append(para_sil if is_para_end else sent_sil)
            chunk_times.append(time.time() - ct0)
        except Exception as exc:
            print(f"    *** chunk {i+1} FAILED: {exc}", flush=True)
            failed += 1
            if i < total - 1:
                segments.append(sent_sil)
        finally:
            # Flush MPS cache so GPU memory doesn't accumulate across chunks
            if DEVICE == "mps":
                torch.mps.empty_cache()

    if not segments:
        return {"ok": False, "reason": "every chunk failed"}

    combined = np.concatenate(segments)
    segments.clear()  # free per-chunk arrays before writing
    sf.write(str(output_path), combined, model.sr)

    audio_dur = len(combined) / model.sr
    del combined  # free the full chapter array after writing
    wall_time = time.time() - t0
    rtf       = wall_time / max(audio_dur, 0.001)   # real-time factor (<1 = faster than real-time)

    return {
        "ok":      True,
        "chunks":  total,
        "failed":  failed,
        "audio_s": audio_dur,
        "wall_s":  wall_time,
        "rtf":     rtf,
    }


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser(
        description="Batch-convert audiobook script .txt files to WAV using Chatterbox Turbo TTS.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    # Required
    ap.add_argument("--scripts-dir", required=True, type=Path, metavar="DIR",
                    help="Folder containing numbered .txt script files")
    ap.add_argument("--reference", required=True, type=Path, metavar="AUDIO",
                    help="Reference voice file for cloning — MP3 or WAV, must be > 5 seconds")
    ap.add_argument("--output-dir", required=True, type=Path, metavar="DIR",
                    help="Folder where output .wav files are written")

    # File selection
    sel = ap.add_argument_group("file selection (mutually exclusive)")
    sel.add_argument("--start", type=str, default=None, metavar="PREFIX",
                     help="Start from the first file whose name begins with PREFIX (e.g. '21')")
    sel.add_argument("--end",   type=str, default=None, metavar="PREFIX",
                     help="Stop after the last file whose name begins with PREFIX (e.g. '31')")
    sel.add_argument("--only",  type=str, default=None, metavar="PREFIXES",
                     help="Comma-separated list of filename prefixes to process (e.g. '04,05,06')")
    ap.add_argument("--resume", action="store_true",
                    help="Skip files that already have a matching output WAV")

    # Generation settings
    gen = ap.add_argument_group("generation settings")
    gen.add_argument("--chunk-size",    type=int,   default=230,  metavar="N",
                     help="Max characters per TTS chunk")
    gen.add_argument("--sent-silence",  type=float, default=0.40, metavar="SEC",
                     help="Silence between sentences")
    gen.add_argument("--para-silence",  type=float, default=1.50, metavar="SEC",
                     help="Silence between paragraphs")
    gen.add_argument("--temperature",   type=float, default=0.8)
    gen.add_argument("--top-p",         type=float, default=0.95)
    gen.add_argument("--top-k",         type=int,   default=1000)
    gen.add_argument("--rep-penalty",   type=float, default=1.2,  dest="repetition_penalty")
    gen.add_argument("--min-p",         type=float, default=0.0)
    gen.add_argument("--seed",          type=int,   default=42,
                     help="Random seed for reproducible voice (0 = random each run)")

    args = ap.parse_args()

    # ── Validate ──────────────────────────────────────────────────────────────
    if not args.scripts_dir.is_dir():
        ap.error(f"--scripts-dir not found: {args.scripts_dir}")
    if not args.reference.exists():
        ap.error(f"--reference not found: {args.reference}")

    args.output_dir.mkdir(parents=True, exist_ok=True)

    # ── Collect script files ──────────────────────────────────────────────────
    all_scripts = sorted(args.scripts_dir.glob("*.txt"))
    if not all_scripts:
        ap.error(f"No .txt files found in {args.scripts_dir}")

    if args.only:
        prefixes = [p.strip() for p in args.only.split(",")]
        scripts = [f for f in all_scripts if any(f.name.startswith(p) for p in prefixes)]
    else:
        scripts = all_scripts
        if args.start:
            start_idx = next(
                (i for i, f in enumerate(scripts) if f.name >= args.start), 0
            )
            scripts = scripts[start_idx:]
        if args.end:
            end_idx = next(
                (i for i, f in enumerate(scripts) if f.name > args.end + "~"), len(scripts)
            )
            scripts = scripts[:end_idx]

    if not scripts:
        print("No matching script files. Check --start / --end / --only filters.")
        sys.exit(0)

    # ── Banner ────────────────────────────────────────────────────────────────
    bar = "═" * 60
    print(f"\n{bar}")
    print(f"  Chatterbox Audiobook Batch Generator")
    print(f"  Device    : {DEVICE_LABEL}")
    print(f"  Scripts   : {args.scripts_dir}  ({len(scripts)} files)")
    print(f"  Reference : {args.reference.name}")
    print(f"  Output    : {args.output_dir}")
    print(f"  Chunk size: {args.chunk_size} chars  |  "
          f"Silences: {args.sent_silence}s / {args.para_silence}s")
    print(f"{bar}\n")

    # ── Seed ─────────────────────────────────────────────────────────────────
    if args.seed != 0:
        torch.manual_seed(args.seed)
        random.seed(args.seed)
        np.random.seed(args.seed)

    # ── Load model (once) ─────────────────────────────────────────────────────
    from chatterbox.tts_turbo import ChatterboxTurboTTS
    print("Loading Chatterbox-Turbo model …", flush=True)
    t_load = time.time()
    model  = ChatterboxTurboTTS.from_pretrained(DEVICE)
    print(f"Model loaded in {time.time() - t_load:.1f}s\n", flush=True)

    # ── Prepare reference voice (once) ────────────────────────────────────────
    ref_wav = ensure_wav(args.reference)
    print(f"Preparing reference voice: {args.reference.name} …", flush=True)
    try:
        model.prepare_conditionals(str(ref_wav), norm_loudness=True)
    except AssertionError as exc:
        print(f"ERROR: {exc}")
        print("Tip: reference audio must be longer than 5 seconds.")
        sys.exit(1)
    except Exception as exc:
        print(f"ERROR loading reference audio: {exc}")
        sys.exit(1)
    print("Voice reference ready.\n", flush=True)

    # ── Process chapters ──────────────────────────────────────────────────────
    n_total       = len(scripts)
    n_ok          = 0
    n_skipped     = 0
    n_failed      = 0
    total_audio_s = 0.0
    total_wall_s  = 0.0
    failed_files: list[str] = []

    for file_idx, script_path in enumerate(scripts, 1):
        out_path = args.output_dir / script_path.with_suffix(".wav").name

        # Resume: skip if WAV already exists
        if args.resume and out_path.exists():
            print(f"[{file_idx:2d}/{n_total}] SKIP (already exists): {script_path.name}")
            n_skipped += 1
            continue

        print(f"[{file_idx:2d}/{n_total}] {script_path.name}", flush=True)
        result = generate_chapter(
            model             = model,
            script_path       = script_path,
            output_path       = out_path,
            chunk_size        = args.chunk_size,
            sentence_silence  = args.sent_silence,
            paragraph_silence = args.para_silence,
            temperature       = args.temperature,
            min_p             = args.min_p,
            top_p             = args.top_p,
            top_k             = args.top_k,
            repetition_penalty= args.repetition_penalty,
        )

        if result["ok"]:
            n_ok          += 1
            total_audio_s += result["audio_s"]
            total_wall_s  += result["wall_s"]
            ok_chunks      = result["chunks"] - result["failed"]
            print(
                f"    done  {result['audio_s']/60:.1f} min audio  |  "
                f"{result['wall_s']:.0f}s wall  |  "
                f"RTF {result['rtf']:.2f}x  |  "
                f"{ok_chunks}/{result['chunks']} chunks ok\n",
                flush=True,
            )
        else:
            n_failed += 1
            failed_files.append(script_path.name)
            print(f"    FAILED: {result.get('reason', 'unknown error')}\n", flush=True)

    # ── Final summary ─────────────────────────────────────────────────────────
    print(f"\n{bar}")
    print(f"  DONE")
    print(f"  Generated : {n_ok} file(s)  ({total_audio_s/60:.1f} min of audio)")
    print(f"  Skipped   : {n_skipped} file(s)")
    print(f"  Failed    : {n_failed} file(s)")
    if total_wall_s > 0:
        print(f"  Wall time : {fmt_time(total_wall_s)}  "
              f"(avg RTF {total_wall_s/max(total_audio_s,0.001):.2f}x)")
    print(f"  Output    : {args.output_dir}")
    if failed_files:
        print(f"\n  Failed files:")
        for f in failed_files:
            print(f"    {f}")
    print(f"{bar}\n")


if __name__ == "__main__":
    main()
