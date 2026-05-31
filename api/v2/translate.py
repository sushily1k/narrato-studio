"""
Narrato v2 Translation Router

Provides NLLB-200 powered translation pipeline for multilingual audiobook production.

Endpoints (prefix /v2/translate):
  GET  /languages         — list all 23 supported languages
  POST /start             — launch async translation job
  GET  /{job_id}          — poll translation job status
  POST /{job_id}/cancel   — cancel a running job
  POST /skip              — mark all chapters as translation_status="skipped"
"""

from __future__ import annotations

import asyncio
import time
import uuid
from typing import Any

import torch
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel

from api.core.auth import User, get_current_user
from api.v2.router import _chapters, _save_project, _save_translated_script

router = APIRouter(prefix="/v2/translate", tags=["translate"])

# ---------------------------------------------------------------------------
# Language registry — 23 Chatterbox-supported languages with NLLB-200 codes
# ---------------------------------------------------------------------------

SUPPORTED_LANGUAGES: dict[str, tuple[str, str]] = {
    "ar": ("Arabic",     "arb_Arab"),
    "da": ("Danish",     "dan_Latn"),
    "de": ("German",     "deu_Latn"),
    "el": ("Greek",      "ell_Grek"),
    "en": ("English",    "eng_Latn"),
    "es": ("Spanish",    "spa_Latn"),
    "fi": ("Finnish",    "fin_Latn"),
    "fr": ("French",     "fra_Latn"),
    "he": ("Hebrew",     "heb_Hebr"),
    "hi": ("Hindi",      "hin_Deva"),
    "it": ("Italian",    "ita_Latn"),
    "ja": ("Japanese",   "jpn_Jpan"),
    "ko": ("Korean",     "kor_Hang"),
    "ms": ("Malay",      "zsm_Latn"),
    "nl": ("Dutch",      "nld_Latn"),
    "no": ("Norwegian",  "nob_Latn"),
    "pl": ("Polish",     "pol_Latn"),
    "pt": ("Portuguese", "por_Latn"),
    "ru": ("Russian",    "rus_Cyrl"),
    "sv": ("Swedish",    "swe_Latn"),
    "sw": ("Swahili",    "swh_Latn"),
    "tr": ("Turkish",    "tur_Latn"),
    "zh": ("Chinese",    "zho_Hans"),
}

NLLB_MODEL_ID = "facebook/nllb-200-distilled-600M"

# ---------------------------------------------------------------------------
# Lazy model state — loaded on first translation request
# ---------------------------------------------------------------------------

_NLLB_TOKENIZER = None
_NLLB_MODEL = None


def _is_nllb_cached() -> bool:
    """Return True only if the NLLB model config is present in the HF cache."""
    try:
        from huggingface_hub import try_to_load_from_cache
        result = try_to_load_from_cache(NLLB_MODEL_ID, "config.json")
        return result is not None
    except Exception:
        return False


def _get_device() -> torch.device:
    if torch.cuda.is_available():
        return torch.device("cuda")
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def _load_nllb() -> tuple[Any, Any]:
    """Load NLLB tokenizer and model lazily; cache in module globals."""
    global _NLLB_TOKENIZER, _NLLB_MODEL

    if _NLLB_TOKENIZER is not None and _NLLB_MODEL is not None:
        return _NLLB_TOKENIZER, _NLLB_MODEL

    if not _is_nllb_cached():
        raise HTTPException(
            status_code=503,
            detail=(
                "Translation model not yet downloaded. It will be available once "
                f"{NLLB_MODEL_ID} downloads."
            ),
        )

    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    device = _get_device()
    print(f"[narrato] Loading NLLB-200 on {device}…", flush=True)
    tokenizer = AutoTokenizer.from_pretrained(NLLB_MODEL_ID)
    model = AutoModelForSeq2SeqLM.from_pretrained(NLLB_MODEL_ID)
    model.to(device)
    model.eval()
    print("[narrato] NLLB-200 ready.", flush=True)

    _NLLB_TOKENIZER = tokenizer
    _NLLB_MODEL = model
    return _NLLB_TOKENIZER, _NLLB_MODEL


