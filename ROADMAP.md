# Chatterbox Studio — Product Roadmap

## Vision

A local-first, voice-cloning audiobook production platform for authors and publishers.
Runs entirely on Apple Silicon. No subscriptions, no API fees, no cloud dependency.

---

## Architecture

```
┌─────────────────────────────────────────┐
│         Web UI  (Next.js / React)        │  Phase 2
│         http://localhost:3000            │
└────────────────┬────────────────────────┘
                 │ REST + WebSocket
┌────────────────▼────────────────────────┐
│      Chatterbox API Server  (Python)     │  Phase 1 ✅ + Phase 2 extensions
│      FastAPI  ·  port 8765              │
│  TTS · Repair · Whisper · Manuscript    │
└────────────────┬────────────────────────┘
                 │
┌────────────────▼────────────────────────┐
│        Chatterbox CLI  (Rust)           │  Phase 3
│        Thin client → calls API server   │
└─────────────────────────────────────────┘
```

---

## Production Pipeline (all four stages in UI and CLI)

```
┌──────────────┐   ┌──────────────┐   ┌──────────────┐   ┌──────────────┐
│   INGEST &   │ → │   REVIEW &   │ → │   GENERATE   │ → │   REPAIR &   │
│   CLEANUP    │   │   EDIT       │   │              │   │   EXPORT     │
└──────────────┘   └──────────────┘   └──────────────┘   └──────────────┘
  Upload manuscript  Edit per-chapter   TTS batch queue    Fix errors,
  Cleanup wizard     scripts inline     Live progress      merge, export
```

---

## Phase 1 — Foundation ✅ Complete

- Chatterbox Turbo TTS engine with Apple Silicon MPS GPU support
- Sentence-aware chunking (max 230 chars) to stay under speech-token cap
- Batch CLI generator (`generate_audiobook_cli.py`) with `--resume`, range filtering
- Manuscript processor (`process_manuscript.py`) — Markdown → clean TTS scripts (book-specific)
- OpenAI-compatible local API server (`chatterbox_api_server.py`) on port 8765
- OpenClaw integration via `host.docker.internal:8765`
- One-shot installer (`install.sh`) + plain-text guide (`Install_info.txt`)
- Basic Gradio UIs for TTS and audiobook generation
- Memory leak fix: `del wav` + `torch.mps.empty_cache()` after every chunk
- Proven: 44-chapter audiobook (89,323 words → 533 min audio, 0 failures)

**Branch:** `master`

---

## Phase 2 — MVP Product  🔨 In Progress

**Branch:** `develop` → merge to `master` on completion
**Feature branches:** `feature/manuscript-cleaner`, `feature/api-v2`, `feature/web-ui`

### 2A — ManuscriptCleaner Engine (`feature/manuscript-cleaner`)

Refactor `process_manuscript.py` into a reusable, configurable Python class.
Shared engine for UI wizard, CLI, and API server.

```python
from chatterbox.manuscript import ManuscriptCleaner

cleaner = ManuscriptCleaner(
    numbers="expand",        # expand | literal | raw
    bullets="prose",         # prose | numbered | skip
    headings="announce",     # announce | skip | custom
    tables="announce_read",  # announce_read | placeholder
    urls="remove",           # remove | placeholder | keep
    worksheets="placeholder",
)
chapters = cleaner.process("manuscript.md")
# → list of Chapter(title, slug, text, word_count)
```

**Number normalisation rules:**
| Raw | Expanded |
|-----|----------|
| `$50,000` | fifty thousand dollars |
| `10.5%` | ten point five percent |
| `2x` | two times |
| `$1M / $2B` | one million / two billion dollars |
| `401(k)` | four-oh-one-k |
| `Q1 2026` | Q1 twenty twenty-six |
| `1st, 2nd` | first, second |

**Table handling:**
- **Default — Announce & Read:** *"The following table has N columns: col1, col2, col3."* then each row as a prose sentence. Number normalisation applies inside rows.
- **Option 2 — Skip with placeholder:** *"For the complete table, please refer to the print or digital edition."*

**Supported input formats:** `.md`, `.txt`, `.docx`

---

### 2B — API v2 Extensions (`feature/api-v2`)

