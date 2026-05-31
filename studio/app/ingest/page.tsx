"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, ChevronLeft, Loader } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ManuscriptUpload } from "@/components/ingest/ManuscriptUpload";
import { CleanupWizard } from "@/components/ingest/CleanupWizard";
import { api } from "@/lib/api";
import { projectStore, useProjectStore } from "@/lib/store";
import type { Chapter } from "@/lib/types";

type Stage = "upload" | "preview" | "committed";

function minutesToDisplay(mins: number): string {
  if (mins < 1) return "<1 min";
  const h = Math.floor(mins / 60);
  const m = Math.round(mins % 60);
  return h === 0 ? `~${m} min` : `~${h}h ${m}m`;
}

// ── Kindle-like reader pane ────────────────────────────────────────────────
const INITIAL_LIMIT = 500;
const STEP_LIMIT    = 1500;

function ReaderPane({ chapter }: { chapter: Chapter }) {
  const [limit, setLimit] = useState(INITIAL_LIMIT);

  // Reset expansion when chapter changes
  useEffect(() => { setLimit(INITIAL_LIMIT); }, [chapter.id]);

  const text      = chapter.text ?? "";
  const shown     = text.slice(0, limit);
  const remaining = text.length - shown.length;
  const canStep   = limit === INITIAL_LIMIT && remaining > 0;
  const canFull   = limit === STEP_LIMIT && remaining > 0;

  return (
    <div className="h-full overflow-y-auto" style={{ background: "#FAF6F0" }}>
      <div className="mx-auto max-w-2xl px-10 py-12">
        <p
          className="mb-2 text-xs font-semibold uppercase tracking-widest"
          style={{ color: "#9B7B5A" }}
        >
          Chapter Preview
        </p>
        <h2
          className="mb-8 text-2xl font-bold leading-snug"
          style={{ fontFamily: "Georgia, 'Palatino Linotype', serif", color: "#1C0E05" }}
        >
          {chapter.title}
        </h2>

        <p
          className="whitespace-pre-wrap"
          style={{
            fontFamily: "Georgia, 'Palatino Linotype', serif",
            fontSize:   17,
            lineHeight: 1.9,
            color:      "#2C1810",
          }}
        >
          {shown}
        </p>

        {(canStep || canFull) && (
          <div className="mt-0">
            {/* Fade veil */}
            <div
              className="pointer-events-none"
              style={{
                height:     48,
                marginTop:  -48,
                background: "linear-gradient(to bottom, transparent, #FAF6F0)",
              }}
            />
            <div className="flex items-center gap-3 pt-3">
              <div className="flex-1 border-t" style={{ borderColor: "rgba(139,90,43,0.15)" }} />
              <button
                onClick={() => setLimit(canStep ? STEP_LIMIT : text.length)}
                className="rounded-md border px-4 py-1.5 text-xs font-medium transition-colors"
                style={{
                  borderColor:     "rgba(139,90,43,0.25)",
                  background:      "#FFF8F0",
                  color:           "#7A4520",
                }}
              >
                {canStep
                  ? `Expand +${Math.min(STEP_LIMIT - INITIAL_LIMIT, remaining).toLocaleString()} chars`
                  : `Show full chapter`}
                {" "}
                <span style={{ color: "#9B7B5A" }}>
                  ({remaining.toLocaleString()} remaining)
                </span>
              </button>
              <div className="flex-1 border-t" style={{ borderColor: "rgba(139,90,43,0.15)" }} />
            </div>
          </div>
        )}

        {!canStep && !canFull && text.length > INITIAL_LIMIT && (
          <div
            className="mt-10 border-t pt-4 text-center text-xs"
            style={{ borderColor: "rgba(139,90,43,0.12)", color: "#9B7B5A" }}
          >
            End of chapter · {text.length.toLocaleString()} characters · {chapter.wordCount.toLocaleString()} words
          </div>
        )}
      </div>
    </div>
  );
}