# ---------------------------------------------------------------------------
# Core translation helpers
# ---------------------------------------------------------------------------

def _translate_paragraph(
    text: str,
    src_nllb: str,
    tgt_nllb: str,
    tokenizer: Any,
    model: Any,
) -> str:
    """Translate a single paragraph (≤512 tokens)."""
    device = next(model.parameters()).device
    inputs = tokenizer(
        text,
        return_tensors="pt",
        src_lang=src_nllb,
        truncation=True,
        max_length=512,
    )
    inputs = {k: v.to(device) for k, v in inputs.items()}
    forced_bos = tokenizer.convert_tokens_to_ids(tgt_nllb)
    with torch.no_grad():
        translated_tokens = model.generate(
            **inputs,
            forced_bos_token_id=forced_bos,
            max_length=512,
        )
    return tokenizer.batch_decode(translated_tokens, skip_special_tokens=True)[0]


def _translate_text(
    text: str,
    src_nllb: str,
    tgt_nllb: str,
    tokenizer: Any,
    model: Any,
) -> str:
    """
    Translate full chapter text.

    Splits on double-newlines so each paragraph is translated independently
    (NLLB-200 has a 512-token limit), then rejoins with \\n\\n.
    """
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    if not paragraphs:
        return text

    translated_paragraphs: list[str] = []
    for para in paragraphs:
        translated_paragraphs.append(
            _translate_paragraph(para, src_nllb, tgt_nllb, tokenizer, model)
        )

    return "\n\n".join(translated_paragraphs)


# ---------------------------------------------------------------------------
# Translation job state
# ---------------------------------------------------------------------------

_translate_jobs: dict[str, dict[str, Any]] = {}


# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------

class TranslateStartRequest(BaseModel):
    source_lang: str
    target_lang: str
    chapter_ids: list[str] | None = None


class TranslateJobOut(BaseModel):
    job_id: str
    status: str
    source_lang: str
    target_lang: str
    total_chapters: int
    completed_chapters: int
    current_chapter: str | None
    errors: list[str]


# ---------------------------------------------------------------------------
# Background job runner
# ---------------------------------------------------------------------------

async def _run_translate_job(job_id: str) -> None:
    job = _translate_jobs[job_id]
    job["status"] = "running"

    source_lang: str = job["source_lang"]
    target_lang: str = job["target_lang"]
    chapter_ids: list[str] = job["chapter_ids"]

    src_nllb = SUPPORTED_LANGUAGES[source_lang][1]
    tgt_nllb = SUPPORTED_LANGUAGES[target_lang][1]

    # Load model in executor to avoid blocking the event loop
    loop = asyncio.get_event_loop()
    try:
        tokenizer, model = await loop.run_in_executor(None, _load_nllb)
    except HTTPException as exc:
        job["status"] = "failed"
        job["errors"].append(exc.detail)
        return
    except Exception as exc:
        job["status"] = "failed"
        job["errors"].append(f"Model load failed: {exc}")
        return

    chapters_to_run = [_chapters[cid] for cid in chapter_ids if cid in _chapters]

    for ch in chapters_to_run:
        if job["status"] == "cancelled":
            break

        job["current_chapter"] = ch["id"]
        ch["translation_status"] = "pending"

        try:
            translated = await loop.run_in_executor(
                None,
                _translate_text,
                ch["text"],
                src_nllb,
                tgt_nllb,
                tokenizer,
                model,
            )
            ch["translated_text"] = translated
            ch["source_language"] = source_lang
            ch["target_language"] = target_lang
            ch["translation_status"] = "done"
            _save_translated_script(ch)
        except Exception as exc:
            ch["translation_status"] = "none"
            job["errors"].append(f"{ch['title']}: {exc}")

        _save_project()
        job["completed_chapters"] += 1
        await asyncio.sleep(0)

    if job["status"] != "cancelled":
        job["status"] = "done"

    job["current_chapter"] = None


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/languages", summary="List all supported translation languages")
async def list_languages(
    user: User = Depends(get_current_user),
) -> list[dict[str, str]]:
    return [
        {"iso": iso, "name": name, "nllb_code": nllb_code}
        for iso, (name, nllb_code) in SUPPORTED_LANGUAGES.items()
    ]


