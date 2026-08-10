"""
Narrato v2 API Router

Full REST API for the Narrato audiobook pipeline:
  1. Ingest & Cleanup  — POST /v2/ingest*
  2. Review & Edit     — GET/PUT /v2/chapters*
  3. Generate          — POST /v2/generate + job polling
  4. Repair & Export   — POST /v2/repair/* + /v2/export
  5. Voices & Watermark
"""

from __future__ import annotations

import asyncio
import io
import json
import re
import shutil
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
import torch
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from api.core.auth import User, get_current_user
from api.core.settings import settings
from api.core.storage import LocalStorage

router = APIRouter(prefix="/v2", tags=["v2"])

# ---------------------------------------------------------------------------
# Shared state
# ---------------------------------------------------------------------------

_chapters: dict[str, dict[str, Any]] = {}
_jobs: dict[str, dict[str, Any]] = {}
_project: dict[str, Any] = {
    "title": "",
    "source_file": "",
    "created_at": None,
    "output_dir": "",
}

_PROJECT_FILE = Path(".narrato_project.json")

# Project-level pronunciation lexicon — respellings applied to text at synthesis
# time so names/jargon are read correctly, without altering the visible script.
# Each rule: {"from": str, "to": str, "whole_word": bool, "match_case": bool}.
_pronunciations: list[dict[str, Any]] = []

# Storage abstraction (v1: local file system). Swap LocalStorage → S3Storage for
# v2 cloud. Job state is held in the _jobs dict below (single source of truth);
# the JobQueue abstraction in api/core/queue.py is reserved for the v2 Redis swap.
_storage = LocalStorage(settings.output_dir)

# Injected from api/main.py startup
_MODEL = None
_VOICES_DIR: Path = Path("voices")
_DEVICE: str = "cpu"
_LOADED_MODELS: dict[str, Any] = {}  # model_id → loaded model instance

# ---------------------------------------------------------------------------
# Model registry — describes all available Chatterbox model variants
# ---------------------------------------------------------------------------

MODEL_REGISTRY: dict[str, dict[str, Any]] = {
    "turbo": {
        "id": "turbo",
        "name": "Chatterbox Turbo",
        "description": "Fastest — English only. Best for long-form audiobooks.",
        "repo_id": "ResembleAI/chatterbox-turbo",
        "multilingual": False,
        "languages": {"en": "English"},
        "key_files": ["t3_turbo_v1.safetensors", "s3gen.safetensors", "ve.safetensors"],
    },
    "standard": {
        "id": "standard",
        "name": "Chatterbox",
        "description": "Higher quality — English only. Slower than Turbo.",
        "repo_id": "ResembleAI/chatterbox",
        "multilingual": False,
        "languages": {"en": "English"},
        "key_files": ["t3_cfg.safetensors", "s3gen.safetensors", "ve.safetensors"],
    },
    "multilingual": {
        "id": "multilingual",
        "name": "Chatterbox Multilingual",
        "description": "23 languages with native voice cloning. Requires download.",
        "repo_id": "ResembleAI/chatterbox",
        "multilingual": True,
        "languages": {
            "ar": "Arabic", "da": "Danish", "de": "German", "el": "Greek",
            "en": "English", "es": "Spanish", "fi": "Finnish", "fr": "French",
            "he": "Hebrew", "hi": "Hindi", "it": "Italian", "ja": "Japanese",
            "ko": "Korean", "ms": "Malay", "nl": "Dutch", "no": "Norwegian",
            "pl": "Polish", "pt": "Portuguese", "ru": "Russian", "sv": "Swedish",
            "sw": "Swahili", "tr": "Turkish", "zh": "Chinese",
        },
        "key_files": ["t3_mtl23ls_v2.safetensors", "s3gen.pt", "ve.pt", "grapheme_mtl_merged_expanded_v1.json"],
    },
}


def _check_model_downloaded(model_id: str) -> bool:
    """Check if all key files for a model exist in the HF cache."""
    from huggingface_hub.constants import HF_HUB_CACHE
    spec = MODEL_REGISTRY.get(model_id)
    if not spec:
        return False
    repo_slug = spec["repo_id"].replace("/", "--")
    cache_root = Path(HF_HUB_CACHE) / f"models--{repo_slug}"
    if not cache_root.exists():
        return False
    snapshots = cache_root / "snapshots"
    if not snapshots.exists():
        return False
    for snapshot in snapshots.iterdir():
        if all((snapshot / f).exists() for f in spec["key_files"]):
            return True
    return False


def set_server_state(model, voices_dir: Path, device: str = "cpu") -> None:
    global _MODEL, _VOICES_DIR, _DEVICE
    _MODEL = model
    _VOICES_DIR = voices_dir
    _DEVICE = device
    if model is not None and "turbo" not in _LOADED_MODELS:
        _LOADED_MODELS["turbo"] = model


def register_model(model_id: str, model: Any) -> None:
    """Register a loaded model instance."""
    _LOADED_MODELS[model_id] = model
    global _MODEL
    if _MODEL is None:
        _MODEL = model


def _get_voices_dir() -> Path:
    """Returns voices_dir without requiring the TTS model to be loaded."""
    import sys
    main = sys.modules.get("__main__")
    return getattr(main, "VOICES_DIR", _VOICES_DIR)


def _get_model_and_voices_dir():
    if _MODEL is None:
        import sys
        main = sys.modules.get("__main__")
        model = getattr(main, "MODEL", None)
        voices_dir = getattr(main, "VOICES_DIR", _VOICES_DIR)
        if model is None:
            raise HTTPException(503, detail="TTS model not yet loaded — retry in a moment.")
        return model, voices_dir
    return _MODEL, _VOICES_DIR


def _get_model_for_id(model_id: str) -> Any:
    """Return loaded model for model_id. Loads from cache if needed."""
    if model_id in _LOADED_MODELS and _LOADED_MODELS[model_id] is not None:
        return _LOADED_MODELS[model_id]
    if not _check_model_downloaded(model_id):
        raise HTTPException(
            503,
            detail=f"Model '{model_id}' is not downloaded. Use POST /v2/models/{model_id}/download first.",
        )
    # Load on demand
    device = _DEVICE or "cpu"
    if model_id == "turbo":
        from chatterbox.tts_turbo import ChatterboxTurboTTS
        m = ChatterboxTurboTTS.from_pretrained(device)
    elif model_id == "standard":
        from chatterbox.tts import ChatterboxTTS
        m = ChatterboxTTS.from_pretrained(device)
    elif model_id == "multilingual":
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        m = ChatterboxMultilingualTTS.from_pretrained(device)
    else:
        raise HTTPException(404, detail=f"Unknown model_id '{model_id}'.")
    _LOADED_MODELS[model_id] = m
    return m


# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------

class CleanupOptions(BaseModel):
    numbers:    str = Field("expand",        description="expand | literal | raw")
    bullets:    str = Field("prose",         description="prose | numbered | skip")
    headings:   str = Field("announce",      description="announce | skip")
    tables:     str = Field("announce_read", description="announce_read | placeholder")
    urls:       str = Field("remove",        description="remove | placeholder | keep")
    worksheets: str = Field("placeholder",   description="placeholder | skip")
    # Custom spoken text used when the above modes are set to "placeholder"
    url_custom_text:       str | None = Field(None, description="Spoken text that replaces URLs when urls=placeholder")
    table_custom_text:     str | None = Field(None, description="Spoken text that replaces tables when tables=placeholder")
    worksheet_custom_text: str | None = Field(None, description="Spoken text that replaces fill-in lines when worksheets=placeholder")


class ChapterOut(BaseModel):
    id:                 str
    index:              int
    title:              str
    slug:               str
    text:               str
    word_count:         int
    estimated_minutes:  float
    status:             str
    warnings:           list[str]
    output_url:         str | None = None
    translation_status: str | None = None
    translated_text:    str | None = None
    source_language:    str | None = None
    target_language:    str | None = None


