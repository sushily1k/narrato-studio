#!/usr/bin/env python3
"""
Narrato — Unified Audiobook Studio CLI
=======================================

A multi-subcommand CLI for local-first audiobook production.

Subcommands
-----------
  languages        List all 23 supported languages
  translate        Translate script files (NLLB-200, fully local)
  generate         Convert script .txt files to WAV audio
  run              Full pipeline: translate (optional) → generate audio
  download-models  Download all model weights

Usage examples
--------------
  python narrato_cli.py languages
  python narrato_cli.py translate --input scripts/ --target fr --output scripts_fr/
  python narrato_cli.py generate  --scripts-dir scripts/ --reference voice.mp3 --output-dir wav/
  python narrato_cli.py run       --input manuscript.txt --reference voice.mp3 --output out/
  python narrato_cli.py download-models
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

# ── Device detection ───────────────────────────────────────────────────────────
if torch.cuda.is_available():
    DEVICE = "cuda"
    DEVICE_LABEL = f"CUDA  ({torch.cuda.get_device_name(0)})"
elif torch.backends.mps.is_available():
    DEVICE = "mps"
    DEVICE_LABEL = "Apple Silicon GPU (MPS)"
else:
    DEVICE = "cpu"
    DEVICE_LABEL = "CPU"

# ── Language tables ────────────────────────────────────────────────────────────
SUPPORTED_LANGUAGES = {
    "ar": "Arabic",     "da": "Danish",    "de": "German",
    "el": "Greek",      "en": "English",   "es": "Spanish",
    "fi": "Finnish",    "fr": "French",    "he": "Hebrew",
    "hi": "Hindi",      "it": "Italian",   "ja": "Japanese",
    "ko": "Korean",     "ms": "Malay",     "nl": "Dutch",
    "no": "Norwegian",  "pl": "Polish",    "pt": "Portuguese",
    "ru": "Russian",    "sv": "Swedish",   "sw": "Swahili",
    "tr": "Turkish",    "zh": "Chinese",
}

NLLB_CODES = {
    "ar": "arb_Arab", "da": "dan_Latn", "de": "deu_Latn",
    "el": "ell_Grek", "en": "eng_Latn", "es": "spa_Latn",
    "fi": "fin_Latn", "fr": "fra_Latn", "he": "heb_Hebr",
    "hi": "hin_Deva", "it": "ita_Latn", "ja": "jpn_Jpan",
    "ko": "kor_Hang", "ms": "zsm_Latn", "nl": "nld_Latn",
    "no": "nob_Latn", "pl": "pol_Latn", "pt": "por_Latn",
    "ru": "rus_Cyrl", "sv": "swe_Latn", "sw": "swh_Latn",
    "tr": "tur_Latn", "zh": "zho_Hans",
}

# ── Shared helpers ─────────────────────────────────────────────────────────────

def banner(title: str, fields: list[tuple[str, str]] = None, width: int = 60) -> None:
    """Print a bordered banner with optional key→value fields."""
    bar = "═" * width
    print(f"\n{bar}")
    print(f"  {title}")
    print(f"  Device    : {DEVICE_LABEL}")
    if fields:
        for label, value in fields:
            print(f"  {label:<10}: {value}")
    print(f"{bar}\n")


def fmt_time(seconds: float) -> str:
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    return f"{h}h{m:02d}m{s:02d}s" if h else f"{m}m{s:02d}s"


def ensure_wav(audio_path: Path) -> Path:
    """Return a WAV path. Converts MP3/M4A/FLAC via torchaudio if needed."""
    if audio_path.suffix.lower() == ".wav":
        return audio_path

    import torchaudio
    print(f"  Converting {audio_path.suffix} → WAV …", flush=True)
    waveform, sr = torchaudio.load(str(audio_path))
    tmp = Path(tempfile.mktemp(suffix=".wav"))
    torchaudio.save(str(tmp), waveform, sr)
    return tmp


def split_into_chunks(text: str, max_chars: int = 230) -> list:
    """
    Split text into (chunk_text, is_paragraph_end) pairs.
    Respects sentence boundaries; falls back to comma splits for long sentences.
    is_paragraph_end=True means the NEXT chunk starts a new paragraph
    → use a longer silence gap between them.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    paragraphs = re.split(r"\n{2,}", text.strip())
    sent_re = re.compile(r"(?<=[.!?])\s+")
    result = []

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