@router.post("/start", summary="Start async translation job", response_model=TranslateJobOut)
async def start_translation(
    req: TranslateStartRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
) -> TranslateJobOut:
    # Validate language codes
    if req.source_lang not in SUPPORTED_LANGUAGES:
        raise HTTPException(
            400,
            detail=f"Unsupported source_lang '{req.source_lang}'. "
                   f"Options: {sorted(SUPPORTED_LANGUAGES)}",
        )
    if req.target_lang not in SUPPORTED_LANGUAGES:
        raise HTTPException(
            400,
            detail=f"Unsupported target_lang '{req.target_lang}'. "
                   f"Options: {sorted(SUPPORTED_LANGUAGES)}",
        )
    if req.source_lang == req.target_lang:
        raise HTTPException(400, detail="source_lang and target_lang must be different.")

    # Check model availability before queuing
    if not _is_nllb_cached():
        raise HTTPException(
            503,
            detail=(
                "Translation model not yet downloaded. It will be available once "
                f"{NLLB_MODEL_ID} downloads."
            ),
        )

    # Resolve chapter list
    if req.chapter_ids is None:
        chapter_ids = [
            ch["id"]
            for ch in sorted(_chapters.values(), key=lambda c: c["index"])
        ]
    else:
        chapter_ids = req.chapter_ids

    if not chapter_ids or not _chapters:
        raise HTTPException(422, detail="No chapters available to translate.")

    missing = [cid for cid in chapter_ids if cid not in _chapters]
    if missing:
        raise HTTPException(404, detail=f"Unknown chapter IDs: {missing}")

    job_id = str(uuid.uuid4())
    job: dict[str, Any] = {
        "job_id":             job_id,
        "status":             "queued",
        "source_lang":        req.source_lang,
        "target_lang":        req.target_lang,
        "total_chapters":     len(chapter_ids),
        "completed_chapters": 0,
        "chapter_ids":        chapter_ids,
        "current_chapter":    None,
        "errors":             [],
        "created_at":         time.time(),
    }
    _translate_jobs[job_id] = job
    background_tasks.add_task(_run_translate_job, job_id)

    return TranslateJobOut(
        job_id=job_id,
        status="queued",
        source_lang=req.source_lang,
        target_lang=req.target_lang,
        total_chapters=len(chapter_ids),
        completed_chapters=0,
        current_chapter=None,
        errors=[],
    )


@router.get("/{job_id}", summary="Poll translation job status", response_model=TranslateJobOut)
async def get_translate_job(
    job_id: str,
    user: User = Depends(get_current_user),
) -> TranslateJobOut:
    if job_id not in _translate_jobs:
        raise HTTPException(404, detail=f"Translation job '{job_id}' not found.")
    j = _translate_jobs[job_id]
    return TranslateJobOut(
        job_id=j["job_id"],
        status=j["status"],
        source_lang=j["source_lang"],
        target_lang=j["target_lang"],
        total_chapters=j["total_chapters"],
        completed_chapters=j["completed_chapters"],
        current_chapter=j.get("current_chapter"),
        errors=j["errors"],
    )


@router.post("/{job_id}/cancel", summary="Cancel a running translation job")
async def cancel_translate_job(
    job_id: str,
    user: User = Depends(get_current_user),
) -> dict[str, str]:
    if job_id not in _translate_jobs:
        raise HTTPException(404, detail=f"Translation job '{job_id}' not found.")
    j = _translate_jobs[job_id]
    if j["status"] not in ("queued", "running"):
        raise HTTPException(409, detail=f"Job is already '{j['status']}'.")
    j["status"] = "cancelled"
    return {"job_id": job_id, "status": "cancelled"}


@router.post("/skip", summary="Mark all chapters as translation skipped")
async def skip_translation(
    user: User = Depends(get_current_user),
) -> dict[str, int]:
    if not _chapters:
        raise HTTPException(422, detail="No chapters available.")
    count = 0
    for ch in _chapters.values():
        ch["translation_status"] = "skipped"
        count += 1
    _save_project()
    return {"skipped_count": count}
