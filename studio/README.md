# Chatterbox Studio — Web UI

A local-first audiobook production platform running on Apple Silicon Macs.
Built with Next.js 16, TypeScript, Tailwind CSS, and shadcn/ui.

## Quick start

```bash
cd studio
npm install
npm run dev
# → http://localhost:3000
```

The API server must be running on port 8765 before using the UI.
Start both together with the launcher script in the repo root:

```bash
./start_studio.sh
```

## Environment

| Variable | Default | Description |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8765` | Chatterbox API base URL |

Create a `.env.local` file in this directory to override:

```
NEXT_PUBLIC_API_URL=http://localhost:8765
```

## Production pipeline

| Stage | Route | Description |
|---|---|---|
| 1. Ingest & Cleanup | `/ingest` | Upload manuscript, configure cleanup, detect chapters |
| 2. Script Editor | `/editor` | Review and edit per-chapter scripts |
| 3. Audiobook Studio | `/generate` | Select voice, configure settings, generate audio |
| 4. Repair Studio | `/repair` | Fix errors with regenerate, clip, or auto-patch |
| Voice Library | `/voices` | Manage voice reference files |
| Export | `/export` | Download finished audiobook (MP3, WAV, or M4B) |

## Development

```bash
npm run dev      # dev server with hot reload
npm run build    # production build
npm run lint     # run ESLint
```

## Architecture

```
studio/
  app/           # Next.js App Router pages
  components/
    layout/      # Sidebar, Header
    ingest/      # ManuscriptUpload, CleanupWizard, ChapterPreview
    editor/      # ChapterList, ScriptEditor
    generate/    # VoiceSelector, GenerationSettings, ChapterQueue, ProgressCard
    repair/      # RepairTabs, AutoPatchForm
    voices/      # VoiceCard, VoiceUpload
    shared/      # AudioPlayer, StatusBadge
    ui/          # shadcn/ui primitives
  lib/
    api.ts       # Typed fetch client for port 8765
    types.ts     # Shared TypeScript types
```