# ── Per-chapter generation ─────────────────────────────────────────────────────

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
    model_type: str = "turbo",
    language_id: str = "en",
) -> dict:
    """Generate WAV for one script file. Returns a result dict."""
    text = script_path.read_text(encoding="utf-8")
    chunks = split_into_chunks(text, max_chars=chunk_size)

    if not chunks:
        return {"ok": False, "reason": "no text chunks parsed"}

    total    = len(chunks)
    sent_sil = np.zeros(int(model.sr * sentence_silence), dtype=np.float32)
    para_sil = np.zeros(int(model.sr * paragraph_silence), dtype=np.float32)
    segments = []
    failed   = 0
    t0       = time.time()
    chunk_times = []

    for i, (chunk, is_para_end) in enumerate(chunks):
        preview = chunk[:65] + ("…" if len(chunk) > 65 else "")
        eta_str = ""
        if chunk_times:
            avg_t = sum(chunk_times) / len(chunk_times)
            eta   = avg_t * (total - i)
            eta_str = f"  ETA {fmt_time(eta)}"
        print(f"    chunk {i+1:3d}/{total}  {preview}{eta_str}", flush=True)

        ct0 = time.time()
        try:
            if model_type == "multilingual":
                wav = model.generate(
                    chunk,
                    language_id=language_id,
                    temperature=temperature,
                    repetition_penalty=repetition_penalty,
                    min_p=0.05,
                    top_p=1.0,
                )
            else:
                wav = model.generate(
                    chunk,
                    audio_prompt_path=None,
                    temperature=temperature,
                    min_p=min_p,
                    top_p=top_p,
                    top_k=top_k,
                    repetition_penalty=repetition_penalty,
                    norm_loudness=True,
                )
            segments.append(wav.squeeze(0).numpy().astype(np.float32))
            del wav
            if i < total - 1:
                segments.append(para_sil if is_para_end else sent_sil)
            chunk_times.append(time.time() - ct0)
        except Exception as exc:
            print(f"    *** chunk {i+1} FAILED: {exc}", flush=True)
            failed += 1
            if i < total - 1:
                segments.append(sent_sil)
        finally:
            if DEVICE == "mps":
                torch.mps.empty_cache()

    if not segments:
        return {"ok": False, "reason": "every chunk failed"}

    combined = np.concatenate(segments)
    segments.clear()
    sf.write(str(output_path), combined, model.sr)

    audio_dur = len(combined) / model.sr
    del combined
    wall_time = time.time() - t0
    rtf       = wall_time / max(audio_dur, 0.001)

    return {
        "ok":      True,
        "chunks":  total,
        "failed":  failed,
        "audio_s": audio_dur,
        "wall_s":  wall_time,
        "rtf":     rtf,
    }


# ── Translation helpers ────────────────────────────────────────────────────────

def load_nllb_model(device: str):
    """Load NLLB-200-distilled-600M. Returns (tokenizer, model) or raises SystemExit."""
    model_name = "facebook/nllb-200-distilled-600M"
    try:
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
    except ImportError:
        print("ERROR: 'transformers' library not installed.")
        print("  Install with: pip install transformers sentencepiece")
        sys.exit(1)

    # First check if already cached (local_files_only is faster and avoids network)
    try:
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
        tokenizer = AutoTokenizer.from_pretrained(model_name, local_files_only=True)
        model = AutoModelForSeq2SeqLM.from_pretrained(model_name, local_files_only=True)
    except Exception:
        print(f"NLLB model not found in local cache. Downloading {model_name} …")
        print("  (This is a ~1.2 GB one-time download.)\n")
        try:
            tokenizer = AutoTokenizer.from_pretrained(model_name)
            model = AutoModelForSeq2SeqLM.from_pretrained(model_name)
        except Exception as exc:
            print(f"ERROR: Could not download NLLB model: {exc}")
            print("  Check your internet connection or run: narrato_cli.py download-models --nllb")
            sys.exit(1)

    model = model.to(device)
    return tokenizer, model


def translate_paragraph(para: str, tokenizer, model, src_nllb: str, tgt_nllb: str, device: str) -> str:
    """Translate one paragraph string. Returns translated string."""
    if not para.strip():
        return para
    inputs = tokenizer(
        para,
        return_tensors="pt",
        src_lang=src_nllb,
        truncation=True,
        max_length=400,
        padding=True,
    ).to(device)
    out = model.generate(
        **inputs,
        forced_bos_token_id=tokenizer.convert_tokens_to_ids(tgt_nllb),
        max_length=512,
        num_beams=4,
    )
    return tokenizer.batch_decode(out, skip_special_tokens=True)[0]


