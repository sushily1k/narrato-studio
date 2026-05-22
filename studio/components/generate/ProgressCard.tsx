"use client";

import { Square, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import type { JobStatusResponse } from "@/lib/types";

interface ProgressCardProps {
  job: JobStatusResponse | null;
  totalApproved: number;
  onGenerate: () => void;
  onCancel: () => void;
  generating: boolean;
}

function fmtEta(seconds: number): string {
  if (seconds < 60) return `${Math.round(seconds)}s`;
  const m = Math.floor(seconds / 60);
  const s = Math.round(seconds % 60);
  return `${m}m ${s}s`;
}

export function ProgressCard({
  job,
  totalApproved,
  onGenerate,
  onCancel,
  generating,
}: ProgressCardProps) {
  const isActive = job && (job.status === "queued" || job.status === "running");
  const isDone = job?.status === "done";
  const isFailed = job?.status === "failed";
  const isCancelled = job?.status === "cancelled";

  const pct = job
    ? job.total_chapters > 0
      ? Math.round((job.completed_chapters / job.total_chapters) * 100)
      : 0
    : 0;

  return (
    <div className="rounded-lg border border-zinc-800 bg-zinc-900/50 p-4">
      {!job ? (
        <div className="flex flex-col gap-3">
          <div className="flex items-center justify-between">
            <p className="text-sm text-zinc-300">
              {totalApproved === 0
                ? "No approved chapters — approve chapters in the editor first."
                : `Ready to generate ${totalApproved} chapter${totalApproved !== 1 ? "s" : ""}`}
            </p>
          </div>
          <Button
            onClick={onGenerate}
            disabled={totalApproved === 0 || generating}
            className="w-full bg-indigo-600 hover:bg-indigo-500 text-white disabled:opacity-40"
          >
            {generating ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Starting…
              </>
            ) : (
              "Generate Audiobook"
            )}
          </Button>
        </div>
      ) : (
        <div className="flex flex-col gap-3">
          {/* Status header */}
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium text-zinc-200">
              {isActive && "Generating…"}
              {isDone && "Generation complete"}
              {isFailed && "Generation failed"}
              {isCancelled && "Cancelled"}
            </span>
            <span className="text-xs tabular-nums text-zinc-400">
              {job.completed_chapters} / {job.total_chapters} chapters
            </span>
          </div>

          {/* Progress bar */}
          <Progress
            value={pct}
            className="h-2 bg-zinc-800"
          />

          {/* Current chapter + ETA */}
          {isActive && (
            <div className="flex items-center justify-between text-xs text-zinc-500">
              <span className="truncate max-w-[60%]">
                {job.current_chapter
                  ? `Processing: ${job.current_chapter}`
                  : job.status === "queued"
                  ? "Queued…"
                  : "Starting…"}
                {job.current_chunk != null && job.total_chunks != null && (
                  <span className="ml-1 text-zinc-600">
                    (chunk {job.current_chunk}/{job.total_chunks})
                  </span>
                )}
              </span>
              {job.eta_seconds != null && (
                <span className="tabular-nums">ETA {fmtEta(job.eta_seconds)}</span>
              )}
            </div>
          )}

          {/* Errors */}
          {job.errors.length > 0 && (
            <ul className="mt-1 space-y-0.5">
              {job.errors.map((e, i) => (
                <li key={i} className="text-xs text-red-400 truncate">
                  {e}
                </li>
              ))}
            </ul>
          )}

          {/* Actions */}
          <div className="flex gap-2">
            {isActive && (
              <Button
                variant="outline"
                size="sm"
                onClick={onCancel}
                className="border-zinc-700 text-zinc-400 hover:text-zinc-200"
              >
                <Square className="mr-1.5 h-3.5 w-3.5" />
                Cancel
              </Button>
            )}
            {(isDone || isFailed || isCancelled) && (
              <Button
                size="sm"
                onClick={onGenerate}
                disabled={generating}
                className="bg-indigo-600 hover:bg-indigo-500 text-white"
              >
                {generating ? (
                  <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
                ) : null}
                Run Again
              </Button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