// ── Left-panel chapter list ────────────────────────────────────────────────
function ChapterList({
  chapters,
  selectedId,
  onSelect,
}: {
  chapters: Chapter[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}) {
  const totalWords = chapters.reduce((sum, c) => sum + c.wordCount, 0);
  const totalMins  = chapters.reduce((sum, c) => sum + c.estimatedMinutes, 0);

  return (
    <div className="flex h-full flex-col">
      <div className="shrink-0 border-b border-zinc-800 px-4 py-3">
        <p className="text-xs text-zinc-500">
          {chapters.length} chapters · {totalWords.toLocaleString()} words · {minutesToDisplay(totalMins)}
        </p>
      </div>
      <ul className="flex-1 overflow-y-auto divide-y divide-zinc-800/40">
        {chapters.map((ch, idx) => {
          const active = selectedId === ch.id;
          return (
            <li key={ch.id}>
              <button
                onClick={() => onSelect(ch.id)}
                className={[
                  "flex w-full items-start gap-3 px-4 py-3 text-left transition-colors",
                  active
                    ? "bg-indigo-500/10 border-r-2 border-indigo-500"
                    : "hover:bg-white/[0.02] border-r-2 border-transparent",
                ].join(" ")}
              >
                <span className="mt-0.5 w-5 shrink-0 text-right text-xs tabular-nums text-zinc-600">
                  {idx + 1}
                </span>
                <div className="min-w-0 flex-1">
                  <p className={`truncate text-sm ${active ? "text-indigo-200" : "text-zinc-300"}`}>
                    {ch.title}
                  </p>
                  <p className="mt-0.5 text-xs text-zinc-600">
                    {ch.wordCount.toLocaleString()} w · {minutesToDisplay(ch.estimatedMinutes)}
                  </p>
                </div>
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

// ── Step indicator (upload stage only) ────────────────────────────────────
function StepIndicator({ stage }: { stage: Stage }) {
  const steps = ["Upload", "Preview", "Confirm"] as const;
  return (
    <div className="mb-8 flex items-center gap-3 text-xs text-zinc-600">
      {steps.map((label, i) => {
        const done   = (stage === "preview" && i === 0) || (stage === "committed" && i < 2);
        const active = (stage === "upload" && i === 0) || (stage === "preview" && i === 1) || (stage === "committed" && i === 2);
        return (
          <span key={label} className="flex items-center gap-3">
            <span
              className={[
                "flex h-5 w-5 items-center justify-center rounded-full text-[10px] font-bold",
                active ? "bg-indigo-500 text-white" : done ? "bg-emerald-500/20 text-emerald-400" : "bg-zinc-800 text-zinc-600",
              ].join(" ")}
            >
              {done ? "✓" : i + 1}
            </span>
            <span className={active ? "text-zinc-200" : ""}>{label}</span>
            {i < 2 && <span className="text-zinc-800">—</span>}
          </span>
        );
      })}
    </div>
  );
}

// ── Page ───────────────────────────────────────────────────────────────────
export default function IngestPage() {
  const router = useRouter();
  // State lives in the shared store, so navigating away and back never loses it.
  const { ingest } = useProjectStore();
  const { stage, options, previewChapters: chapters, selectedId } = ingest;
  const file = projectStore.getFile();

  // Transient, request-scoped UI state only.
  const [processing, setProcessing] = useState(false);
  const [committing, setCommitting] = useState(false);
  const [error, setError]           = useState<string | null>(null);

  const setStage      = (s: Stage)   => projectStore.patchIngest({ stage: s });
  const setSelectedId = (id: string) => projectStore.patchIngest({ selectedId: id });

  const selectedChapter = chapters.find((c) => c.id === selectedId) ?? chapters[0] ?? null;

  const handlePreview = async () => {
    if (!file) { setError("Select a manuscript file first."); return; }
    setProcessing(true);
    setError(null);
    try {
      const result = await api.ingest.preview(file, options);
      projectStore.patchIngest({
        previewChapters: result.chapters,
        selectedId:      result.chapters[0]?.id ?? null,
        stage:           "preview",
      });
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Preview failed");
    } finally {
      setProcessing(false);
    }
  };

  const handleCommit = async () => {
    if (!file) {
      setError("Your file was cleared on reload — re-select it to commit.");
      return;
    }
    setCommitting(true);
    setError(null);
    try {
      const result = await api.ingest.clean(file, options);
      projectStore.patchIngest({
        previewChapters: result.chapters,
        selectedId:      result.chapters[0]?.id ?? null,
        stage:           "committed",
      });
      // Publish committed chapters + refresh project summary for every other screen.
      projectStore.setChapters(result.chapters);
      projectStore.hydrate();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Processing failed");
    } finally {
      setCommitting(false);
    }
  };

  const handleReset = () => {
    projectStore.resetIngest();
    setError(null);
  };

  // ── Upload stage — centered single-column ──────────────────────────────
  if (stage === "upload") {
    return (
      <div className="mx-auto max-w-3xl px-6 py-8">
        <div className="mb-8">
          <h1 className="text-2xl font-bold tracking-tight text-zinc-100">Ingest & Cleanup</h1>
          <p className="mt-1.5 text-sm text-zinc-500">
            Upload your manuscript and configure how the text should be cleaned up for narration.
          </p>
        </div>

        <StepIndicator stage={stage} />

        <div className="space-y-8">
          <section>
            <h2 className="mb-3 text-xs font-semibold uppercase tracking-widest text-zinc-600">Manuscript</h2>
            <ManuscriptUpload
              onFileSelected={(f) => { projectStore.setFile(f); projectStore.patchIngest({ previewChapters: [] }); }}
              selectedFile={file}
              onClear={handleReset}
            />
          </section>

          {file && (
            <section>
              <h2 className="mb-3 text-xs font-semibold uppercase tracking-widest text-zinc-600">
                Cleanup Options
              </h2>
              <CleanupWizard options={options} onChange={(o) => projectStore.patchIngest({ options: o })} />
            </section>
          )}

          {error && (
            <div className="rounded-xl border border-red-500/20 bg-red-500/5 px-4 py-3 text-sm text-red-400">
              {error}
            </div>
          )}

          {file && (
            <Button
              onClick={handlePreview}
              disabled={processing}
              size="lg"
              className="w-full bg-indigo-600 text-white hover:bg-indigo-500"
            >
              {processing ? (
                <><Loader className="mr-2 h-4 w-4 animate-spin" />Previewing…</>
              ) : (
                "Preview Cleaned Manuscript"
              )}
            </Button>
          )}
        </div>
      </div>
    );
  }

  // ── Preview + Committed stages — full-height split panel ───────────────
  return (
    <div className="flex h-full flex-col">
      {/* Pinned top action bar */}
      <div className="flex shrink-0 items-center justify-between gap-4 border-b border-zinc-800 bg-zinc-950/80 px-5 py-3">
        {stage === "preview" ? (
          <>
            <button
              onClick={() => setStage("upload")}
              className="flex items-center gap-1.5 text-sm text-zinc-400 transition-colors hover:text-zinc-200"
            >
              <ChevronLeft className="h-4 w-4" />
              Back to Options
            </button>

            {error ? (
              <span className="text-xs text-red-400">{error}</span>
            ) : (
              <span className="text-xs text-zinc-600">
                Click any chapter to preview · {chapters.length} chapters detected
              </span>
            )}

            <Button
              onClick={handleCommit}
              disabled={committing}
              className="bg-indigo-600 text-white hover:bg-indigo-500"
            >
              {committing ? (
                <><Loader className="mr-2 h-4 w-4 animate-spin" />Committing…</>
              ) : (
                "Confirm & Commit Manuscript"
              )}
            </Button>
          </>
        ) : (
          <>
            <div className="flex items-center gap-2 text-sm text-emerald-400">
              <span className="flex h-5 w-5 items-center justify-center rounded-full bg-emerald-500/20 text-xs font-bold">
                ✓
              </span>
              {chapters.length} chapters committed to project
            </div>
            <div className="flex gap-3">
              <Button
                variant="outline"
                onClick={handleReset}
                className="border-white/[0.1] text-zinc-400 hover:border-white/20 hover:text-zinc-200"
              >
                Upload a different file
              </Button>
              <Button
                onClick={() => router.push("/translate")}
                className="gap-2 bg-indigo-600 text-white hover:bg-indigo-500"
              >
                Continue to Translate
                <ArrowRight className="h-4 w-4" />
              </Button>
            </div>
          </>
        )}
      </div>

      {/* Split panel — fills remaining height */}
      <div className="flex min-h-0 flex-1">
        {/* Left: chapter list */}
        <aside className="w-64 shrink-0 border-r border-zinc-800">
          <ChapterList
            chapters={chapters}
            selectedId={selectedId}
            onSelect={setSelectedId}
          />
        </aside>

        {/* Right: kindle reader */}
        <div className="min-w-0 flex-1">
          {selectedChapter ? (
            <ReaderPane chapter={selectedChapter} />
          ) : (
            <div className="flex h-full items-center justify-center" style={{ background: "#FAF6F0" }}>
              <p className="text-sm" style={{ color: "#9B7B5A" }}>
                Select a chapter to preview
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