def translate_files(
    input_dir: Path,
    output_dir: Path,
    source: str,
    target: str,
    resume: bool,
    device: str,
) -> tuple:
    """
    Translate all .txt files in input_dir from source→target language.
    Returns (n_ok, n_skipped, n_failed, failed_files).
    """
    src_nllb = NLLB_CODES[source]
    tgt_nllb = NLLB_CODES[target]

    txt_files = sorted(input_dir.glob("*.txt"))
    if not txt_files:
        print(f"No .txt files found in {input_dir}")
        return 0, 0, 0, []

    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Loading NLLB translation model …", flush=True)
    t_load = time.time()
    tokenizer, nllb_model = load_nllb_model(device)
    print(f"Translation model loaded in {time.time() - t_load:.1f}s\n", flush=True)

    n_ok = n_skipped = n_failed = 0
    failed_files = []

    for file_idx, txt_path in enumerate(txt_files, 1):
        out_path = output_dir / txt_path.name

        if resume and out_path.exists():
            print(f"[{file_idx:2d}/{len(txt_files)}] SKIP (already exists): {txt_path.name}")
            n_skipped += 1
            continue

        print(f"[{file_idx:2d}/{len(txt_files)}] {txt_path.name}", flush=True)
        t0 = time.time()

        try:
            text = txt_path.read_text(encoding="utf-8")
            paragraphs = text.split("\n\n")
            translated_paras = []
            for para in paragraphs:
                if para.strip():
                    translated_paras.append(translate_paragraph(para, tokenizer, nllb_model, src_nllb, tgt_nllb, device))
                else:
                    translated_paras.append("")
            result_text = "\n\n".join(translated_paras)
            out_path.write_text(result_text, encoding="utf-8")
            elapsed = time.time() - t0
            char_count = len(text)
            print(f"    done ({elapsed:.1f}s, {char_count} chars)\n", flush=True)
            n_ok += 1
        except Exception as exc:
            print(f"    FAILED: {exc}\n", flush=True)
            n_failed += 1
            failed_files.append(txt_path.name)

    return n_ok, n_skipped, n_failed, failed_files


# ── Script splitting helper ────────────────────────────────────────────────────

