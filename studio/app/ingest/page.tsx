"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Loader, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ManuscriptUpload } from "@/components/ingest/ManuscriptUpload";
import { CleanupWizard } from "@/components/ingest/CleanupWizard";
import { ChapterPreview } from "@/components/ingest/ChapterPreview";
import { api } from "@/lib/api";
import type { Chapter, CleanupOptions } from "@/lib/types";

const DEFAULT_OPTIONS: CleanupOptions = {
  numbers:    "expand",
  bullets:    "prose",
  headings:   "announce",
  tables:     "announce_read",
  urls:       "remove",
  worksheets: "placeholder",
};

type Stage = "upload" | "preview" | "committed";

export default function IngestPage() {
  const router = useRouter();
  const [file, setFile]           = useState<File | null>(null);
  const [options, setOptions]     = useState<CleanupOptions>(DEFAULT_OPTIONS);
  const [stage, setStage]         = useState<Stage>("upload");
  const [processing, setProcessing] = useState(false);
  const [committing, setCommitting] = useState(false);
  const [chapters, setChapters]   = useState<Chapter[]>([]);
  const [error, setError]         = useState<string | null>(null);

  const handlePreview = async () => {
    if (!file) return;
    setProcessing(true);
    setError(null);
    try {
      const result = await api.ingest.preview(file, options);
      setChapters(result.chapters);
      setStage("preview");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Preview failed");
    } finally {
      setProcessing(false);
    }
  };

  const handleCommit = async () => {
    if (!file) return;
    setCommitting(true);
    setError(null);
    try {
      const result = await api.ingest.clean(file, options);
      setChapters(result.chapters);
      setStage("committed");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Processing failed");
    } finally {
      setCommitting(false);
    }
  };

  const handleReset = () => {
    setFile(null);
    setChapters([]);
    setStage("upload");
    setError(null);
  };

  return (
    <div className="mx-auto max-w-3xl px-6 py-8">
      <div className="mb-8">
        <h1 className="text-2xl font-bold tracking-tight text-zinc-100">
          Ingest & Cleanup
        </h1>
        <p className="mt-1.5 text-sm text-zinc-500">
          Upload your manuscript and configure how the text should be cleaned up for narration.
        </p>
      </div>

      {/* Step indicator */}
      <div className="mb-8 flex items-center gap-3 text-xs text-zinc-600">
        {(["Upload", "Preview", "Confirm"] as const).map((label, i) => {
          const stepDone = (stage === "preview" && i === 0) || (stage === "committed" && i < 2);
          const stepActive =
            (stage === "upload" && i === 0) ||
            (stage === "preview" && i === 1) ||
            (stage === "committed" && i === 2);
          return (
            <span key={label} className="flex items-center gap-3">
              <span
                className={[
                  "flex h-5 w-5 items-center justify-center rounded-full text-[10px] font-bold",
                  stepActive
                    ? "bg-indigo-500 text-white"
                    : stepDone
                      ? "bg-emerald-500/20 text-emerald-400"
                      : "bg-zinc-800 text-zinc-600",
                ].join(" ")}
              >
                {stepDone ? "✓" : i + 1}
              </span>
              <span className={stepActive ? "text-zinc-200" : ""}>{label}</span>
              {i < 2 && <span className="text-zinc-800">—</span>}
            </span>
          );
        })}
      </div>

      <div className="space-y-8">
        {/* Upload zone — always visible unless committed */}
        {stage !== "committed" && (
          <>
            <section>
              <h2 className="mb-3 text-xs font-semibold uppercase tracking-widest text-zinc-600">
                Manuscript
              </h2>
              <ManuscriptUpload
                onFileSelected={(f) => { setFile(f); setStage("upload"); setChapters([]); }}
                selectedFile={file}
                onClear={handleReset}
              />
            </section>

            {file && (
              <section>
                <h2 className="mb-3 text-xs font-semibold uppercase tracking-widest text-zinc-600">
                  Cleanup Options
                </h2>
                <CleanupWizard options={options} onChange={setOptions} />
              </section>
            )}
          </>
        )}

        {/* Error */}
        {error && (
          <div className="rounded-xl border border-red-500/20 bg-red-500/5 px-4 py-3 text-sm text-red-400">
            {error}
          </div>
        )}

        {/* Action buttons */}
        {file && stage === "upload" && (
          <Button
            onClick={handlePreview}
            disabled={processing}
            size="lg"
            className="w-full bg-indigo-600 text-white hover:bg-indigo-500"
          >
            {processing ? (
              <><Loader className="mr-2 h-4 w-4 animate-spin" />Previewing…</>
            ) : "Preview Cleaned Manuscript"}
          </Button>
        )}

        {/* Preview results */}
        {stage === "preview" && chapters.length > 0 && (
          <section>
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-xs font-semibold uppercase tracking-widest text-zinc-600">
                Preview (first 500 chars per chapter)
              </h2>
              <button
                onClick={() => setStage("upload")}
                className="flex items-center gap-1.5 text-xs text-zinc-500 hover:text-zinc-300"
              >
                <RefreshCw className="h-3 w-3" /> Adjust options
              </button>
            </div>
            <ChapterPreview chapters={chapters} />

            <div className="mt-5 flex flex-col gap-3 sm:flex-row sm:justify-end">
              <Button
                variant="outline"
                onClick={() => setStage("upload")}
                className="border-white/[0.1] text-zinc-400 hover:border-white/20 hover:text-zinc-200"
              >
                ← Back to Options
              </Button>
              <Button
                onClick={handleCommit}
                disabled={committing}
                className="gap-2 bg-indigo-600 text-white hover:bg-indigo-500"
              >
                {committing ? (
                  <><Loader className="h-4 w-4 animate-spin" />Committing…</>
                ) : (
                  <>Confirm & Commit Manuscript</>
                )}
              </Button>
            </div>
          </section>
        )}

        {/* Committed confirmation */}
        {stage === "committed" && chapters.length > 0 && (
          <section>
            <div className="mb-4 rounded-xl border border-emerald-500/20 bg-emerald-500/5 px-4 py-3 text-sm text-emerald-400">
              ✓ {chapters.length} chapters committed to project
            </div>
            <ChapterPreview chapters={chapters} />
            <div className="mt-5 flex flex-col gap-3 sm:flex-row sm:justify-between">
              <Button
                variant="outline"
                onClick={handleReset}
                className="border-white/[0.1] text-zinc-400 hover:border-white/20 hover:text-zinc-200"
              >
                Upload a different file
              </Button>
              <Button
                onClick={() => router.push("/editor")}
                className="gap-2 bg-indigo-600 text-white hover:bg-indigo-500"
              >
                Continue to Script Editor
                <ArrowRight className="h-4 w-4" />
              </Button>
            </div>
          </section>
        )}
      </div>
    </div>
  );
}