class ChapterUpdateRequest(BaseModel):
    text: str


class GenerateJobRequest(BaseModel):
    chapter_ids:  list[str] | None = None
    voice:        str   = "default"
    temperature:  float = 0.8
    chunk_size:   int   = 230
    sent_silence: float = 0.40
    para_silence: float = 1.50
    seed:         int   = 42
    model_id:     str   = "turbo"
    language_id:  str   = "en"


class JobStatusOut(BaseModel):
    job_id:             str
    status:             str
    total_chapters:     int
    completed_chapters: int
    current_chapter:    str | None
    current_chunk:      int | None
    total_chunks:       int | None
    eta_seconds:        float | None
    errors:             list[str]


class RepairClipRequest(BaseModel):
    text:        str
    voice:       str   = "default"
    temperature: float = 0.8
    seed:        int   = 42


class RepairPatchRequest(BaseModel):
    chapter_id:  str
    bad_phrase:  str
    replacement: str
    voice:       str   = "default"
    temperature: float = 0.8
    seed:        int   = 42


class RepairRegenRequest(BaseModel):
    chapter_id:   str
    voice:        str   = "default"
    temperature:  float = 0.8
    chunk_size:   int   = 230
    sent_silence: float = 0.40
    para_silence: float = 1.50
    seed:         int   = 42


class ExportRequest(BaseModel):
    chapter_ids: list[str] | None = None
    format:      str = "wav"          # wav | mp3 | acx | m4b
    output_name: str = "audiobook"
    title:       str | None = None    # used for m4b metadata
    author:      str | None = None    # used for m4b metadata


class VoicePreviewRequest(BaseModel):
    text:        str  = "Hello! This is a preview of this voice."
    model_id:    str  = "turbo"
    language_id: str  = "en"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

VOICE_EXTENSIONS = (".wav", ".mp3", ".m4a", ".flac", ".webm", ".ogg")
WPM = 150


def _slugify(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"[\s_-]+", "_", s.strip())
    return s[:48]


def _word_count(text: str) -> int:
    return len(text.split())


def _estimate_minutes(word_count: int) -> float:
    return round(word_count / WPM, 2)


def _make_chapter_out(rec: dict[str, Any]) -> ChapterOut:
    wc = _word_count(rec["text"])
    return ChapterOut(
        id=rec["id"],
        index=rec["index"],
        title=rec["title"],
        slug=rec["slug"],
        text=rec["text"],
        word_count=wc,
        estimated_minutes=_estimate_minutes(wc),
        status=rec["status"],
        warnings=rec.get("warnings", []),
        output_url=rec.get("output_url"),
        translation_status=rec.get("translation_status"),
        translated_text=rec.get("translated_text"),
        source_language=rec.get("source_language"),
        target_language=rec.get("target_language"),
    )


def _save_project() -> None:
    """Persist project state atomically: write a temp file then replace, so a
    crash mid-write can never corrupt the existing project file."""
    try:
        data = {"project": _project, "chapters": list(_chapters.values()), "pronunciations": _pronunciations}
        tmp = _PROJECT_FILE.with_name(_PROJECT_FILE.name + ".tmp")
        tmp.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
        tmp.replace(_PROJECT_FILE)
    except Exception as exc:
        print(f"[narrato] WARNING: failed to save project state: {exc}", flush=True)


def _save_original_scripts(chapters: list[dict]) -> None:
    """Write each chapter's cleaned text to output/scripts/original/{slug}.txt."""
    try:
        scripts_dir = settings.output_dir / "scripts" / "original"
        scripts_dir.mkdir(parents=True, exist_ok=True)
        for ch in chapters:
            slug = ch.get("slug") or ch["id"]
            idx  = ch.get("index", 0)
            path = scripts_dir / f"{idx:02d}_{slug}.txt"
            path.write_text(f"{ch['title']}\n\n{ch['text']}", encoding="utf-8")
    except Exception:
        pass


def _save_translated_script(ch: dict) -> None:
    """Write a single chapter's translated text to output/scripts/translated/{slug}.{lang}.txt."""
    try:
        lang = ch.get("target_language", "xx")
        scripts_dir = settings.output_dir / "scripts" / "translated" / lang
        scripts_dir.mkdir(parents=True, exist_ok=True)
        slug = ch.get("slug") or ch["id"]
        idx  = ch.get("index", 0)
        path = scripts_dir / f"{idx:02d}_{slug}.txt"
        path.write_text(f"{ch['title']}\n\n{ch['translated_text']}", encoding="utf-8")
    except Exception:
        pass


def _load_project() -> None:
    if not _PROJECT_FILE.exists():
        return
    try:
        data = json.loads(_PROJECT_FILE.read_text(encoding="utf-8"))
        _project.update(data.get("project", {}))
        for ch in data.get("chapters", []):
            _chapters[ch["id"]] = ch
        _pronunciations.clear()
        _pronunciations.extend(data.get("pronunciations", []))
    except Exception:
        pass


_load_project()


def _apply_pronunciations(text: str) -> str:
    """Apply the project's pronunciation respellings to text just before synthesis.
    Replaces a source spelling with a phonetic respelling (e.g. 'Nguyen' → 'Win')
    so the TTS reads it correctly, without changing the human-readable script."""
    for rule in _pronunciations:
        src = (rule.get("from") or "").strip()
        dst = rule.get("to") or ""
        if not src:
            continue
        pattern = (r"\b" + re.escape(src) + r"\b") if rule.get("whole_word", True) else re.escape(src)
        flags = 0 if rule.get("match_case") else re.IGNORECASE
        text = re.sub(pattern, lambda _m, d=dst: d, text, flags=flags)
    return text


def _resolve_voice(voice_name: str, voices_dir: Path) -> Path | None:
    for ext in VOICE_EXTENSIONS:
        candidate = voices_dir / f"{voice_name}{ext}"
        if candidate.exists():
            return candidate
    for ext in VOICE_EXTENSIONS:
        candidate = voices_dir / voice_name / f"reference{ext}"
        if candidate.exists():
            return candidate
    return None


def _ensure_wav_path(audio_path: Path) -> Path:
    if audio_path.suffix.lower() == ".wav":
        return audio_path
    import shutil
    import subprocess
    import torchaudio
    try:
        waveform, sr = torchaudio.load(str(audio_path))
        tmp = Path(tempfile.mktemp(suffix=".wav"))
        torchaudio.save(str(tmp), waveform, sr)
        return tmp
    except Exception:
        # Fallback: use ffmpeg for formats torchaudio can't handle (webm, ogg)
        ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
        tmp = Path(tempfile.mktemp(suffix=".wav"))
        result = subprocess.run(
            [ffmpeg, "-y", "-i", str(audio_path), "-ar", "22050", "-ac", "1", str(tmp)],
            capture_output=True,
        )
        if result.returncode != 0 or not tmp.exists():
            raise HTTPException(
                422,
                detail=f"Cannot convert '{audio_path.name}' to WAV. "
                       "Use WAV, MP3, or FLAC format for best compatibility.",
            )
        return tmp


def _split_chunks_with_para(text: str, max_chars: int = 230) -> list[tuple[str, bool]]:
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


