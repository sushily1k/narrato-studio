"use client";

import { Clock, Loader } from "lucide-react";
import { Progress } from "@/components/ui/progress";
import type { GenerationStatus } from "@/lib/types";

interface ProgressCardProps {
  status: GenerationStatus;
}

function formatEta(secs: number): string {
  if (secs < 60) return `${secs}s`;
  const m = Math.floor(secs / 60);
  const s = secs % 60;
  return `${m}m ${s}s`;
}

export function ProgressCard({ status }: ProgressCardProps) {
  if (status.phase === "idle" || status.phase === "done") return null;

  const chunkProgress =
    status.totalChunks && status.currentChunk
      ? Math.round((status.currentChunk / status.totalChunks) * 100)
      : 0;

  const overallProgress =
    status.totalChapters > 0
      ? Math.round((status.completedChapters / status.totalChapters) * 100)
      : 0;

  return (
    <div className="rounded-xl border border-indigo-500/20 bg-indigo-500/5 p-5">
      {/* Title row */}
      <div className="mb-4 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Loader className="h-4 w-4 animate-spin text-indigo-400" />
          <span className="text-sm font-semibold text-zinc-200">
            {status.phase === "paused" ? "Paused" : "Generating"}
          </span>
          {status.currentChapterTitle && (
            <span className="text-sm text-zinc-400">
              — {status.currentChapterTitle}
            </span>
          )}
        </div>
        {status.etaSeconds !== undefined && (
          <div className="flex items-center gap-1.5 text-xs text-zinc-500">
            <Clock className="h-3.5 w-3.5" />
            ETA {formatEta(status.etaSeconds)}
          </div>
        )}
      </div>

      {/* Chunk progress */}
      {status.totalChunks !== undefined && status.currentChunk !== undefined && (
        <div className="mb-3 space-y-1.5">
          <div className="flex justify-between text-xs text-zinc-500">
            <span>
              Chunk {status.currentChunk} / {status.totalChunks}
            </span>
            <span>{chunkProgress}%</span>
          </div>
          <Progress value={chunkProgress} className="h-1.5 bg-white/[0.06]" />
        </div>
      )}

      {/* Overall progress */}
      <div className="space-y-1.5">
        <div className="flex justify-between text-xs text-zinc-500">
          <span>
            Chapter {status.completedChapters} / {status.totalChapters}
          </span>
          <span>{overallProgress}%</span>
        </div>
        <Progress value={overallProgress} className="h-2 bg-white/[0.06]" />
      </div>
    </div>
  );
}