def split_manuscript_to_chapters(manuscript_path: Path, output_dir: Path) -> list:
    """
    Split a single .txt manuscript into per-chapter .txt files by '## ' headings.
    Returns list of generated Path objects.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    text = manuscript_path.read_text(encoding="utf-8")

    # Split on '## ' headings
    parts = re.split(r"(?m)^(## .+)$", text)
    chapters = []

    if len(parts) <= 1:
        # No headings — treat as single chapter
        out = output_dir / "00_chapter.txt"
        out.write_text(text.strip(), encoding="utf-8")
        chapters.append(out)
        return chapters

    # parts alternates: [preamble, heading1, body1, heading2, body2, ...]
    preamble = parts[0].strip()
    if preamble:
        out = output_dir / "00_preamble.txt"
        out.write_text(preamble, encoding="utf-8")
        chapters.append(out)

    idx = 1
    chapter_num = 1
    while idx < len(parts) - 1:
        heading = parts[idx].strip()
        body    = parts[idx + 1].strip()
        content = heading + "\n\n" + body if body else heading
        out = output_dir / f"{chapter_num:02d}_{re.sub(r'[^a-zA-Z0-9_]', '_', heading[:40]).strip('_')}.txt"
        out.write_text(content, encoding="utf-8")
        chapters.append(out)
        chapter_num += 1
        idx += 2

    return chapters


# ══════════════════════════════════════════════════════════════════════════════
# Subcommand implementations
# ══════════════════════════════════════════════════════════════════════════════

def cmd_languages(args):
    """List all 23 supported languages."""
    print(f"\nSupported languages ({len(SUPPORTED_LANGUAGES)}):")
    for code, name in sorted(SUPPORTED_LANGUAGES.items()):
        print(f"  {code:<4}{name}")
    print()


def cmd_translate(args):
    """Translate script .txt files from one language to another."""
    input_dir  = Path(args.input)
    output_dir = Path(args.output)
    source = args.source
    target = args.target

    if not input_dir.is_dir():
        print(f"ERROR: --input not found or not a directory: {input_dir}")
        sys.exit(1)
    if source not in SUPPORTED_LANGUAGES:
        print(f"ERROR: --source '{source}' not in supported languages. Run 'languages' to see the list.")
        sys.exit(1)
    if target not in SUPPORTED_LANGUAGES:
        print(f"ERROR: --target '{target}' not in supported languages. Run 'languages' to see the list.")
        sys.exit(1)
    if source == target:
        print(f"ERROR: --source and --target must be different.")
        sys.exit(1)

    banner(
        "Narrato — Translation",
        fields=[
            ("Source",  f"{source}  ({SUPPORTED_LANGUAGES[source]})"),
            ("Target",  f"{target}  ({SUPPORTED_LANGUAGES[target]})"),
            ("Input",   str(input_dir)),
            ("Output",  str(output_dir)),
            ("Resume",  "yes" if args.resume else "no"),
        ],
    )

    n_ok, n_skipped, n_failed, failed_files = translate_files(
        input_dir=input_dir,
        output_dir=output_dir,
        source=source,
        target=target,
        resume=args.resume,
        device=DEVICE,
    )

    bar = "═" * 60
    print(f"\n{bar}")
    print(f"  TRANSLATION COMPLETE")
    print(f"  Translated : {n_ok} file(s)")
    print(f"  Skipped    : {n_skipped} file(s)")
    print(f"  Failed     : {n_failed} file(s)")
    print(f"  Output     : {output_dir}")
    if failed_files:
        print(f"\n  Failed files:")
        for f in failed_files:
            print(f"    {f}")
    print(f"{bar}\n")


def cmd_generate(args):
    """Convert script .txt files to WAV audio."""
    scripts_dir = Path(args.scripts_dir)
    output_dir  = Path(args.output_dir)
    reference   = Path(args.reference)

    if not scripts_dir.is_dir():
        print(f"ERROR: --scripts-dir not found: {scripts_dir}")
        sys.exit(1)
    if not reference.exists():
        print(f"ERROR: --reference not found: {reference}")
        sys.exit(1)
    if args.language not in SUPPORTED_LANGUAGES:
        print(f"ERROR: --language '{args.language}' not recognised. Run 'languages' to see the list.")
        sys.exit(1)

    output_dir.mkdir(parents=True, exist_ok=True)

    # ── Collect & filter script files ─────────────────────────────────────────
    all_scripts = sorted(scripts_dir.glob("*.txt"))
    if not all_scripts:
        print(f"ERROR: No .txt files found in {scripts_dir}")
        sys.exit(1)

    if args.only:
        prefixes = [p.strip() for p in args.only.split(",")]
        scripts = [f for f in all_scripts if any(f.name.startswith(p) for p in prefixes)]
    else:
        scripts = list(all_scripts)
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

    model_label = {
        "turbo":        "Chatterbox-Turbo",
        "standard":     "Chatterbox-Standard",
        "multilingual": "Chatterbox-Multilingual",
    }.get(args.model, args.model)

    banner(
        "Narrato — Audio Generation",
        fields=[
            ("Model",     f"{model_label}"),
            ("Language",  f"{args.language}  ({SUPPORTED_LANGUAGES.get(args.language, '?')})"),
            ("Scripts",   f"{scripts_dir}  ({len(scripts)} files)"),
            ("Reference", reference.name),
            ("Output",    str(output_dir)),
            ("Chunks",    f"{args.chunk_size} chars  |  silence {args.sent_silence}s / {args.para_silence}s"),
        ],
    )

    # ── Seed ──────────────────────────────────────────────────────────────────
    if args.seed != 0:
        torch.manual_seed(args.seed)
        random.seed(args.seed)
        np.random.seed(args.seed)

    # ── Load model ─────────────────────────────────────────────────────────────
    print(f"Loading {model_label} …", flush=True)
    t_load = time.time()
    if args.model == "turbo":
        from chatterbox.tts_turbo import ChatterboxTurboTTS
        model = ChatterboxTurboTTS.from_pretrained(DEVICE)
    elif args.model == "standard":
        from chatterbox.tts import ChatterboxTTS
        model = ChatterboxTTS.from_pretrained(DEVICE)
    elif args.model == "multilingual":
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        model = ChatterboxMultilingualTTS.from_pretrained(DEVICE)
    else:
        print(f"ERROR: Unknown --model '{args.model}'. Choose turbo, standard, or multilingual.")
        sys.exit(1)
    print(f"Model loaded in {time.time() - t_load:.1f}s\n", flush=True)

    # ── Prepare reference voice ────────────────────────────────────────────────
    ref_wav = ensure_wav(reference)
    print(f"Preparing reference voice: {reference.name} …", flush=True)
    try:
        if args.model == "multilingual":
            model.prepare_conditionals(str(ref_wav))
        else:
            model.prepare_conditionals(str(ref_wav), norm_loudness=True)
    except AssertionError as exc:
        print(f"ERROR: {exc}")
        print("Tip: reference audio must be longer than 5 seconds.")
        sys.exit(1)
    except Exception as exc:
        print(f"ERROR loading reference audio: {exc}")
        sys.exit(1)
    print("Voice reference ready.\n", flush=True)

    # ── Process chapters ───────────────────────────────────────────────────────
    n_total       = len(scripts)
    n_ok          = 0
    n_skipped     = 0
    n_failed      = 0
    total_audio_s = 0.0
    total_wall_s  = 0.0
    failed_files  = []

    for file_idx, script_path in enumerate(scripts, 1):
        out_path = output_dir / script_path.with_suffix(".wav").name

        if args.resume and out_path.exists():
            print(f"[{file_idx:2d}/{n_total}] SKIP (already exists): {script_path.name}")
            n_skipped += 1
            continue

        print(f"[{file_idx:2d}/{n_total}] {script_path.name}", flush=True)
        result = generate_chapter(
            model=model,
            script_path=script_path,
            output_path=out_path,
            chunk_size=args.chunk_size,
            sentence_silence=args.sent_silence,
            paragraph_silence=args.para_silence,
            temperature=args.temperature,
            min_p=args.min_p,
            top_p=args.top_p,
            top_k=args.top_k,
            repetition_penalty=args.repetition_penalty,
            model_type=args.model,
            language_id=args.language,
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

    bar = "═" * 60
    print(f"\n{bar}")
    print(f"  DONE")
    print(f"  Generated : {n_ok} file(s)  ({total_audio_s/60:.1f} min of audio)")
    print(f"  Skipped   : {n_skipped} file(s)")
    print(f"  Failed    : {n_failed} file(s)")
    if total_wall_s > 0:
        print(f"  Wall time : {fmt_time(total_wall_s)}  "
              f"(avg RTF {total_wall_s/max(total_audio_s, 0.001):.2f}x)")
    print(f"  Output    : {output_dir}")
    if failed_files:
        print(f"\n  Failed files:")
        for f in failed_files:
            print(f"    {f}")
    print(f"{bar}\n")


def cmd_run(args):
    """Full pipeline: (optional translate) → generate audio."""
    input_path  = Path(args.input)
    reference   = Path(args.reference)
    output_root = Path(args.output)

    if not input_path.exists():
        print(f"ERROR: --input not found: {input_path}")
        sys.exit(1)
    if not reference.exists():
        print(f"ERROR: --reference not found: {reference}")
        sys.exit(1)

    source_lang = args.source_lang
    target_lang = args.target_lang

    if source_lang and source_lang not in SUPPORTED_LANGUAGES:
        print(f"ERROR: --source-lang '{source_lang}' not recognised.")
        sys.exit(1)
    if target_lang and target_lang not in SUPPORTED_LANGUAGES:
        print(f"ERROR: --target-lang '{target_lang}' not recognised.")
        sys.exit(1)

    output_root.mkdir(parents=True, exist_ok=True)

    do_translate = bool(target_lang) and not args.skip_translate

    banner(
        "Narrato — Full Pipeline",
        fields=[
            ("Input",      str(input_path)),
            ("Reference",  reference.name),
            ("Output",     str(output_root)),
            ("Translate",  f"{source_lang} → {target_lang}" if do_translate else "no"),
            ("Model",      args.model),
        ],
    )

    # ── Step 1: resolve script files ───────────────────────────────────────────
    scripts_dir_raw = output_root / "scripts_original"

    if input_path.is_dir():
        scripts_dir_raw = input_path
    else:
        # It's a single .txt manuscript — split into chapters
        print(f"Splitting manuscript into chapters …", flush=True)
        chapters = split_manuscript_to_chapters(input_path, scripts_dir_raw)
        print(f"  {len(chapters)} chapter(s) extracted to {scripts_dir_raw}\n", flush=True)

    # ── Step 2: translate (optional) ──────────────────────────────────────────
    if do_translate:
        scripts_dir_for_gen = output_root / f"scripts_{target_lang}"
        print(f"Translating scripts: {source_lang} → {target_lang} …\n", flush=True)
        n_ok, n_skipped, n_failed, failed = translate_files(
            input_dir=scripts_dir_raw,
            output_dir=scripts_dir_for_gen,
            source=source_lang,
            target=target_lang,
            resume=args.resume,
            device=DEVICE,
        )
        if n_failed > 0 and n_ok == 0:
            print(f"ERROR: All translation files failed. Aborting.")
            sys.exit(1)
        print(f"Translation step complete: {n_ok} ok, {n_skipped} skipped, {n_failed} failed.\n")
    else:
        scripts_dir_for_gen = scripts_dir_raw

    # ── Step 3: determine model ────────────────────────────────────────────────
    effective_model = args.model
    if do_translate and args.model == "turbo":
        # Auto-upgrade to multilingual when translating
        effective_model = "multilingual"
        print(f"Note: auto-selecting 'multilingual' model for target language '{target_lang}'.\n")

    effective_language = target_lang if do_translate else (source_lang or "en")

    # ── Step 4: generate audio ─────────────────────────────────────────────────
    wav_dir = output_root / "wav"

    # Build a synthetic args namespace for cmd_generate
    class GenerateArgs:
        pass

    gen_args = GenerateArgs()
    gen_args.scripts_dir      = str(scripts_dir_for_gen)
    gen_args.reference        = str(reference)
    gen_args.output_dir       = str(wav_dir)
    gen_args.model            = effective_model
    gen_args.language         = effective_language
    gen_args.resume           = args.resume
    gen_args.start            = None
    gen_args.end              = None
    gen_args.only             = None
    gen_args.chunk_size       = 230
    gen_args.sent_silence     = 0.40
    gen_args.para_silence     = 1.50
    gen_args.temperature      = 0.8
    gen_args.top_p            = 0.95
    gen_args.top_k            = 1000
    gen_args.repetition_penalty = 1.2
    gen_args.min_p            = 0.0
    gen_args.seed             = 42

    cmd_generate(gen_args)


def cmd_download_models(args):
    """Download model weights that aren't already cached."""
    do_all = not (args.nllb or args.turbo or args.standard or args.multilingual_tts)

    banner("Narrato — Model Downloader")

    if do_all or args.nllb:
        print("─── NLLB-200 Translation Model ───────────────────────────────")
        print("Checking facebook/nllb-200-distilled-600M …", flush=True)
        try:
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
            tokenizer = AutoTokenizer.from_pretrained(
                "facebook/nllb-200-distilled-600M", local_files_only=True
            )
            AutoModelForSeq2SeqLM.from_pretrained(
                "facebook/nllb-200-distilled-600M", local_files_only=True
            )
            print("  Already cached. Skipping.\n")
        except Exception:
            print("  Downloading (~1.2 GB) …", flush=True)
            t0 = time.time()
            try:
                from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
                AutoTokenizer.from_pretrained("facebook/nllb-200-distilled-600M")
                AutoModelForSeq2SeqLM.from_pretrained("facebook/nllb-200-distilled-600M")
                print(f"  Downloaded in {time.time() - t0:.0f}s.\n")
            except Exception as exc:
                print(f"  ERROR: {exc}\n")

    if do_all or args.turbo:
        print("─── Chatterbox-Turbo TTS ─────────────────────────────────────")
        print("Checking ChatterboxTurboTTS …", flush=True)
        t0 = time.time()
        try:
            from chatterbox.tts_turbo import ChatterboxTurboTTS
            ChatterboxTurboTTS.from_pretrained(DEVICE)
            print(f"  Downloaded / verified in {time.time() - t0:.0f}s.\n")
        except Exception as exc:
            print(f"  ERROR: {exc}\n")

    if do_all or args.standard:
        print("─── Chatterbox-Standard TTS ──────────────────────────────────")
        print("Checking ChatterboxTTS …", flush=True)
        t0 = time.time()
        try:
            from chatterbox.tts import ChatterboxTTS
            ChatterboxTTS.from_pretrained(DEVICE)
            print(f"  Downloaded / verified in {time.time() - t0:.0f}s.\n")
        except Exception as exc:
            print(f"  ERROR: {exc}\n")

    if do_all or args.multilingual_tts:
        print("─── Chatterbox-Multilingual TTS ──────────────────────────────")
        print("Checking ChatterboxMultilingualTTS …", flush=True)
        t0 = time.time()
        try:
            from chatterbox.mtl_tts import ChatterboxMultilingualTTS
            ChatterboxMultilingualTTS.from_pretrained(DEVICE)
            print(f"  Downloaded / verified in {time.time() - t0:.0f}s.\n")
        except Exception as exc:
            print(f"  ERROR: {exc}\n")

    print("Model download step complete.\n")