def _generate_wav_for_text(
    text: str,
    voice: str,
    temperature: float = 0.8,
    seed: int = 42,
    chunk_size: int = 230,
    sent_silence: float = 0.40,
    para_silence: float = 1.50,
    model_id: str = "turbo",
    language_id: str = "en",
) -> tuple[np.ndarray, int]:
    is_multilingual = model_id == "multilingual"

    if is_multilingual:
        model = _get_model_for_id("multilingual")
    else:
        if model_id in _LOADED_MODELS and _LOADED_MODELS[model_id] is not None:
            model = _LOADED_MODELS[model_id]
        else:
            model, _ = _get_model_and_voices_dir()

    voices_dir = _get_voices_dir()
    voice_path = _resolve_voice(voice, voices_dir)
    if voice_path is None:
        voice_path = _resolve_voice("default", voices_dir)
    if voice_path is None:
        raise HTTPException(422, detail=f"Voice '{voice}' not found and no default voice available.")

    ref_wav = _ensure_wav_path(voice_path)

    if seed:
        torch.manual_seed(seed)
        np.random.seed(seed)

    if is_multilingual:
        model.prepare_conditionals(str(ref_wav))
    else:
        model.prepare_conditionals(str(ref_wav), norm_loudness=True)

    chunks = _split_chunks_with_para(text, max_chars=chunk_size)
    if not chunks:
        raise HTTPException(422, detail="No text chunks produced from input.")

    sent_sil = np.zeros(int(model.sr * sent_silence), dtype=np.float32)
    para_sil = np.zeros(int(model.sr * para_silence), dtype=np.float32)
    segments: list[np.ndarray] = []

    for i, (chunk, is_para_end) in enumerate(chunks):
        if is_multilingual:
            wav = model.generate(
                chunk,
                language_id=language_id,
                temperature=temperature,
                repetition_penalty=1.2,
                min_p=0.05,
                top_p=1.0,
            )
        else:
            wav = model.generate(
                chunk,
                audio_prompt_path=None,
                temperature=temperature,
                min_p=0.0,
                top_p=0.95,
                top_k=1000,
                repetition_penalty=1.2,
                norm_loudness=True,
            )
        segments.append(wav.squeeze(0).numpy().astype(np.float32))
        del wav
        if i < len(chunks) - 1:
            segments.append(para_sil if is_para_end else sent_sil)
        if _DEVICE == "mps":
            torch.mps.empty_cache()

    combined = np.concatenate(segments)
    segments.clear()
    return combined, model.sr


def _wav_bytes(audio: np.ndarray, sr: int) -> bytes:
    buf = io.BytesIO()
    sf.write(buf, audio, sr, format="WAV")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Ingest
# ---------------------------------------------------------------------------

def _parse_manuscript_raw(content: str, filename: str) -> list[dict[str, Any]]:
    parts = re.split(r"(?m)^(?=# (?!#))", content)
    chapters: list[dict[str, Any]] = []
    idx = 0

    for part in parts:
        part = part.strip()
        if not part:
            continue
        lines = part.splitlines()
        heading_line = lines[0] if lines else ""
        if heading_line.startswith("# "):
            title = heading_line[2:].strip()
            text = "\n".join(lines[1:]).strip()
        else:
            title = f"Section {idx + 1}"
            text = part

        if not text:
            continue

        chapters.append({
            "id":       str(uuid.uuid4()),
            "index":    idx,
            "title":    title,
            "slug":     _slugify(title),
            "text":     text,
            "status":   "pending",
            "warnings": [],
        })
        idx += 1

    if not chapters:
        chapters.append({
            "id":       str(uuid.uuid4()),
            "index":    0,
            "title":    Path(filename).stem,
            "slug":     _slugify(Path(filename).stem),
            "text":     content.strip(),
            "status":   "pending",
            "warnings": [],
        })

    return chapters


def _apply_cleanup(chapters: list[dict[str, Any]], opts: CleanupOptions) -> list[dict[str, Any]]:
    # Prefer ManuscriptCleaner if available, fall back to inline transforms
    try:
        from chatterbox.manuscript import ManuscriptCleaner, Chapter as MCChapter
        # Use table/worksheet custom text as the shared custom_placeholder
        _table_ws_custom = (
            (opts.table_custom_text or "").strip()
            or (opts.worksheet_custom_text or "").strip()
            or None
        )
        cleaner_kwargs: dict = dict(
            numbers=opts.numbers,
            bullets=opts.bullets,
            headings=opts.headings,
            tables=opts.tables,
            urls=opts.urls,
            worksheets=opts.worksheets,
        )
        if _table_ws_custom:
            cleaner_kwargs["custom_placeholder"] = _table_ws_custom
        cleaner = ManuscriptCleaner(**cleaner_kwargs)
        cleaned = []
        for ch in chapters:
            mc_chapters = cleaner.clean_text(ch["text"])
            text = "\n\n".join(c.text for c in mc_chapters) if mc_chapters else ch["text"]
            mc_warnings: list[str] = []
            for c in mc_chapters:
                mc_warnings.extend(c.source_warnings)
            # Post-substitute URL placeholder with custom text if provided
            if opts.urls == "placeholder" and opts.url_custom_text and opts.url_custom_text.strip():
                text = text.replace("[link]", opts.url_custom_text.strip())
            # Post-substitute table placeholder if table and worksheet have different custom texts
            if opts.tables == "placeholder" and opts.table_custom_text and opts.table_custom_text.strip() and _table_ws_custom != opts.table_custom_text.strip():
                from chatterbox.manuscript import _DEFAULT_PLACEHOLDER
                text = text.replace(_DEFAULT_PLACEHOLDER, opts.table_custom_text.strip())
            cleaned.append({**ch, "text": text, "warnings": mc_warnings})
        return cleaned
    except Exception as exc:
        # Don't silently degrade — surface why the real engine was skipped.
        print(
            f"[narrato] WARNING: ManuscriptCleaner unavailable "
            f"({type(exc).__name__}: {exc}); falling back to inline cleanup.",
            flush=True,
        )

    # Inline fallback cleanup
    cleaned = []
    for ch in chapters:
        text = ch["text"]
        warnings: list[str] = list(ch.get("warnings", []))

        if opts.urls == "remove":
            text = re.sub(r"https?://\S+", "", text)
            text = re.sub(r"\bwww\.\S+", "", text)
        elif opts.urls == "placeholder":
            _url_sub = opts.url_custom_text.strip() if opts.url_custom_text and opts.url_custom_text.strip() else "[link]"
            text = re.sub(r"https?://\S+", _url_sub, text)
            text = re.sub(r"\bwww\.\S+", _url_sub, text)

        text = re.sub(r"\*{3}(.+?)\*{3}", r"\1", text)
        text = re.sub(r"\*{2}(.+?)\*{2}", r"\1", text)
        text = re.sub(r"\*([^*\n]+?)\*", r"\1", text)
        text = re.sub(r"_{2}(.+?)_{2}", r"\1", text)
        text = re.sub(r"`([^`]+?)`", r"\1", text)

        if opts.headings == "announce":
            text = re.sub(r"(?m)^(#{2,})\s+(.+)$", lambda m: f"\n\n{m.group(2).strip()}.\n\n", text)
        elif opts.headings == "skip":
            text = re.sub(r"(?m)^#{2,}\s+.+$", "", text)

        def _collect_bullets(m_text: str) -> str:
            def replace_block(m: re.Match) -> str:
                items = re.findall(r"^[-*+]\s+(.+)$", m.group(0), re.MULTILINE)
                if not items:
                    return m.group(0)
                if opts.bullets == "prose":
                    items = [i.rstrip(".,;") for i in items]
                    if len(items) == 1:
                        return items[0] + "."
                    if len(items) == 2:
                        return f"{items[0]} and {items[1]}."
                    return ", ".join(items[:-1]) + f", and {items[-1]}."
                elif opts.bullets == "numbered":
                    ords = ["First","Second","Third","Fourth","Fifth","Sixth","Seventh","Eighth","Ninth","Tenth"]
                    return "\n".join(
                        f"{ords[i] if i < len(ords) else f'Number {i+1}'}: {item.rstrip('.,;')}."
                        for i, item in enumerate(items)
                    )
                return ""
            return re.sub(r"(?m)(?:^[-*+]\s+.+\n?)+", replace_block, m_text)

        text = _collect_bullets(text)

        def _handle_tables(m_text: str) -> str:
            def replace_table(m: re.Match) -> str:
                if opts.tables == "announce_read":
                    rows = []
                    for row in m.group(0).splitlines():
                        if re.match(r"^\s*\|[-:| ]+\|\s*$", row):
                            continue
                        cells = [c.strip() for c in row.strip().strip("|").split("|") if c.strip()]
                        if cells:
                            rows.append(", ".join(cells))
                    return ("Table: " + "; ".join(rows) + ".") if rows else ""
                _tbl_sub = opts.table_custom_text.strip() if opts.table_custom_text and opts.table_custom_text.strip() else "Please refer to the print or digital edition for this table."
                return _tbl_sub
            return re.sub(r"(?m)(?:^\|.+\|\s*\n)+", replace_table, m_text)

        text = _handle_tables(text)

        # Worksheet fill-in lines (sequences of 4+ underscores)
        if opts.worksheets == "placeholder":
            _ws_sub = opts.worksheet_custom_text.strip() if opts.worksheet_custom_text and opts.worksheet_custom_text.strip() else "please fill in the blank"
            text = re.sub(r"_{4,}", _ws_sub, text)
        elif opts.worksheets == "skip":
            text = re.sub(r"_{4,}", "", text)

        text = text.replace(" — ", ", ").replace("—", ", ")
        text = text.replace(" – ", ", ").replace("–", ", ")
        text = text.replace("“", '"').replace("”", '"')
        text = text.replace("‘", "'").replace("’", "'")
        text = text.replace("…", "...")
        text = re.sub(r" {2,}", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()

        cleaned.append({**ch, "text": text, "warnings": warnings})

    return cleaned


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

@router.get("/models", summary="List available TTS models and their download status")
async def list_models(user: User = Depends(get_current_user)) -> list[dict[str, Any]]:
    result = []
    for mid, spec in MODEL_REGISTRY.items():
        downloaded = _check_model_downloaded(mid)
        loaded = mid in _LOADED_MODELS and _LOADED_MODELS[mid] is not None
        result.append({
            "id": mid,
            "name": spec["name"],
            "description": spec["description"],
            "multilingual": spec["multilingual"],
            "languages": spec["languages"],
            "downloaded": downloaded,
            "loaded": loaded,
        })
    return result


@router.post("/models/{model_id}/download", summary="Download a model from HuggingFace Hub")
async def download_model(
    model_id: str,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
) -> dict[str, str]:
    if model_id not in MODEL_REGISTRY:
        raise HTTPException(404, detail=f"Unknown model_id '{model_id}'. Options: {list(MODEL_REGISTRY)}")
    if _check_model_downloaded(model_id):
        return {"status": "already_downloaded", "model_id": model_id}

    def _do_download():
        spec = MODEL_REGISTRY[model_id]
        from huggingface_hub import snapshot_download
        snapshot_download(
            repo_id=spec["repo_id"],
            repo_type="model",
            allow_patterns=spec["key_files"] + ["conds.pt"],
            token=None,
        )

    background_tasks.add_task(_do_download)
    return {"status": "downloading", "model_id": model_id}


@router.post("/models/{model_id}/load", summary="Load a downloaded model into memory")
async def load_model(
    model_id: str,
    user: User = Depends(get_current_user),
) -> dict[str, str]:
    if model_id not in MODEL_REGISTRY:
        raise HTTPException(404, detail=f"Unknown model_id '{model_id}'.")
    if not _check_model_downloaded(model_id):
        raise HTTPException(503, detail=f"Model '{model_id}' not downloaded yet.")
    # Load in a thread so we don't block the event loop
    import asyncio
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _get_model_for_id, model_id)
    return {"status": "loaded", "model_id": model_id}