Extend `chatterbox_api_server.py` with endpoints for all four pipeline stages.

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/v2/ingest` | POST | Upload manuscript, returns raw chapter list |
| `/v2/ingest/clean` | POST | Upload + cleanup options, returns cleaned chapters |
| `/v2/ingest/preview` | POST | Preview cleaned text before committing |
| `/v2/chapters` | GET | List chapters in current project |
| `/v2/chapters/{id}` | GET/PUT | Get or edit a chapter script |
| `/v2/generate` | POST | Start batch generation job |
| `/v2/generate/{job_id}` | GET | Poll job status + per-chapter progress |
| `/v2/generate/{job_id}/stream` | WS | WebSocket live progress stream |
| `/v2/voices` | GET/POST | List and add reference voices |
| `/v2/voices/{name}/preview` | POST | Generate short preview clip |
| `/v2/repair/clip` | POST | Generate replacement clip for manual splice |
| `/v2/repair/patch` | POST | Auto-patch: Whisper align + splice |
| `/v2/repair/regen` | POST | Regenerate specific chapter |
| `/v2/export` | POST | Merge chapters, convert format |
| `/v2/watermark` | POST | Detect Perth watermark in file |

---

### 2C — Web UI (`feature/web-ui`)

**Stack:** Next.js 14, React, TypeScript, Tailwind CSS, shadcn/ui

**Design:** Clean, dark/light mode, comparable to ElevenLabs in polish.

**Screens:**

#### Ingest & Cleanup Studio
- Drag-and-drop upload (.md, .txt, .docx)
- Cleanup wizard:
  - Numbers: expand / literal / raw
  - Bullets: prose / numbered / skip
  - Headings: announce / skip
  - Tables: announce & read / skip with placeholder
  - URLs: remove / placeholder / keep
  - Worksheets: placeholder / skip
- Chapter detection preview — list of detected chapters
- "Process Manuscript" → proceeds to Script Editor

#### Script Editor
- Chapter list sidebar
- Per-chapter text editor (Monaco or CodeMirror)
- Word count, estimated audio duration
- "Approve All" or approve per chapter
- Proceeds to Generate

#### Audiobook Studio (Generate)
- Voice selector (dropdown of voices/ files)
- Generation settings (temperature, silence, chunk size)
- Chapter queue with status: Pending / Generating / Done / Failed
- Live progress: current chapter + chunk X/Y + ETA
- Per-chapter audio player — listen before exporting
- Pause / Resume / Cancel

#### Repair Studio
- **Flow 1 — Regenerate Chapter:** Select chapter, edit script inline, regenerate
- **Flow 2 — Generate Clip:** Paste corrected text, download WAV, GarageBand tip
- **Flow 3 — Auto-Patch:** Select chapter, enter bad phrase + correction, auto-splice with Whisper alignment

#### Voice Library
- Upload new reference voices (MP3/WAV)
- Name, preview, set as default
- Watermark detection per file

#### Export
- Select chapters to include
- Output format: WAV / MP3
- Merge all into single file option
- Download as zip

---

## Phase 3 — CLI (Rust) 🔜

**Branch:** `feature/cli-rust`

Single self-contained binary. Calls the local API server — no Python dependency for end users.

```bash
# Installation
brew install chatterbox-studio

# Full pipeline
chatterbox ingest manuscript.md --interactive        # cleanup wizard in terminal
chatterbox ingest manuscript.md --numbers expand --tables announce-read
chatterbox scripts list                              # show detected chapters
chatterbox scripts edit 04                           # open chapter in $EDITOR
chatterbox generate --voice sushil --resume          # batch TTS
chatterbox generate --only 04,07 --voice sushil      # specific chapters
chatterbox repair clip "corrected sentence" --voice sushil
chatterbox repair patch chapter.wav --find "..." --replace "..."
chatterbox repair regen 04                           # regenerate chapter 04
chatterbox export --merge --format mp3               # single merged file
chatterbox voices list                               # list available voices
chatterbox voices add my_voice.mp3 --name sushil     # register voice
chatterbox watermark check file.wav                  # detect watermark
chatterbox studio                                    # launch web UI
```

**Why Rust:**
- Single binary, `brew install`, no virtual env, no `pip install`
- Sub-100ms startup vs 3-5s for Python
- Thin HTTP client — all AI logic stays in the Python API server
- Cross-platform path: macOS → Linux → Windows

---

## Phase 4 — Distribution & Monetisation 🔜

- Homebrew tap: `brew install chatterbox-studio`
- Product website (chatterboxstudio.ai or similar)
- Productised service: authors upload manuscript + voice clip → receive audiobook files
- Self-hosted server mode: Mac Mini M4 Pro, serve a team

---

## Git Branching Strategy

```
master          ← stable, Phase 1 complete, always shippable
└── develop     ← integration branch for Phase 2
    ├── feature/manuscript-cleaner   ← ManuscriptCleaner class
    ├── feature/api-v2               ← API endpoint extensions  
    ├── feature/web-ui               ← Next.js frontend
    └── feature/cli-rust             ← Rust CLI
```

**Flow:** feature branch → PR to `develop` → integration test → PR to `master`

---

## Known Limitations (current)

- Perth watermark on all generated audio (Resemble AI, inaudible, survives re-encoding)
- English-only (Chatterbox Turbo is English only; multilingual model available separately)
- `process_manuscript.py` is book-specific, not generalised yet (Phase 2A fixes this)
- No chunk-level audio cache — repair requires Whisper alignment or full chapter regen
- MP3 export requires `pydub` + `ffmpeg` (optional dependency)