# ══════════════════════════════════════════════════════════════════════════════
# Argument parser
# ══════════════════════════════════════════════════════════════════════════════

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="narrato_cli.py",
        description=(
            "Narrato — Local-first Audiobook Studio\n"
            "\n"
            "Subcommands:\n"
            "  languages        List all 23 supported languages\n"
            "  translate        Translate script files (NLLB-200, fully local)\n"
            "  generate         Convert script .txt files to WAV audio\n"
            "  run              Full pipeline: translate (optional) → generate audio\n"
            "  download-models  Pre-download model weights\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    sub = ap.add_subparsers(dest="command", metavar="<command>")
    sub.required = True

    # ── languages ─────────────────────────────────────────────────────────────
    sub.add_parser(
        "languages",
        help="List all 23 supported languages",
        description="List all languages supported for translation and multilingual TTS.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # ── translate ─────────────────────────────────────────────────────────────
    p_tr = sub.add_parser(
        "translate",
        help="Translate .txt script files using NLLB-200 (fully local)",
        description=(
            "Translate a folder of .txt script files from one language to another\n"
            "using Meta's NLLB-200-distilled-600M model — no cloud API required.\n"
            "\n"
            "Example:\n"
            "  python narrato_cli.py translate \\\n"
            "      --input scripts/ --source en --target fr --output scripts_fr/"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p_tr.add_argument("--input",   required=True,  metavar="DIR",
                      help="Folder containing source .txt files")
    p_tr.add_argument("--source",  default="en",   metavar="ISO",
                      help="Source language code (default: en)")
    p_tr.add_argument("--target",  required=True,  metavar="ISO",
                      help="Target language code — required (run 'languages' to list codes)")
    p_tr.add_argument("--output",  required=True,  metavar="DIR",
                      help="Folder where translated .txt files are written")
    p_tr.add_argument("--resume",  action="store_true",
                      help="Skip files that already exist in the output folder")

    # ── generate ───────────────────────────────────────────────────────────────
    p_gen = sub.add_parser(
        "generate",
        help="Convert .txt script files to WAV audio",
        description=(
            "Batch-convert numbered audiobook script .txt files to WAV audio.\n"
            "The TTS model and reference voice are loaded once and reused for every chapter.\n"
            "\n"
            "Examples:\n"
            "  python narrato_cli.py generate \\\n"
            "      --scripts-dir scripts/ --reference voice.mp3 --output-dir wav/\n"
            "\n"
            "  # Multilingual (requires translated scripts):\n"
            "  python narrato_cli.py generate \\\n"
            "      --scripts-dir scripts_fr/ --reference voice.mp3 --output-dir wav_fr/ \\\n"
            "      --model multilingual --language fr"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p_gen.add_argument("--scripts-dir", required=True, type=Path, metavar="DIR",
                       help="Folder containing numbered .txt script files")
    p_gen.add_argument("--reference",   required=True, type=Path, metavar="AUDIO",
                       help="Reference voice file for cloning (MP3 or WAV, >5 seconds)")
    p_gen.add_argument("--output-dir",  required=True, type=Path, metavar="DIR",
                       help="Folder where output .wav files are written")

    # Model selection
    mdl = p_gen.add_argument_group("model selection")
    mdl.add_argument("--model",    default="turbo",
                     choices=["turbo", "standard", "multilingual"],
                     help="TTS model variant (default: turbo)")
    mdl.add_argument("--language", default="en", metavar="ISO",
                     help="Language code — used by the multilingual model (default: en)")

    # File selection
    sel = p_gen.add_argument_group("file selection (mutually exclusive with --only)")
    sel.add_argument("--start",  default=None, metavar="PREFIX",
                     help="Start from file whose name begins with PREFIX (e.g. '21')")
    sel.add_argument("--end",    default=None, metavar="PREFIX",
                     help="Stop after file whose name begins with PREFIX (e.g. '31')")
    sel.add_argument("--only",   default=None, metavar="PREFIXES",
                     help="Comma-separated filename prefixes to process (e.g. '04,05,06')")
    p_gen.add_argument("--resume", action="store_true",
                       help="Skip files that already have a matching output WAV")

    # Generation tuning
    gen = p_gen.add_argument_group("generation settings")
    gen.add_argument("--chunk-size",   type=int,   default=230,  metavar="N",
                     help="Max characters per TTS chunk (default: 230)")
    gen.add_argument("--sent-silence", type=float, default=0.40, metavar="SEC",
                     help="Silence (s) between sentences (default: 0.40)")
    gen.add_argument("--para-silence", type=float, default=1.50, metavar="SEC",
                     help="Silence (s) between paragraphs (default: 1.50)")
    gen.add_argument("--temperature",  type=float, default=0.8,
                     help="Sampling temperature (default: 0.8)")
    gen.add_argument("--top-p",        type=float, default=0.95)
    gen.add_argument("--top-k",        type=int,   default=1000)
    gen.add_argument("--rep-penalty",  type=float, default=1.2, dest="repetition_penalty",
                     help="Repetition penalty (default: 1.2)")
    gen.add_argument("--min-p",        type=float, default=0.0)
    gen.add_argument("--seed",         type=int,   default=42,
                     help="Random seed for reproducibility (0 = random each run)")

    # ── run ────────────────────────────────────────────────────────────────────
    p_run = sub.add_parser(
        "run",
        help="Full pipeline: translate (optional) → generate audio",
        description=(
            "Full end-to-end pipeline: optionally translate scripts, then generate WAV audio.\n"
            "\n"
            "Examples:\n"
            "  # English-only (no translation):\n"
            "  python narrato_cli.py run \\\n"
            "      --input manuscript.txt --reference voice.mp3 --output out/\n"
            "\n"
            "  # Translate from English to French, then generate:\n"
            "  python narrato_cli.py run \\\n"
            "      --input scripts/ --reference voice.mp3 --output out/ \\\n"
            "      --target-lang fr --source-lang en"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p_run.add_argument("--input",         required=True, metavar="PATH",
                       help="Manuscript .txt file OR folder of .txt chapter files")
    p_run.add_argument("--reference",     required=True, metavar="AUDIO",
                       help="Reference voice file for cloning (MP3 or WAV, >5 seconds)")
    p_run.add_argument("--output",        required=True, metavar="DIR",
                       help="Root output directory; sub-folders created automatically")
    p_run.add_argument("--source-lang",   default="en", metavar="ISO",
                       help="Source language code (default: en)")
    p_run.add_argument("--target-lang",   default=None, metavar="ISO",
                       help="Target language code — if set, translation step runs")
    p_run.add_argument("--model",         default="turbo",
                       choices=["turbo", "standard", "multilingual"],
                       help="TTS model (default: turbo; auto-set to multilingual if --target-lang given)")
    p_run.add_argument("--skip-translate", action="store_true",
                       help="Generate from original scripts even if --target-lang is set")
    p_run.add_argument("--resume",         action="store_true",
                       help="Skip already-processed files in both translate and generate steps")

    # ── download-models ───────────────────────────────────────────────────────
    p_dl = sub.add_parser(
        "download-models",
        help="Pre-download model weights to local cache",
        description=(
            "Download all (or selected) model weights to the local HuggingFace cache.\n"
            "With no flags, downloads everything.\n"
            "\n"
            "Example:\n"
            "  python narrato_cli.py download-models --nllb --turbo"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p_dl.add_argument("--nllb",            action="store_true",
                      help="Download NLLB-200-distilled-600M (translation model)")
    p_dl.add_argument("--turbo",           action="store_true",
                      help="Download Chatterbox-Turbo TTS model")
    p_dl.add_argument("--standard",        action="store_true",
                      help="Download Chatterbox-Standard TTS model")
    p_dl.add_argument("--multilingual-tts", action="store_true", dest="multilingual_tts",
                      help="Download Chatterbox-Multilingual TTS model")

    return ap


# ── Entry point ────────────────────────────────────────────────────────────────

def main():
    ap = build_parser()
    args = ap.parse_args()

    dispatch = {
        "languages":       cmd_languages,
        "translate":       cmd_translate,
        "generate":        cmd_generate,
        "run":             cmd_run,
        "download-models": cmd_download_models,
    }

    fn = dispatch.get(args.command)
    if fn is None:
        ap.print_help()
        sys.exit(1)
    fn(args)


if __name__ == "__main__":
    main()