@router.post("/ingest", summary="Upload manuscript — return raw chapter list")
async def ingest_raw(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    global _project
    content = (await file.read()).decode("utf-8", errors="replace")
    filename = file.filename or "manuscript.txt"
    chapters = _parse_manuscript_raw(content, filename)
    _chapters.clear()
    _chapters.update({ch["id"]: ch for ch in chapters})
    _project = {
        "title": Path(filename).stem,
        "source_file": filename,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "output_dir": "",
    }
    _save_project()
    _save_original_scripts(chapters)
    return {
        "chapter_count": len(chapters),
        "chapters": [_make_chapter_out(ch).model_dump() for ch in chapters],
    }


@router.post("/ingest/clean", summary="Upload manuscript + cleanup options — return cleaned chapters")
async def ingest_clean(
    file:    UploadFile = File(...),
    options: str        = Form("{}"),
    user:    User       = Depends(get_current_user),
) -> dict[str, Any]:
    global _project
    content = (await file.read()).decode("utf-8", errors="replace")
    filename = file.filename or "manuscript.txt"
    try:
        opts = CleanupOptions(**json.loads(options))
    except Exception as exc:
        raise HTTPException(400, detail=f"Invalid cleanup options JSON: {exc}")

    raw = _parse_manuscript_raw(content, filename)
    cleaned = _apply_cleanup(raw, opts)
    _chapters.clear()
    _chapters.update({ch["id"]: ch for ch in cleaned})
    _project = {
        "title": Path(filename).stem,
        "source_file": filename,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "output_dir": "",
    }
    _save_project()
    _save_original_scripts(cleaned)
    return {
        "chapter_count": len(cleaned),
        "chapters": [_make_chapter_out(ch).model_dump() for ch in cleaned],
    }


@router.post("/ingest/preview", summary="Preview cleaned text without committing")
async def ingest_preview(
    file:    UploadFile = File(...),
    options: str        = Form("{}"),
    user:    User       = Depends(get_current_user),
) -> dict[str, Any]:
    content = (await file.read()).decode("utf-8", errors="replace")
    filename = file.filename or "manuscript.txt"
    try:
        opts = CleanupOptions(**json.loads(options))
    except Exception as exc:
        raise HTTPException(400, detail=f"Invalid cleanup options JSON: {exc}")

    raw = _parse_manuscript_raw(content, filename)
    cleaned = _apply_cleanup(raw, opts)
    previews = []
    for ch in cleaned:
        wc = _word_count(ch["text"])
        previews.append({
            "id":               ch["id"],
            "index":            ch["index"],
            "title":            ch["title"],
            "slug":             ch.get("slug", ch["id"]),
            "text":             ch["text"],
            "word_count":       wc,
            "estimated_minutes": _estimate_minutes(wc),
            "status":           "pending",
            "warnings":         ch.get("warnings", []),
        })
    return {"chapter_count": len(previews), "previews": previews}


# ---------------------------------------------------------------------------
# Project & Chapters
# ---------------------------------------------------------------------------

@router.get("/project", summary="Get current project state")
async def get_project(user: User = Depends(get_current_user)) -> dict[str, Any]:
    active_jobs = [jid for jid, j in _jobs.items() if j["status"] in ("queued", "running")]
    return {
        "project": _project,
        "chapter_count": len(_chapters),
        "chapters_by_status": {
            status: sum(1 for ch in _chapters.values() if ch["status"] == status)
            for status in ("pending", "approved", "generating", "done", "failed")
        },
        "active_jobs": active_jobs,
        "pronunciation_count": len(_pronunciations),
    }


class PronunciationRule(BaseModel):
    src: str = Field(alias="from")
    to: str
    whole_word: bool = True
    match_case: bool = False
    model_config = {"populate_by_name": True}


class PronunciationsBody(BaseModel):
    rules: list[PronunciationRule]


def _pronunciations_out() -> list[dict[str, Any]]:
    return [
        {"from": r["from"], "to": r["to"], "whole_word": r.get("whole_word", True), "match_case": r.get("match_case", False)}
        for r in _pronunciations
    ]


@router.get("/pronunciations", summary="Get the project pronunciation lexicon")
async def get_pronunciations(user: User = Depends(get_current_user)) -> dict[str, Any]:
    return {"rules": _pronunciations_out()}


@router.put("/pronunciations", summary="Replace the project pronunciation lexicon")
async def put_pronunciations(
    body: PronunciationsBody,
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    _pronunciations.clear()
    for r in body.rules:
        src = r.src.strip()
        if not src:
            continue
        _pronunciations.append(
            {"from": src, "to": r.to, "whole_word": r.whole_word, "match_case": r.match_case}
        )
    _save_project()
    return {"rules": _pronunciations_out()}


@router.get("/chapters", summary="List all chapters")
async def list_chapters(user: User = Depends(get_current_user)) -> list[dict[str, Any]]:
    chapters = sorted(_chapters.values(), key=lambda c: c["index"])
    return [_make_chapter_out(ch).model_dump() for ch in chapters]


@router.get("/chapters/{chapter_id}", summary="Get single chapter")
async def get_chapter(chapter_id: str, user: User = Depends(get_current_user)) -> dict[str, Any]:
    if chapter_id not in _chapters:
        raise HTTPException(404, detail=f"Chapter '{chapter_id}' not found.")
    return _make_chapter_out(_chapters[chapter_id]).model_dump()


@router.put("/chapters/{chapter_id}", summary="Update chapter text")
async def update_chapter(
    chapter_id: str,
    body: ChapterUpdateRequest,
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    if chapter_id not in _chapters:
        raise HTTPException(404, detail=f"Chapter '{chapter_id}' not found.")
    ch = _chapters[chapter_id]
    if ch["status"] == "generating":
        raise HTTPException(409, detail="Cannot edit a chapter that is currently being generated.")
    ch["text"] = body.text
    if ch["status"] == "approved":
        ch["status"] = "pending"
    _save_project()
    return _make_chapter_out(ch).model_dump()


@router.post("/chapters/{chapter_id}/approve", summary="Approve chapter for generation")
async def approve_chapter(chapter_id: str, user: User = Depends(get_current_user)) -> dict[str, Any]:
    if chapter_id not in _chapters:
        raise HTTPException(404, detail=f"Chapter '{chapter_id}' not found.")
    ch = _chapters[chapter_id]
    if not ch["text"].strip():
        raise HTTPException(422, detail="Cannot approve an empty chapter.")
    ch["status"] = "approved"
    _save_project()
    return _make_chapter_out(ch).model_dump()


@router.post("/chapters/approve-all", summary="Approve all pending chapters")
async def approve_all_chapters(user: User = Depends(get_current_user)) -> dict[str, Any]:
    count = 0
    for ch in _chapters.values():
        if ch["status"] == "pending" and ch["text"].strip():
            ch["status"] = "approved"
            count += 1
    _save_project()
    return {"approved": count}


# ---------------------------------------------------------------------------
# Generate
# ---------------------------------------------------------------------------

async def _run_generation_job(job_id: str, req: GenerateJobRequest) -> None:
    job = _jobs[job_id]
    job["status"] = "running"

    is_multilingual = req.model_id == "multilingual"

    try:
        if is_multilingual:
            model = _get_model_for_id("multilingual")
        elif req.model_id in _LOADED_MODELS and _LOADED_MODELS[req.model_id] is not None:
            model = _LOADED_MODELS[req.model_id]
        else:
            model, _ = _get_model_and_voices_dir()
    except HTTPException as exc:
        job["status"] = "failed"
        job["errors"].append(exc.detail)
        return

    voices_dir = _get_voices_dir()
    voice_path = _resolve_voice(req.voice, voices_dir)
    if voice_path is None:
        voice_path = _resolve_voice("default", voices_dir)
    if voice_path is None:
        job["status"] = "failed"
        job["errors"].append(f"Voice '{req.voice}' not found.")
        return

    ref_wav = _ensure_wav_path(voice_path)

    if req.seed:
        torch.manual_seed(req.seed)
        np.random.seed(req.seed)

    try:
        if is_multilingual:
            model.prepare_conditionals(str(ref_wav))
        else:
            model.prepare_conditionals(str(ref_wav), norm_loudness=True)
    except Exception as exc:
        job["status"] = "failed"
        job["errors"].append(f"Voice prep failed: {exc}")
        return

    sent_sil = np.zeros(int(model.sr * req.sent_silence), dtype=np.float32)
    para_sil = np.zeros(int(model.sr * req.para_silence), dtype=np.float32)

    chapter_ids = job["chapter_ids"]
    chapters_to_run = [_chapters[cid] for cid in chapter_ids if cid in _chapters]
    chunk_times: list[float] = []

    for ch in chapters_to_run:
        if job["status"] == "cancelled":
            break

        ch["status"] = "generating"
        _save_project()
        job["current_chapter"] = ch["title"]

        # Use translated text when the requested language matches the translation target.
        # This is what makes multilingual TTS actually read the target language.
        if (
            req.language_id
            and req.language_id != "en"
            and ch.get("translation_status") == "done"
            and ch.get("translated_text")
            and ch.get("target_language") == req.language_id
        ):
            text_for_tts = ch["translated_text"]
        else:
            text_for_tts = ch["text"]

        # Apply the project pronunciation lexicon transparently (script stays as-is).
        text_for_tts = _apply_pronunciations(text_for_tts)

        chunks = _split_chunks_with_para(text_for_tts, max_chars=req.chunk_size)
        job["total_chunks"] = len(chunks)
        job["current_chunk"] = 0

        segments: list[np.ndarray] = []
        chapter_ok = True

        for i, (chunk_text, is_para_end) in enumerate(chunks):
            if job["status"] == "cancelled":
                chapter_ok = False
                break

            job["current_chunk"] = i + 1

            if chunk_times:
                avg = sum(chunk_times) / len(chunk_times)
                remaining = (
                    sum(
                        len(_split_chunks_with_para(_chapters[cid]["text"], req.chunk_size))
                        for cid in chapter_ids
                        if cid in _chapters and _chapters[cid]["status"] not in ("done", "failed")
                    ) - (i + 1)
                )
                job["eta_seconds"] = max(0.0, avg * remaining)

            ct0 = time.time()
            try:
                if is_multilingual:
                    wav = model.generate(
                        chunk_text,
                        language_id=req.language_id,
                        temperature=req.temperature,
                        repetition_penalty=1.2,
                        min_p=0.05,
                        top_p=1.0,
                    )
                else:
                    wav = model.generate(
                        chunk_text,
                        audio_prompt_path=None,
                        temperature=req.temperature,
                        min_p=0.0,
                        top_p=0.95,
                        top_k=1000,
                        repetition_penalty=1.2,
                        norm_loudness=True,
                    )
                segments.append(wav.squeeze(0).numpy().astype(np.float32))
                del wav
                if i < len(chunks) - 1:
                    segments.append(para_sil if is_para_end else sent_sil)
                chunk_times.append(time.time() - ct0)
            except Exception as exc:
                job["errors"].append(f"{ch['title']} chunk {i+1}: {exc}")
                if i < len(chunks) - 1:
                    segments.append(sent_sil)

            if _DEVICE == "mps":
                torch.mps.empty_cache()

            await asyncio.sleep(0)

        if segments and chapter_ok:
            combined = np.concatenate(segments)
            segments.clear()
            key = f"{ch['slug']}.wav"
            _storage.save(key, _wav_bytes(combined, model.sr))
            del combined
            ch["status"] = "done"
            ch["output_key"] = key
            ch["output_url"] = _storage.url(key)
            # Keep output_wav for backward compat with export/repair endpoints
            ch["output_wav"] = str(settings.output_dir / key)
        else:
            ch["status"] = "failed" if job["status"] != "cancelled" else "pending"

        _save_project()
        job["completed_chapters"] += 1

    if job["status"] != "cancelled":
        job["status"] = "done"
    job["current_chapter"] = None
    job["current_chunk"] = None
    job["eta_seconds"] = None


@router.post("/generate", summary="Start batch generation job", response_model=JobStatusOut)
async def start_generation(
    req: GenerateJobRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
) -> JobStatusOut:
    if req.chapter_ids is None:
        chapter_ids = [
            ch["id"] for ch in sorted(_chapters.values(), key=lambda c: c["index"])
            if ch["status"] == "approved"
        ]
    else:
        chapter_ids = req.chapter_ids

    if not chapter_ids:
        raise HTTPException(422, detail="No approved chapters to generate. Approve at least one chapter first.")

    missing = [cid for cid in chapter_ids if cid not in _chapters]
    if missing:
        raise HTTPException(404, detail=f"Unknown chapter IDs: {missing}")

    job_id = str(uuid.uuid4())

    job: dict[str, Any] = {
        "job_id":             job_id,
        "status":             "queued",
        "total_chapters":     len(chapter_ids),
        "completed_chapters": 0,
        "chapter_ids":        chapter_ids,
        "current_chapter":    None,
        "current_chunk":      None,
        "total_chunks":       None,
        "eta_seconds":        None,
        "errors":             [],
        "created_at":         time.time(),
        "request":            req.model_dump(),
    }
    _jobs[job_id] = job
    background_tasks.add_task(_run_generation_job, job_id, req)

    return JobStatusOut(
        job_id=job_id, status="queued",
        total_chapters=len(chapter_ids), completed_chapters=0,
        current_chapter=None, current_chunk=None, total_chunks=None,
        eta_seconds=None, errors=[],
    )


@router.get("/generate/{job_id}", summary="Poll generation job status", response_model=JobStatusOut)
async def get_job_status(
    job_id: str,
    user: User = Depends(get_current_user),
) -> JobStatusOut:
    if job_id not in _jobs:
        raise HTTPException(404, detail=f"Job '{job_id}' not found.")
    j = _jobs[job_id]
    return JobStatusOut(
        job_id=j["job_id"], status=j["status"],
        total_chapters=j["total_chapters"], completed_chapters=j["completed_chapters"],
        current_chapter=j.get("current_chapter"), current_chunk=j.get("current_chunk"),
        total_chunks=j.get("total_chunks"), eta_seconds=j.get("eta_seconds"),
        errors=j["errors"],
    )


@router.post("/generate/{job_id}/cancel", summary="Cancel a running job")
async def cancel_job(
    job_id: str,
    user: User = Depends(get_current_user),
) -> dict[str, str]:
    if job_id not in _jobs:
        raise HTTPException(404, detail=f"Job '{job_id}' not found.")
    j = _jobs[job_id]
    if j["status"] not in ("queued", "running"):
        raise HTTPException(409, detail=f"Job is already '{j['status']}'.")
    j["status"] = "cancelled"
    return {"job_id": job_id, "status": "cancelled"}


@router.delete("/generate/{job_id}", summary="Delete a completed job record")
async def delete_job(
    job_id: str,
    user: User = Depends(get_current_user),
) -> dict[str, str]:
    if job_id not in _jobs:
        raise HTTPException(404, detail=f"Job '{job_id}' not found.")
    if _jobs[job_id]["status"] in ("queued", "running"):
        raise HTTPException(409, detail="Cancel the job before deleting.")
    del _jobs[job_id]
    return {"job_id": job_id, "deleted": "true"}


# ---------------------------------------------------------------------------
# Voices
# ---------------------------------------------------------------------------

@router.get("/voices", summary="List available voices")
async def list_voices(user: User = Depends(get_current_user)) -> list[dict[str, Any]]:
    voices_dir = _get_voices_dir()
    voices = []
    if not voices_dir.exists():
        return voices
    seen: set[str] = set()
    for ext in VOICE_EXTENSIONS:
        for path in voices_dir.glob(f"*{ext}"):
            if path.stem not in seen:
                seen.add(path.stem)
                voices.append({"name": path.stem, "file": path.name, "size_bytes": path.stat().st_size})
    for subdir in voices_dir.iterdir():
        if subdir.is_dir():
            for ext in VOICE_EXTENSIONS:
                ref = subdir / f"reference{ext}"
                if ref.exists() and subdir.name not in seen:
                    seen.add(subdir.name)
                    voices.append({"name": subdir.name, "file": str(ref.relative_to(voices_dir)), "size_bytes": ref.stat().st_size})
    return sorted(voices, key=lambda v: v["name"])


@router.post("/voices", summary="Upload a new reference voice")
async def upload_voice(
    file: UploadFile = File(...),
    name: str = Form(""),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    import shutil
    import subprocess
    voices_dir = _get_voices_dir()
    voices_dir.mkdir(parents=True, exist_ok=True)
    filename = file.filename or "voice.wav"
    suffix = Path(filename).suffix.lower()
    if suffix not in VOICE_EXTENSIONS:
        raise HTTPException(400, detail=f"Unsupported format '{suffix}'. Use: {VOICE_EXTENSIONS}")
    voice_name = re.sub(r"[^\w-]", "_", (name.strip() or Path(filename).stem))
    data = await file.read()

    # webm/ogg from MediaRecorder — convert to wav at upload time so torchaudio can always load it
    if suffix in (".webm", ".ogg"):
        tmp_in = Path(tempfile.mktemp(suffix=suffix))
        tmp_in.write_bytes(data)
        dest = voices_dir / f"{voice_name}.wav"
        ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
        result = subprocess.run(
            [ffmpeg, "-y", "-i", str(tmp_in), "-ar", "22050", "-ac", "1", str(dest)],
            capture_output=True,
        )
        tmp_in.unlink(missing_ok=True)
        if result.returncode != 0 or not dest.exists():
            raise HTTPException(422, detail="Failed to convert recording to WAV. Please try again.")
        return {"name": voice_name, "file": dest.name, "size_bytes": dest.stat().st_size}

    dest = voices_dir / f"{voice_name}{suffix}"
    dest.write_bytes(data)
    return {"name": voice_name, "file": dest.name, "size_bytes": len(data)}


@router.delete("/voices/{voice_name}", summary="Remove a voice")
async def delete_voice(voice_name: str, user: User = Depends(get_current_user)) -> dict[str, str]:
    voices_dir = _get_voices_dir()
    deleted: list[str] = []
    for ext in VOICE_EXTENSIONS:
        path = voices_dir / f"{voice_name}{ext}"
        if path.exists():
            path.unlink()
            deleted.append(path.name)
    subdir = voices_dir / voice_name
    if subdir.is_dir():
        shutil.rmtree(subdir)
        deleted.append(subdir.name + "/")
    if not deleted:
        raise HTTPException(404, detail=f"Voice '{voice_name}' not found.")
    return {"name": voice_name, "deleted": ", ".join(deleted)}


# ---------------------------------------------------------------------------
# Voice preview — async job system so the event loop stays free
# ---------------------------------------------------------------------------

_preview_jobs: dict[str, dict[str, Any]] = {}


async def _run_preview_job(
    job_id: str,
    voice_name: str,
    text: str,
    model_id: str,
    language_id: str,
) -> None:
    job = _preview_jobs.get(job_id)
    if not job:
        return
    try:
        loop = asyncio.get_running_loop()
        audio, sr = await loop.run_in_executor(
            None,
            lambda: _generate_wav_for_text(
                text=text,
                voice=voice_name,
                temperature=0.8,
                seed=42,
                model_id=model_id,
                language_id=language_id,
            ),
        )
        job["wav_bytes"] = _wav_bytes(audio, sr)
        job["status"] = "done"
    except Exception as exc:
        job["status"] = "failed"
        job["error"] = str(exc)


@router.post("/voices/{voice_name}/preview", summary="Start async voice preview job")
async def voice_preview(
    voice_name: str,
    req: VoicePreviewRequest = VoicePreviewRequest(),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    job_id = str(uuid.uuid4())
    _preview_jobs[job_id] = {
        "status": "running",
        "wav_bytes": None,
        "error": None,
        "started_at": time.time(),
    }
    background_tasks.add_task(
        _run_preview_job, job_id, voice_name, req.text, req.model_id, req.language_id
    )
    return {"job_id": job_id, "status": "running"}


@router.get("/voices/{voice_name}/preview/{job_id}", summary="Poll voice preview job")
async def poll_preview_job(
    voice_name: str,
    job_id: str,
    user: User = Depends(get_current_user),
) -> Response:
    from fastapi.responses import JSONResponse
    if job_id not in _preview_jobs:
        raise HTTPException(404, detail=f"Preview job '{job_id}' not found.")
    job = _preview_jobs[job_id]
    if job["status"] == "done" and job.get("wav_bytes"):
        wav = job["wav_bytes"]
        del _preview_jobs[job_id]
        return Response(content=wav, media_type="audio/wav")
    if job["status"] == "failed":
        err = job.get("error", "Preview generation failed")
        del _preview_jobs[job_id]
        raise HTTPException(500, detail=err)
    return JSONResponse({
        "status": "running",
        "elapsed": time.time() - job["started_at"],
    })


# ---------------------------------------------------------------------------
# Repair
# ---------------------------------------------------------------------------

@router.post("/repair/clip", summary="Generate replacement audio clip")
async def repair_clip(req: RepairClipRequest, user: User = Depends(get_current_user)) -> Response:
    audio, sr = _generate_wav_for_text(
        text=req.text, voice=req.voice,
        temperature=req.temperature, seed=req.seed,
    )
    return Response(content=_wav_bytes(audio, sr), media_type="audio/wav")


@router.post("/repair/patch", summary="Auto-patch: Whisper-locate bad phrase and splice replacement")
async def repair_patch(req: RepairPatchRequest, user: User = Depends(get_current_user)) -> Response:
    if req.chapter_id not in _chapters:
        raise HTTPException(404, detail=f"Chapter '{req.chapter_id}' not found.")

    ch = _chapters[req.chapter_id]
    wav_path_str = ch.get("output_wav")
    if not wav_path_str or not Path(wav_path_str).exists():
        raise HTTPException(422, detail="Chapter WAV not found. Generate the chapter first.")

    chapter_wav_path = Path(wav_path_str)

    import torchaudio
    waveform, sr = torchaudio.load(str(chapter_wav_path))
    audio_np = waveform.mean(dim=0).numpy().astype(np.float32)

    try:
        import whisper as openai_whisper
    except ImportError:
        raise HTTPException(503, detail="openai-whisper is not installed. Run: pip install openai-whisper")

    whisper_model = openai_whisper.load_model("base.en")
    result = whisper_model.transcribe(str(chapter_wav_path), word_timestamps=True, language="en")

    all_words: list[dict] = []
    for seg in result.get("segments", []):
        for w in seg.get("words", []):
            all_words.append(w)

    def _norm(s: str) -> str:
        return re.sub(r"[^a-z0-9 ]", "", s.lower().strip())

    target_words = _norm(req.bad_phrase).split()
    source_words = [_norm(w["word"]) for w in all_words]
    n = len(target_words)

    match_idx: int | None = None
    for i in range(len(source_words) - n + 1):
        if source_words[i: i + n] == target_words:
            match_idx = i
            break

    if match_idx is None:
        raise HTTPException(422, detail=f"Phrase '{req.bad_phrase}' not found in Whisper transcription.")

    t_start = all_words[match_idx]["start"]
    t_end = all_words[match_idx + n - 1]["end"]
    frame_start = int(t_start * sr)
    frame_end = int(t_end * sr)

    repl_audio, repl_sr = _generate_wav_for_text(
        text=req.replacement, voice=req.voice,
        temperature=req.temperature, seed=req.seed,
    )

    if repl_sr != sr:
        import torchaudio.functional as F_audio
        repl_audio = F_audio.resample(
            torch.tensor(repl_audio).unsqueeze(0), repl_sr, sr
        ).squeeze(0).numpy()

    patched = np.concatenate([audio_np[:frame_start], repl_audio, audio_np[frame_end:]])
    bak_path = chapter_wav_path.with_suffix(".bak.wav")
    shutil.copy2(str(chapter_wav_path), str(bak_path))
    sf.write(str(chapter_wav_path), patched, sr)

    return Response(content=_wav_bytes(patched, sr), media_type="audio/wav")


@router.post("/repair/regen", summary="Regenerate entire chapter with current script")
async def repair_regen(
    req: RepairRegenRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    if req.chapter_id not in _chapters:
        raise HTTPException(404, detail=f"Chapter '{req.chapter_id}' not found.")

    ch = _chapters[req.chapter_id]
    ch["status"] = "approved"
    _save_project()

    gen_req = GenerateJobRequest(
        chapter_ids=[req.chapter_id], voice=req.voice,
        temperature=req.temperature, chunk_size=req.chunk_size,
        sent_silence=req.sent_silence, para_silence=req.para_silence,
        seed=req.seed,
    )

    job_id = str(uuid.uuid4())
    _jobs[job_id] = {
        "job_id": job_id, "status": "queued",
        "total_chapters": 1, "completed_chapters": 0,
        "chapter_ids": [req.chapter_id],
        "current_chapter": None, "current_chunk": None,
        "total_chunks": None, "eta_seconds": None,
        "errors": [], "created_at": time.time(),
        "request": gen_req.model_dump(),
    }
    background_tasks.add_task(_run_generation_job, job_id, gen_req)

    return {
        "job_id": job_id, "chapter_id": req.chapter_id,
        "status": "queued",
        "message": "Regeneration queued. Poll GET /v2/generate/{job_id} for progress.",
    }


# ---------------------------------------------------------------------------
# Export — including ACX-compliant mastering and chapterised M4B
# ---------------------------------------------------------------------------

ACX_SR = 44100                 # ACX requires 44.1 kHz
ACX_TARGET_RMS_DB = -21.0      # ACX window is -23 to -18 dB RMS; aim mid-range
ACX_PEAK_CEILING_DB = -3.0     # ACX requires peaks <= -3 dB
ACX_HEAD_SILENCE_S = 0.5       # room tone at head/tail (passes the noise-floor check)
ACX_TAIL_SILENCE_S = 1.0


def _resample_mono(audio: np.ndarray, sr: int, target_sr: int) -> np.ndarray:
    if sr == target_sr:
        return audio.astype(np.float32)
    import torchaudio.functional as AF
    out = AF.resample(torch.tensor(audio).unsqueeze(0), sr, target_sr)
    return out.squeeze(0).numpy().astype(np.float32)


def _master_for_acx(audio: np.ndarray, sr: int, add_room_tone: bool = True) -> np.ndarray:
    """Resample to 44.1 kHz, normalise RMS into the ACX window, cap peaks at
    -3 dB, and pad with room tone. Returns mono float32 at 44.1 kHz."""
    audio = _resample_mono(audio.astype(np.float32), sr, ACX_SR)
    # Normalise RMS into the ACX window.
    rms = float(np.sqrt(np.mean(audio ** 2)) + 1e-12)
    if rms > 1e-9:
        audio = audio * ((10 ** (ACX_TARGET_RMS_DB / 20)) / rms)
    # Limit peaks to the ceiling by clipping rather than scaling the whole signal,
    # so the RMS stays in range even on high-crest content (clipping rare peaks
    # barely moves RMS; global scaling would push it below the -23 dB floor).
    ceiling = 10 ** (ACX_PEAK_CEILING_DB / 20)
    audio = np.clip(audio, -ceiling, ceiling).astype(np.float32)
    if add_room_tone:
        head = np.zeros(int(ACX_SR * ACX_HEAD_SILENCE_S), dtype=np.float32)
        tail = np.zeros(int(ACX_SR * ACX_TAIL_SILENCE_S), dtype=np.float32)
        audio = np.concatenate([head, audio, tail])
    return audio


def _encode_mp3_cbr(audio: np.ndarray, sr: int, bitrate: str = "192k") -> bytes:
    from pydub import AudioSegment
    wav_buf = io.BytesIO()
    sf.write(wav_buf, audio, sr, format="WAV")
    wav_buf.seek(0)
    out = io.BytesIO()
    AudioSegment.from_wav(wav_buf).export(out, format="mp3", bitrate=bitrate)
    return out.getvalue()


def _build_m4b(chapter_segments: list[tuple[str, np.ndarray]], sr: int, title: str, author: str) -> bytes:
    """Concatenate mastered chapter segments into a chapterised .m4b (AAC) with
    chapter markers + metadata, via ffmpeg."""
    import shutil
    import subprocess

    parts: list[np.ndarray] = []
    meta: list[tuple[int, int, str]] = []  # (start_ms, end_ms, title)
    cursor = 0
    for ch_title, seg in chapter_segments:
        start_ms = int(cursor / sr * 1000)
        parts.append(seg)
        cursor += len(seg)
        meta.append((start_ms, int(cursor / sr * 1000), ch_title))
    combined = np.concatenate(parts) if parts else np.zeros(1, dtype=np.float32)

    tmp_wav  = Path(tempfile.mktemp(suffix=".wav"))
    tmp_meta = Path(tempfile.mktemp(suffix=".txt"))
    tmp_out  = Path(tempfile.mktemp(suffix=".m4b"))
    try:
        sf.write(str(tmp_wav), combined, sr, format="WAV")

        def esc(s: str) -> str:
            for a, b in (("\\", "\\\\"), ("=", "\\="), (";", "\\;"), ("#", "\\#"), ("\n", " ")):
                s = s.replace(a, b)
            return s

        lines = [";FFMETADATA1", f"title={esc(title)}", f"artist={esc(author)}",
                 f"album={esc(title)}", "genre=Audiobook"]
        for start_ms, end_ms, ch_title in meta:
            lines += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={start_ms}",
                      f"END={end_ms}", f"title={esc(ch_title)}"]
        tmp_meta.write_text("\n".join(lines) + "\n", encoding="utf-8")

        ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
        cmd = [ffmpeg, "-y", "-i", str(tmp_wav), "-i", str(tmp_meta),
               "-map_metadata", "1", "-map", "0:a",
               "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(tmp_out)]
        proc = subprocess.run(cmd, capture_output=True)
        if proc.returncode != 0 or not tmp_out.exists():
            raise HTTPException(500, detail=f"M4B encode failed: {proc.stderr.decode('utf-8', 'replace')[-400:]}")
        return tmp_out.read_bytes()
    finally:
        for p in (tmp_wav, tmp_meta, tmp_out):
            p.unlink(missing_ok=True)


@router.post("/export", summary="Export chapters as WAV, MP3, ACX zip, or chapterised M4B")
async def export_audiobook(req: ExportRequest, user: User = Depends(get_current_user)) -> Response:
    if req.chapter_ids is None:
        selected = [
            ch for ch in sorted(_chapters.values(), key=lambda c: c["index"])
            if ch["status"] == "done" and ch.get("output_wav")
        ]
    else:
        selected = []
        for cid in req.chapter_ids:
            if cid not in _chapters:
                raise HTTPException(404, detail=f"Chapter '{cid}' not found.")
            ch = _chapters[cid]
            if ch["status"] != "done" or not ch.get("output_wav"):
                raise HTTPException(422, detail=f"Chapter '{ch['title']}' is not yet generated.")
            selected.append(ch)

    if not selected:
        raise HTTPException(422, detail="No generated chapters available for export.")

    import torchaudio

    # Load each chapter to mono float32 at its native sample rate.
    loaded: list[tuple[dict, np.ndarray, int]] = []
    for ch in selected:
        wav_path = Path(ch["output_wav"])
        if not wav_path.exists():
            raise HTTPException(422, detail=f"WAV missing for chapter '{ch['title']}'.")
        wf, sr = torchaudio.load(str(wav_path))
        loaded.append((ch, wf.mean(dim=0).numpy().astype(np.float32), sr))

    if not loaded:
        raise HTTPException(500, detail="Failed to load any chapter audio.")

    fmt = req.format.lower()
    book_title  = (req.title or _project.get("title") or req.output_name or "Audiobook").strip()
    book_author = (req.author or "").strip() or "Narrato"

    # ── ACX: per-chapter, mastered 192 kbps CBR MP3s in a zip ──────────────────
    if fmt == "acx":
        import zipfile
        try:
            zbuf = io.BytesIO()
            with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as zf:
                for ch, audio, sr in loaded:
                    mastered = _master_for_acx(audio, sr)
                    idx  = ch.get("index", 0)
                    slug = ch.get("slug") or ch["id"]
                    zf.writestr(f"{idx:02d}_{slug}.mp3", _encode_mp3_cbr(mastered, ACX_SR, "192k"))
                zf.writestr(
                    "ACX_README.txt",
                    "Per-chapter MP3s mastered to ACX spec: 44.1 kHz, 192 kbps CBR,\n"
                    "RMS within -23 to -18 dB, peaks <= -3 dB, room tone head/tail.\n"
                    "Upload one file per chapter at acx.com.\n",
                )
            return Response(
                content=zbuf.getvalue(), media_type="application/zip",
                headers={"Content-Disposition": f'attachment; filename="{req.output_name}_ACX.zip"'},
            )
        except ImportError:
            raise HTTPException(503, detail="pydub + ffmpeg are required for ACX export.")

    # ── M4B: single chapterised AAC audiobook ──────────────────────────────────
    if fmt == "m4b":
        segments = [(ch["title"], _master_for_acx(audio, sr)) for ch, audio, sr in loaded]
        data = _build_m4b(segments, ACX_SR, book_title, book_author)
        return Response(
            content=data, media_type="audio/mp4",
            headers={"Content-Disposition": f'attachment; filename="{req.output_name}.m4b"'},
        )

    # ── WAV / MP3: merged, unmastered (legacy behaviour) ───────────────────────
    sr_ref = loaded[0][2]
    waveforms: list[np.ndarray] = []
    for ch, audio, sr in loaded:
        if sr != sr_ref:
            import torchaudio.functional as F_audio
            audio = F_audio.resample(torch.tensor(audio).unsqueeze(0), sr, sr_ref).squeeze(0).numpy()
        waveforms.append(audio)
        waveforms.append(np.zeros(int(sr_ref * 2.0), dtype=np.float32))
    waveforms.pop()  # drop trailing gap
    combined = np.concatenate(waveforms)

    if fmt == "mp3":
        try:
            return Response(
                content=_encode_mp3_cbr(combined, sr_ref, "192k"), media_type="audio/mpeg",
                headers={"Content-Disposition": f'attachment; filename="{req.output_name}.mp3"'},
            )
        except ImportError:
            pass  # fall through to WAV

    buf = io.BytesIO()
    sf.write(buf, combined, sr_ref, format="WAV")
    return Response(
        content=buf.getvalue(), media_type="audio/wav",
        headers={"Content-Disposition": f'attachment; filename="{req.output_name}.wav"'},
    )


# ---------------------------------------------------------------------------
# Watermark
# ---------------------------------------------------------------------------

@router.post("/watermark/check", summary="Detect Perth watermark in audio file")
async def watermark_check(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    data = await file.read()
    tmp = Path(tempfile.mktemp(suffix=Path(file.filename or "audio.wav").suffix))
    tmp.write_bytes(data)
    try:
        import perth
        detector = perth.PerthImperceptibleWatermarker()
        result = detector.detect_watermark(str(tmp))
        return {
            "filename": file.filename,
            "watermarked": bool(result),
            "detail": result if isinstance(result, dict) else str(result),
        }
    except ImportError:
        raise HTTPException(503, detail="resemble-perth is not installed.")
    except Exception as exc:
        raise HTTPException(500, detail=f"Watermark detection failed: {exc}")
    finally:
        tmp.unlink(missing_ok=True)
