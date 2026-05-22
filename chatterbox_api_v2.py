#!/usr/bin/env python3
"""
Chatterbox TTS — v2 API Router

Full v2 REST API for Chatterbox Studio, a local audiobook production platform.
Covers all four pipeline stages:
  1. Ingest & Cleanup  — POST /v2/ingest*
  2. Review & Edit     — GET/PUT /v2/chapters*
  3. Generate          — POST /v2/generate + job polling
  4. Repair & Export   — POST /v2/repair/* + /v2/export

Mount into the existing app:
    from chatterbox_api_v2 import router as v2_router
    app.include_router(v2_router)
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
from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response, StreamingResponse
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Router — all routes are /v2/...
# ---------------------------------------------------------------------------
router = APIRouter(prefix="/v2", tags=["v2"])

# ---------------------------------------------------------------------------
# Shared state (in-memory MVP — no database)
# ---------------------------------------------------------------------------

# Chapters: {chapter_id: ChapterRecord}
_chapters: dict[str, dict[str, Any]] = {}

# Jobs: {job_id: JobRecord}
_jobs: dict[str, dict[str, Any]] = {}

# Project metadata
_project: dict[str, Any] = {
    "title": "",
    "source_file": "",
    "created_at": None,
    "output_dir": "",
}

# Project persistence path (set at startup or via env)
_PROJECT_FILE = Path(".chatterbox_project.json")

# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------

class CleanupOptions(BaseModel):
    numbers:    str = Field("expand",         description="expand | literal | raw")
    bullets:    str = Field("prose",          description="prose | numbered | skip")
    headings:   str = Field("announce",       description="announce | skip")
    tables:     str = Field("announce_read",  description="announce_read | placeholder")
    urls:       str = Field("remove",         description="remove | placeholder | keep")
    worksheets: str = Field("placeholder",    description="placeholder | skip")


class ChapterOut(BaseModel):
    id:                 str
    index:              int
    title:              str
    slug:               str
    text:               str
    word_count:         int
    estimated_minutes:  float
    status:             str          # pending | approved | generating | done | failed
    warnings:           list[str]


class ChapterUpdateRequest(BaseModel):
    text: str


class GenerateJobRequest(BaseModel):
    chapter_ids:   list[str] | None = None  # None = all approved chapters
    voice:         str   = "default"
    temperature:   float = 0.8
    chunk_size:    int   = 230
    sent_silence:  float = 0.40
    para_silence:  float = 1.50
    seed:          int   = 42


class JobStatus(BaseModel):
    job_id:             str
    status:             str              # queued | running | done | failed | cancelled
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
    chapter_id:   str
    bad_phrase:   str
    replacement:  str
    voice:        str   = "default"
    temperature:  float = 0.8
    seed:         int   = 42


class RepairRegenRequest(BaseModel):
    chapter_id:   str
    voice:        str   = "default"
    temperature:  float = 0.8
    chunk_size:   int   = 230
    sent_silence: float = 0.40
    para_silence: float = 1.50
    seed:         int   = 42


class ExportRequest(BaseModel):
    chapter_ids: list[str] | None = None   # None = all done chapters, in order
    format:      str = "wav"               # wav | mp3
    output_name: str = "audiobook"


class WatermarkCheckRequest(BaseModel):
    pass  # payload comes via file upload


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

VOICE_EXTENSIONS = (".wav", ".mp3", ".m4a", ".flac")
WPM = 150  # words-per-minute estimate for duration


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
    )


def _save_project() -> None:
    """Persist chapters + project metadata to JSON (best-effort)."""
    try:
        data = {
            "project": _project,
            "chapters": list(_chapters.values()),
        }
        _PROJECT_FILE.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
    except Exception:
        pass  # non-fatal


def _load_project() -> None:
    """Load persisted project state on startup (if file exists)."""
    if not _PROJECT_FILE.exists():
        return
    try:
        data = json.loads(_PROJECT_FILE.read_text(encoding="utf-8"))
        _project.update(data.get("project", {}))
        for ch in data.get("chapters", []):
            _chapters[ch["id"]] = ch
    except Exception:
        pass


# Call once at import time so the server can resume across restarts.
_load_project()


# Injected by the parent server after startup via set_server_state()
_MODEL = None
_VOICES_DIR: Path = Path("voices")


def set_server_state(model, voices_dir: Path):
    """Called by chatterbox_api_server after the TTS model finishes loading."""
    global _MODEL, _VOICES_DIR
    _MODEL = model
    _VOICES_DIR = voices_dir


def _get_model_and_voices_dir():
    """Return (MODEL, VOICES_DIR) or raise 503 if model not ready."""
    if _MODEL is None:
        # Fallback: try sys.modules for __main__ (direct script execution)
        import sys
        main = sys.modules.get("__main__")
        model = getattr(main, "MODEL", None)
        voices_dir = getattr(main, "VOICES_DIR", _VOICES_DIR)
        if model is None:
            raise HTTPException(503, detail="TTS model not yet loaded — retry in a moment.")
        return model, voices_dir
    return _MODEL, _VOICES_DIR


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
    import torchaudio
    waveform, sr = torchaudio.load(str(audio_path))
    tmp = Path(tempfile.mktemp(suffix=".wav"))
    torchaudio.save(str(tmp), waveform, sr)
    return tmp


def _split_chunks_with_para(text: str, max_chars: int = 230) -> list[tuple[str, bool]]:
    """Split text into (chunk, is_para_end) pairs — mirrors generate_audiobook_cli.py."""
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
) -> tuple[np.ndarray, int]:
    """
    Generate audio for arbitrary text.
    Returns (float32_array, sample_rate).
    """
    model, voices_dir = _get_model_and_voices_dir()

    voice_path = _resolve_voice(voice, voices_dir)
    if voice_path is None:
        voice_path = _resolve_voice("default", voices_dir)
    if voice_path is None:
        raise HTTPException(422, detail=f"Voice '{voice}' not found and no default voice available.")

    ref_wav = _ensure_wav_path(voice_path)

    if seed:
        torch.manual_seed(seed)
        np.random.seed(seed)

    model.prepare_conditionals(str(ref_wav), norm_loudness=True)

    chunks = _split_chunks_with_para(text, max_chars=chunk_size)
    if not chunks:
        raise HTTPException(422, detail="No text chunks produced from input.")

    sent_sil = np.zeros(int(model.sr * sent_silence), dtype=np.float32)
    para_sil = np.zeros(int(model.sr * para_silence), dtype=np.float32)
    segments: list[np.ndarray] = []

    for i, (chunk, is_para_end) in enumerate(chunks):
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

        import chatterbox_api_server as _srv
        if _srv.DEVICE == "mps":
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
    """
    Parse uploaded manuscript into raw chapters (no cleanup).
    Splits on Markdown H1 headings. If no H1s found, treats entire file as
    one chapter.
    """
    # Try splitting on H1 headings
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

        ch_id = str(uuid.uuid4())
        chapters.append({
            "id":       ch_id,
            "index":    idx,
            "title":    title,
            "slug":     _slugify(title),
            "text":     text,
            "status":   "pending",
            "warnings": [],
        })
        idx += 1

    if not chapters:
        # No H1 headings — wrap entire content as a single chapter
        ch_id = str(uuid.uuid4())
        chapters.append({
            "id":       ch_id,
            "index":    0,
            "title":    Path(filename).stem,
            "slug":     _slugify(Path(filename).stem),
            "text":     content.strip(),
            "status":   "pending",
            "warnings": [],
        })

    return chapters


def _apply_cleanup(chapters: list[dict[str, Any]], opts: CleanupOptions) -> list[dict[str, Any]]:
    """
    Apply cleanup transformations to chapter text.
    # TODO: integrate ManuscriptCleaner
    """
    cleaned = []
    for ch in chapters:
        text = ch["text"]
        warnings: list[str] = list(ch.get("warnings", []))

        # ── URLs ─────────────────────────────────────────────────────────────
        if opts.urls == "remove":
            text = re.sub(r"https?://\S+", "", text)
            text = re.sub(r"\bwww\.\S+", "", text)
        elif opts.urls == "placeholder":
            text = re.sub(r"https?://\S+", "[link]", text)
            text = re.sub(r"\bwww\.\S+", "[link]", text)
        # "keep" → no change

        # ── Markdown formatting (bold, italic, code) ──────────────────────────
        text = re.sub(r"\*{3}(.+?)\*{3}", r"\1", text)
        text = re.sub(r"\*{2}(.+?)\*{2}", r"\1", text)
        text = re.sub(r"\*([^*\n]+?)\*",  r"\1", text)
        text = re.sub(r"_{2}(.+?)_{2}",   r"\1", text)
        text = re.sub(r"`([^`]+?)`",       r"\1", text)

        # ── Headings (## / ###) ───────────────────────────────────────────────
        if opts.headings == "announce":
            def _heading_replace(m: re.Match) -> str:
                level = len(m.group(1))
                title = m.group(2).strip()
                return f"\n\n{title}.\n\n"
            text = re.sub(r"(?m)^(#{2,})\s+(.+)$", _heading_replace, text)
        elif opts.headings == "skip":
            text = re.sub(r"(?m)^#{2,}\s+.+$", "", text)

        # ── Bullet lists ─────────────────────────────────────────────────────
        def _collect_bullets(m_text: str) -> str:
            # Find bullet blocks and transform
            def replace_block(m: re.Match) -> str:
                block = m.group(0)
                items = re.findall(r"^[-*+]\s+(.+)$", block, re.MULTILINE)
                if not items:
                    return block
                if opts.bullets == "prose":
                    items = [i.rstrip(".,;") for i in items]
                    if len(items) == 1:
                        return items[0] + "."
                    if len(items) == 2:
                        return f"{items[0]} and {items[1]}."
                    return ", ".join(items[:-1]) + f", and {items[-1]}."
                elif opts.bullets == "numbered":
                    ordinals = [
                        "First", "Second", "Third", "Fourth", "Fifth",
                        "Sixth", "Seventh", "Eighth", "Ninth", "Tenth",
                    ]
                    out = []
                    for i, item in enumerate(items):
                        prefix = ordinals[i] if i < len(ordinals) else f"Number {i+1}"
                        s = item.rstrip(".,;")
                        if s and not s.endswith((".", "!", "?")):
                            s += "."
                        out.append(f"{prefix}: {s}")
                    return "\n".join(out)
                else:  # skip
                    return ""
            pattern = r"(?m)(?:^[-*+]\s+.+\n?)+"
            return re.sub(pattern, replace_block, m_text)

        text = _collect_bullets(text)

        # ── Numbered lists ────────────────────────────────────────────────────
        def _collect_numbered(m_text: str) -> str:
            def replace_block(m: re.Match) -> str:
                block = m.group(0)
                items = re.findall(r"^\d+[.)]\s+(.+)$", block, re.MULTILINE)
                if not items:
                    return block
                ordinals = [
                    "First", "Second", "Third", "Fourth", "Fifth",
                    "Sixth", "Seventh", "Eighth", "Ninth", "Tenth",
                ]
                out = []
                for i, item in enumerate(items):
                    prefix = ordinals[i] if i < len(ordinals) else f"Number {i+1}"
                    s = item.rstrip(".,;")
                    if s and not s.endswith((".", "!", "?")):
                        s += "."
                    out.append(f"{prefix}: {s}")
                return "\n".join(out)
            pattern = r"(?m)(?:^\d+[.)]\s+.+\n?)+"
            return re.sub(pattern, replace_block, m_text)

        text = _collect_numbered(text)

        # ── Tables ────────────────────────────────────────────────────────────
        def _handle_tables(m_text: str) -> str:
            def replace_table(m: re.Match) -> str:
                if opts.tables == "announce_read":
                    # Extract cell content from table rows (skip separator rows)
                    rows = []
                    for row in m.group(0).splitlines():
                        if re.match(r"^\s*\|[-:| ]+\|\s*$", row):
                            continue
                        cells = [c.strip() for c in row.strip().strip("|").split("|")]
                        cells = [c for c in cells if c]
                        if cells:
                            rows.append(", ".join(cells))
                    if rows:
                        return "Table: " + "; ".join(rows) + "."
                    return ""
                else:  # placeholder
                    return "[Table — refer to the print or digital edition.]"
            pattern = r"(?m)(?:^\|.+\|\s*\n)+"
            return re.sub(pattern, replace_table, m_text)

        text = _handle_tables(text)

        # ── Worksheets (lines of underscores / dollar-fill-in) ───────────────
        def _handle_worksheets(m_text: str) -> str:
            if opts.worksheets == "placeholder":
                m_text = re.sub(
                    r"\$_{4,}",
                    "[fill-in worksheet — refer to the print or digital edition]",
                    m_text,
                )
            elif opts.worksheets == "skip":
                m_text = re.sub(r"\$_{4,}.*", "", m_text)
            return m_text

        text = _handle_worksheets(text)

        # ── Numbers ───────────────────────────────────────────────────────────
        # TODO: integrate ManuscriptCleaner for full number expansion
        if opts.numbers == "expand":
            # Minimal expansion: currency + large round numbers
            def _expand_number(m: re.Match) -> str:
                raw = m.group(0)
                prefix = "$" if raw.startswith("$") else ""
                num_str = raw.lstrip("$").replace(",", "")
                try:
                    n = int(num_str)
                except ValueError:
                    return raw
                if n >= 1_000_000_000:
                    v = n / 1_000_000_000
                    s = f"{v:g} billion"
                elif n >= 1_000_000:
                    v = n / 1_000_000
                    s = f"{v:g} million"
                elif n >= 1_000:
                    v = n / 1_000
                    s = f"{v:g} thousand"
                else:
                    return raw
                return ("dollars " if prefix else "") + s
            text = re.sub(r"\$?\b\d{1,3}(?:,\d{3})+\b", _expand_number, text)
        # "literal" / "raw" → no transformation

        # ── General cleanup ───────────────────────────────────────────────────
        # Em/en dashes → comma
        text = text.replace(" — ", ", ").replace("—", ", ")
        text = text.replace(" – ", ", ").replace("–", ", ")
        # Curly quotes → straight
        text = text.replace("“", '"').replace("”", '"')
        text = text.replace("‘", "'").replace("’", "'")
        text = text.replace("…", "...")
        # Collapse excessive whitespace
        text = re.sub(r" {2,}", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()

        cleaned.append({**ch, "text": text, "warnings": warnings})

    return cleaned


@router.post("/ingest", summary="Upload manuscript — return raw chapter list")
async def ingest_raw(file: UploadFile = File(...)) -> dict[str, Any]:
    """
    Upload a manuscript file (.txt or .md).
    Splits on H1 Markdown headings. Returns raw chapter list with no cleanup.
    Also replaces the current in-memory project state.
    """
    global _chapters, _project

    content = (await file.read()).decode("utf-8", errors="replace")
    filename = file.filename or "manuscript.txt"

    chapters = _parse_manuscript_raw(content, filename)

    # Replace project state
    _chapters = {ch["id"]: ch for ch in chapters}
    _project = {
        "title":       Path(filename).stem,
        "source_file": filename,
        "created_at":  time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "output_dir":  "",
    }
    _save_project()

    return {
        "chapter_count": len(chapters),
        "chapters": [_make_chapter_out(ch).model_dump() for ch in chapters],
    }


@router.post("/ingest/clean", summary="Upload manuscript + cleanup options — return cleaned chapters")
async def ingest_clean(
    file:    UploadFile    = File(...),
    options: str           = Form("{}"),
) -> dict[str, Any]:
    """
    Upload a manuscript file and apply TTS-optimised cleanup.
    Pass cleanup options as a JSON string in the `options` form field.
    # TODO: integrate ManuscriptCleaner
    """
    global _chapters, _project

    content = (await file.read()).decode("utf-8", errors="replace")
    filename = file.filename or "manuscript.txt"

    try:
        opts_data = json.loads(options)
        opts = CleanupOptions(**opts_data)
    except Exception as exc:
        raise HTTPException(400, detail=f"Invalid cleanup options JSON: {exc}")

    raw_chapters = _parse_manuscript_raw(content, filename)
    cleaned_chapters = _apply_cleanup(raw_chapters, opts)

    _chapters = {ch["id"]: ch for ch in cleaned_chapters}
    _project = {
        "title":       Path(filename).stem,
        "source_file": filename,
        "created_at":  time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "output_dir":  "",
    }
    _save_project()

    return {
        "chapter_count": len(cleaned_chapters),
        "chapters": [_make_chapter_out(ch).model_dump() for ch in cleaned_chapters],
    }


@router.post("/ingest/preview", summary="Upload + cleanup options — preview first 500 chars per chapter")
async def ingest_preview(
    file:    UploadFile = File(...),
    options: str        = Form("{}"),
) -> dict[str, Any]:
    """
    Returns only the first 500 characters of each cleaned chapter — useful for
    the UI to show a diff before committing to a full ingest.
    # TODO: integrate ManuscriptCleaner
    """
    content = (await file.read()).decode("utf-8", errors="replace")
    filename = file.filename or "manuscript.txt"

    try:
        opts_data = json.loads(options)
        opts = CleanupOptions(**opts_data)
    except Exception as exc:
        raise HTTPException(400, detail=f"Invalid cleanup options JSON: {exc}")

    raw_chapters = _parse_manuscript_raw(content, filename)
    cleaned_chapters = _apply_cleanup(raw_chapters, opts)

    previews = []
    for ch in cleaned_chapters:
        preview_text = ch["text"][:500]
        wc = _word_count(ch["text"])
        previews.append({
            "id":            ch["id"],
            "index":         ch["index"],
            "title":         ch["title"],
            "preview":       preview_text,
            "word_count":    wc,
            "estimated_min": _estimate_minutes(wc),
        })

    return {"chapter_count": len(previews), "previews": previews}


# ---------------------------------------------------------------------------
# Project & Chapters
# ---------------------------------------------------------------------------

@router.get("/project", summary="Get current project state")
async def get_project() -> dict[str, Any]:
    """Returns project metadata, chapter summary, and active job IDs."""
    active_jobs = [
        jid for jid, j in _jobs.items()
        if j["status"] in ("queued", "running")
    ]
    return {
        "project":       _project,
        "chapter_count": len(_chapters),
        "chapters_by_status": {
            status: sum(1 for ch in _chapters.values() if ch["status"] == status)
            for status in ("pending", "approved", "generating", "done", "failed")
        },
        "active_jobs": active_jobs,
    }


@router.get("/chapters", summary="List all chapters")
async def list_chapters() -> list[dict[str, Any]]:
    """Returns all chapters sorted by index."""
    chapters = sorted(_chapters.values(), key=lambda c: c["index"])
    return [_make_chapter_out(ch).model_dump() for ch in chapters]


@router.get("/chapters/{chapter_id}", summary="Get single chapter")
async def get_chapter(chapter_id: str) -> dict[str, Any]:
    if chapter_id not in _chapters:
        raise HTTPException(404, detail=f"Chapter '{chapter_id}' not found.")
    return _make_chapter_out(_chapters[chapter_id]).model_dump()


@router.put("/chapters/{chapter_id}", summary="Update chapter text (user edit)")
async def update_chapter(chapter_id: str, body: ChapterUpdateRequest) -> dict[str, Any]:
    if chapter_id not in _chapters:
        raise HTTPException(404, detail=f"Chapter '{chapter_id}' not found.")
    ch = _chapters[chapter_id]
    if ch["status"] in ("generating",):
        raise HTTPException(409, detail="Cannot edit a chapter that is currently being generated.")
    ch["text"] = body.text
    # Reset to pending if it was approved (edit invalidates approval)
    if ch["status"] == "approved":
        ch["status"] = "pending"
    _save_project()
    return _make_chapter_out(ch).model_dump()


@router.post("/chapters/{chapter_id}/approve", summary="Mark chapter as approved for generation")
async def approve_chapter(chapter_id: str) -> dict[str, Any]:
    if chapter_id not in _chapters:
        raise HTTPException(404, detail=f"Chapter '{chapter_id}' not found.")
    ch = _chapters[chapter_id]
    if not ch["text"].strip():
        raise HTTPException(422, detail="Cannot approve an empty chapter.")
    ch["status"] = "approved"
    _save_project()
    return _make_chapter_out(ch).model_dump()


# ---------------------------------------------------------------------------
# Generate jobs
# ---------------------------------------------------------------------------

async def _run_generation_job(job_id: str, req: GenerateJobRequest) -> None:
    """
    Background coroutine that drives chapter-by-chapter TTS generation.
    Updates _jobs[job_id] in-place so callers can poll via GET /v2/generate/{job_id}.
    """
    job = _jobs[job_id]
    job["status"] = "running"

    try:
        model, voices_dir = _get_model_and_voices_dir()
    except HTTPException as exc:
        job["status"] = "failed"
        job["errors"].append(exc.detail)
        return

    # Resolve voice
    voice_path = _resolve_voice(req.voice, voices_dir)
    if voice_path is None:
        voice_path = _resolve_voice("default", voices_dir)
    if voice_path is None:
        job["status"] = "failed"
        job["errors"].append(f"Voice '{req.voice}' not found and no default voice available.")
        return

    ref_wav = _ensure_wav_path(voice_path)

    # Seed
    if req.seed:
        torch.manual_seed(req.seed)
        np.random.seed(req.seed)

    try:
        model.prepare_conditionals(str(ref_wav), norm_loudness=True)
    except Exception as exc:
        job["status"] = "failed"
        job["errors"].append(f"Voice prep failed: {exc}")
        return

    sent_sil = np.zeros(int(model.sr * req.sent_silence), dtype=np.float32)
    para_sil = np.zeros(int(model.sr * req.para_silence), dtype=np.float32)

    output_dir = Path(_project.get("output_dir") or "output_wav")
    output_dir.mkdir(parents=True, exist_ok=True)

    chapter_ids = job["chapter_ids"]
    chapters_to_run = [_chapters[cid] for cid in chapter_ids if cid in _chapters]

    chunk_times: list[float] = []
    start_time = time.time()

    for ch in chapters_to_run:
        if job["status"] == "cancelled":
            break

        ch["status"] = "generating"
        _save_project()

        job["current_chapter"] = ch["title"]

        chunks = _split_chunks_with_para(ch["text"], max_chars=req.chunk_size)
        job["total_chunks"] = len(chunks)
        job["current_chunk"] = 0

        segments: list[np.ndarray] = []
        chapter_ok = True

        for i, (chunk_text, is_para_end) in enumerate(chunks):
            if job["status"] == "cancelled":
                chapter_ok = False
                break

            job["current_chunk"] = i + 1

            # ETA
            if chunk_times:
                avg = sum(chunk_times) / len(chunk_times)
                remaining_chunks = (
                    sum(len(_split_chunks_with_para(_chapters[cid]["text"], req.chunk_size))
                        for cid in chapter_ids
                        if cid in _chapters and _chapters[cid]["status"] not in ("done", "failed"))
                    - (i + 1)
                )
                job["eta_seconds"] = max(0.0, avg * remaining_chunks)

            ct0 = time.time()
            try:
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

            # Flush MPS cache
            try:
                import chatterbox_api_server as _srv
                if _srv.DEVICE == "mps":
                    torch.mps.empty_cache()
            except ImportError:
                pass

            # Yield control so HTTP requests aren't blocked
            await asyncio.sleep(0)

        if segments and chapter_ok:
            combined = np.concatenate(segments)
            segments.clear()
            out_path = output_dir / f"{ch['slug']}.wav"
            sf.write(str(out_path), combined, model.sr)
            del combined
            ch["status"] = "done"
            ch["output_wav"] = str(out_path)
        else:
            ch["status"] = "failed" if not job["status"] == "cancelled" else "pending"

        _save_project()
        job["completed_chapters"] += 1

    if job["status"] != "cancelled":
        job["status"] = "done"
    job["current_chapter"] = None
    job["current_chunk"] = None
    job["eta_seconds"] = None
    _jobs[job_id] = job


@router.post("/generate", summary="Start batch generation job", response_model=JobStatus)
async def start_generation(
    req: GenerateJobRequest,
    background_tasks: BackgroundTasks,
) -> JobStatus:
    """
    Queue a batch TTS generation job for all approved chapters (or a specific subset).
    Returns a job_id for polling via GET /v2/generate/{job_id}.
    """
    # Determine which chapters to generate
    if req.chapter_ids is None:
        chapter_ids = [
            ch["id"] for ch in sorted(_chapters.values(), key=lambda c: c["index"])
            if ch["status"] == "approved"
        ]
    else:
        chapter_ids = req.chapter_ids

    if not chapter_ids:
        raise HTTPException(422, detail="No approved chapters to generate. Approve at least one chapter first.")

    # Validate all IDs exist
    missing = [cid for cid in chapter_ids if cid not in _chapters]
    if missing:
        raise HTTPException(404, detail=f"Unknown chapter IDs: {missing}")

    job_id = str(uuid.uuid4())
    job: dict[str, Any] = {
        "job_id":              job_id,
        "status":              "queued",
        "total_chapters":      len(chapter_ids),
        "completed_chapters":  0,
        "chapter_ids":         chapter_ids,
        "current_chapter":     None,
        "current_chunk":       None,
        "total_chunks":        None,
        "eta_seconds":         None,
        "errors":              [],
        "created_at":          time.time(),
        "request":             req.model_dump(),
    }
    _jobs[job_id] = job

    background_tasks.add_task(_run_generation_job, job_id, req)

    return JobStatus(
        job_id=job_id,
        status="queued",
        total_chapters=len(chapter_ids),
        completed_chapters=0,
        current_chapter=None,
        current_chunk=None,
        total_chunks=None,
        eta_seconds=None,
        errors=[],
    )


@router.get("/generate/{job_id}", summary="Poll generation job status", response_model=JobStatus)
async def get_job_status(job_id: str) -> JobStatus:
    if job_id not in _jobs:
        raise HTTPException(404, detail=f"Job '{job_id}' not found.")
    j = _jobs[job_id]
    return JobStatus(
        job_id=j["job_id"],
        status=j["status"],
        total_chapters=j["total_chapters"],
        completed_chapters=j["completed_chapters"],
        current_chapter=j.get("current_chapter"),
        current_chunk=j.get("current_chunk"),
        total_chunks=j.get("total_chunks"),
        eta_seconds=j.get("eta_seconds"),
        errors=j["errors"],
    )


@router.post("/generate/{job_id}/cancel", summary="Cancel a running generation job")
async def cancel_job(job_id: str) -> dict[str, str]:
    if job_id not in _jobs:
        raise HTTPException(404, detail=f"Job '{job_id}' not found.")
    j = _jobs[job_id]
    if j["status"] not in ("queued", "running"):
        raise HTTPException(409, detail=f"Job is already in state '{j['status']}' — cannot cancel.")
    j["status"] = "cancelled"
    return {"job_id": job_id, "status": "cancelled"}


@router.delete("/generate/{job_id}", summary="Delete a completed job record")
async def delete_job(job_id: str) -> dict[str, str]:
    if job_id not in _jobs:
        raise HTTPException(404, detail=f"Job '{job_id}' not found.")
    j = _jobs[job_id]
    if j["status"] in ("queued", "running"):
        raise HTTPException(409, detail="Cannot delete an active job — cancel it first.")
    del _jobs[job_id]
    return {"job_id": job_id, "deleted": "true"}


# ---------------------------------------------------------------------------
# Voices
# ---------------------------------------------------------------------------

@router.get("/voices", summary="List available voices")
async def list_voices() -> list[dict[str, Any]]:
    """Returns voice names discovered from the voices/ directory."""
    _, voices_dir = _get_model_and_voices_dir()
    voices = []
    if not voices_dir.exists():
        return voices

    seen: set[str] = set()
    for ext in VOICE_EXTENSIONS:
        for path in voices_dir.glob(f"*{ext}"):
            name = path.stem
            if name not in seen:
                seen.add(name)
                voices.append({
                    "name": name,
                    "file": path.name,
                    "size_bytes": path.stat().st_size,
                })
    # Also check subdirectory voices/name/reference.*
    for subdir in voices_dir.iterdir():
        if subdir.is_dir():
            for ext in VOICE_EXTENSIONS:
                ref = subdir / f"reference{ext}"
                if ref.exists() and subdir.name not in seen:
                    seen.add(subdir.name)
                    voices.append({
                        "name":       subdir.name,
                        "file":       str(ref.relative_to(voices_dir)),
                        "size_bytes": ref.stat().st_size,
                    })
    return sorted(voices, key=lambda v: v["name"])


@router.post("/voices", summary="Upload a new reference voice")
async def upload_voice(
    file: UploadFile = File(...),
    name: str        = Form(""),
) -> dict[str, str]:
    """
    Upload a new reference voice file (WAV, MP3, M4A, FLAC).
    If `name` is empty, uses the uploaded filename stem.
    """
    _, voices_dir = _get_model_and_voices_dir()
    voices_dir.mkdir(parents=True, exist_ok=True)

    filename = file.filename or "voice.wav"
    suffix = Path(filename).suffix.lower()
    if suffix not in VOICE_EXTENSIONS:
        raise HTTPException(400, detail=f"Unsupported audio format '{suffix}'. Use: {VOICE_EXTENSIONS}")

    voice_name = name.strip() or Path(filename).stem
    voice_name = re.sub(r"[^\w-]", "_", voice_name)

    dest = voices_dir / f"{voice_name}{suffix}"
    data = await file.read()
    dest.write_bytes(data)

    return {"name": voice_name, "file": dest.name, "size_bytes": len(data)}


@router.delete("/voices/{voice_name}", summary="Remove a voice")
async def delete_voice(voice_name: str) -> dict[str, str]:
    _, voices_dir = _get_model_and_voices_dir()

    deleted: list[str] = []
    for ext in VOICE_EXTENSIONS:
        path = voices_dir / f"{voice_name}{ext}"
        if path.exists():
            path.unlink()
            deleted.append(path.name)
    subdir = voices_dir / voice_name
    if subdir.is_dir():
        shutil.rmtree(subdir)
        deleted.append(str(subdir.name) + "/")

    if not deleted:
        raise HTTPException(404, detail=f"Voice '{voice_name}' not found.")
    return {"name": voice_name, "deleted": ", ".join(deleted)}


@router.post("/voices/{voice_name}/preview", summary="Generate a short preview clip for a voice")
async def voice_preview(voice_name: str) -> Response:
    """Synthesise a short fixed phrase with the named voice and return WAV audio."""
    PREVIEW_TEXT = "Hello! This is a preview of this voice."
    audio, sr = _generate_wav_for_text(
        text=PREVIEW_TEXT,
        voice=voice_name,
        temperature=0.8,
        seed=42,
        chunk_size=230,
        sent_silence=0.35,
        para_silence=0.70,
    )
    return Response(content=_wav_bytes(audio, sr), media_type="audio/wav")


# ---------------------------------------------------------------------------
# Repair
# ---------------------------------------------------------------------------

@router.post("/repair/clip", summary="Generate replacement audio clip (text → WAV)")
async def repair_clip(req: RepairClipRequest) -> Response:
    """
    Generate a WAV clip for an arbitrary text snippet.
    Useful for manually splicing corrections into a chapter file.
    """
    audio, sr = _generate_wav_for_text(
        text=req.text,
        voice=req.voice,
        temperature=req.temperature,
        seed=req.seed,
    )
    return Response(content=_wav_bytes(audio, sr), media_type="audio/wav")


@router.post("/repair/patch", summary="Auto-patch: locate bad phrase via Whisper, splice replacement")
async def repair_patch(req: RepairPatchRequest) -> Response:
    """
    Find `bad_phrase` in the chapter WAV using Whisper word-level timestamps,
    then splice in a freshly generated `replacement` clip.

    Returns the patched WAV.

    Requires:
    - The chapter must have status 'done' and a recorded output_wav path.
    - `openai-whisper` must be installed.
    """
    if req.chapter_id not in _chapters:
        raise HTTPException(404, detail=f"Chapter '{req.chapter_id}' not found.")

    ch = _chapters[req.chapter_id]
    wav_path_str = ch.get("output_wav")
    if not wav_path_str or not Path(wav_path_str).exists():
        raise HTTPException(422, detail="Chapter WAV not found. Generate the chapter first.")

    chapter_wav_path = Path(wav_path_str)

    # ── Load chapter WAV ──────────────────────────────────────────────────────
    import torchaudio
    waveform, sr = torchaudio.load(str(chapter_wav_path))
    # Convert to mono float32 numpy
    audio_np = waveform.mean(dim=0).numpy().astype(np.float32)

    # ── Whisper transcription with word timestamps ─────────────────────────────
    try:
        import whisper as openai_whisper
    except ImportError:
        raise HTTPException(503, detail="openai-whisper is not installed. Run: pip install openai-whisper")

    # Load the smallest usable model (base.en); upgrade to medium if accuracy poor
    whisper_model = openai_whisper.load_model("base.en")
    result = whisper_model.transcribe(
        str(chapter_wav_path),
        word_timestamps=True,
        language="en",
    )

    # ── Locate bad_phrase in word-level timestamps ────────────────────────────
    # Flatten all word entries from all segments
    all_words: list[dict] = []
    for seg in result.get("segments", []):
        for w in seg.get("words", []):
            all_words.append(w)

    # Normalise for comparison
    def _norm(s: str) -> str:
        return re.sub(r"[^a-z0-9 ]", "", s.lower().strip())

    target_words = _norm(req.bad_phrase).split()
    n_target = len(target_words)
    source_words = [_norm(w["word"]) for w in all_words]

    match_start_idx: int | None = None
    for i in range(len(source_words) - n_target + 1):
        if source_words[i : i + n_target] == target_words:
            match_start_idx = i
            break

    if match_start_idx is None:
        raise HTTPException(
            422,
            detail=f"Phrase '{req.bad_phrase}' not found in Whisper transcription of chapter WAV.",
        )

    t_start = all_words[match_start_idx]["start"]
    t_end   = all_words[match_start_idx + n_target - 1]["end"]

    frame_start = int(t_start * sr)
    frame_end   = int(t_end   * sr)

    # ── Generate replacement clip ─────────────────────────────────────────────
    repl_audio, repl_sr = _generate_wav_for_text(
        text=req.replacement,
        voice=req.voice,
        temperature=req.temperature,
        seed=req.seed,
    )

    # Resample replacement if sample-rate differs (shouldn't, but be safe)
    if repl_sr != sr:
        import torchaudio.functional as F_audio
        repl_tensor = torch.tensor(repl_audio).unsqueeze(0)
        repl_audio  = F_audio.resample(repl_tensor, repl_sr, sr).squeeze(0).numpy()

    # ── Splice ────────────────────────────────────────────────────────────────
    before = audio_np[:frame_start]
    after  = audio_np[frame_end:]
    patched = np.concatenate([before, repl_audio, after])

    # ── Overwrite chapter WAV (and keep a .bak) ───────────────────────────────
    bak_path = chapter_wav_path.with_suffix(".bak.wav")
    shutil.copy2(str(chapter_wav_path), str(bak_path))
    sf.write(str(chapter_wav_path), patched, sr)

    return Response(content=_wav_bytes(patched, sr), media_type="audio/wav")


@router.post("/repair/regen", summary="Regenerate entire chapter with current script")
async def repair_regen(req: RepairRegenRequest, background_tasks: BackgroundTasks) -> dict[str, Any]:
    """
    Regenerate an entire chapter using its current text (useful after editing).
    This is a convenience wrapper that creates a single-chapter generation job.
    """
    if req.chapter_id not in _chapters:
        raise HTTPException(404, detail=f"Chapter '{req.chapter_id}' not found.")

    ch = _chapters[req.chapter_id]
    ch["status"] = "approved"  # ensure it will be picked up
    _save_project()

    gen_req = GenerateJobRequest(
        chapter_ids  = [req.chapter_id],
        voice        = req.voice,
        temperature  = req.temperature,
        chunk_size   = req.chunk_size,
        sent_silence = req.sent_silence,
        para_silence = req.para_silence,
        seed         = req.seed,
    )

    job_id = str(uuid.uuid4())
    job: dict[str, Any] = {
        "job_id":              job_id,
        "status":              "queued",
        "total_chapters":      1,
        "completed_chapters":  0,
        "chapter_ids":         [req.chapter_id],
        "current_chapter":     None,
        "current_chunk":       None,
        "total_chunks":        None,
        "eta_seconds":         None,
        "errors":              [],
        "created_at":          time.time(),
        "request":             gen_req.model_dump(),
    }
    _jobs[job_id] = job

    background_tasks.add_task(_run_generation_job, job_id, gen_req)

    return {
        "job_id":     job_id,
        "chapter_id": req.chapter_id,
        "status":     "queued",
        "message":    "Chapter regeneration queued. Poll GET /v2/generate/{job_id} for progress.",
    }


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

@router.post("/export", summary="Merge chapters into a single WAV or MP3")
async def export_audiobook(req: ExportRequest) -> Response:
    """
    Merge generated chapter WAVs into a single file.
    Chapters are concatenated in index order with a 2-second silence gap.
    """
    # Determine which chapters to include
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

    # Load and concatenate
    import torchaudio

    waveforms: list[np.ndarray] = []
    sr_ref: int | None = None

    for ch in selected:
        wav_path = Path(ch["output_wav"])
        if not wav_path.exists():
            raise HTTPException(422, detail=f"WAV file missing for chapter '{ch['title']}'.")
        wf, sr = torchaudio.load(str(wav_path))
        audio = wf.mean(dim=0).numpy().astype(np.float32)
        if sr_ref is None:
            sr_ref = sr
        elif sr != sr_ref:
            # Resample to common SR
            import torchaudio.functional as F_audio
            audio = F_audio.resample(torch.tensor(audio).unsqueeze(0), sr, sr_ref).squeeze(0).numpy()
        waveforms.append(audio)
        # 2-second gap between chapters
        waveforms.append(np.zeros(int(sr_ref * 2.0), dtype=np.float32))

    if not waveforms or sr_ref is None:
        raise HTTPException(500, detail="Failed to load any chapter audio.")

    # Remove trailing gap
    if waveforms:
        waveforms.pop()

    combined = np.concatenate(waveforms)

    fmt = req.format.lower()
    if fmt == "mp3":
        try:
            from pydub import AudioSegment
            wav_buf = io.BytesIO()
            sf.write(wav_buf, combined, sr_ref, format="WAV")
            wav_buf.seek(0)
            seg = AudioSegment.from_wav(wav_buf)
            mp3_buf = io.BytesIO()
            seg.export(mp3_buf, format="mp3", bitrate="192k")
            return Response(
                content=mp3_buf.getvalue(),
                media_type="audio/mpeg",
                headers={"Content-Disposition": f'attachment; filename="{req.output_name}.mp3"'},
            )
        except ImportError:
            # Fall back to WAV if pydub not installed
            fmt = "wav"

    buf = io.BytesIO()
    sf.write(buf, combined, sr_ref, format="WAV")
    return Response(
        content=buf.getvalue(),
        media_type="audio/wav",
        headers={"Content-Disposition": f'attachment; filename="{req.output_name}.wav"'},
    )


# ---------------------------------------------------------------------------
# Watermark check
# ---------------------------------------------------------------------------

@router.post("/watermark/check", summary="Detect Perth watermark in uploaded audio")
async def watermark_check(file: UploadFile = File(...)) -> dict[str, Any]:
    """
    Check whether an uploaded audio file contains the Resemble AI Perth watermark.

    Requires `resemble-perth` (already in pyproject.toml as `resemble-perth @ git+…`).
    """
    data = await file.read()
    tmp = Path(tempfile.mktemp(suffix=Path(file.filename or "audio.wav").suffix))
    tmp.write_bytes(data)

    try:
        import perth
        detector = perth.PerthImperceptibleWatermarker()
        result = detector.detect_watermark(str(tmp))
        watermarked = bool(result)
        return {
            "filename":    file.filename,
            "watermarked": watermarked,
            "detail":      result if isinstance(result, dict) else str(result),
        }
    except ImportError:
        raise HTTPException(
            503,
            detail="resemble-perth is not installed or not importable. Check your environment.",
        )
    except Exception as exc:
        raise HTTPException(500, detail=f"Watermark detection failed: {exc}")
    finally:
        tmp.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Mount instructions (shown at bottom for clarity)
# ---------------------------------------------------------------------------
# To add the v2 API to the existing chatterbox_api_server.py, add these two lines
# after the app is created:
#
#   from chatterbox_api_v2 import router as v2_router
#   app.include_router(v2_router)
#
# No other changes are required — all endpoints are self-contained in this module.
