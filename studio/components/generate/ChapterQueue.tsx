"use client";

import { Play, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { AudioPlayer } from "@/components/shared/AudioPlayer";
import type { Chapter } from "@/lib/types";

interface ChapterQueueProps {
  chapters: Chapter[];
  onRegenerateChapter: (id: string) => void;
  currentGeneratingId?: string;
}

function wordsToDuration(words: number): string {
  const secs = Math.round((words / 140) * 60);
  const m = Math.floor(secs / 60);
  const s = secs % 60;
  return `${m}:${s.toString().padStart(2, "0")}`;
}

export function ChapterQueue({
  chapters,
  onRegenerateChapter,
  currentGeneratingId,
}: ChapterQueueProps) {
  return (
    <div className="rounded-xl border border-white/[0.06] bg-white/[0.02]">
      {/* Table header */}
      <div className="grid grid-cols-[2fr_1fr_1fr_1fr_auto] items-center gap-4 border-b border-white/[0.06] px-4 py-2.5 text-[11px] font-semibold uppercase tracking-widest text-zinc-600">
        <span>Chapter</span>
        <span>Words</span>
        <span>Est. Duration</span>
        <span>Status</span>
        <span />
      </div>

      {/* Rows */}
      <ul className="divide-y divide-white/[0.04]">
        {chapters.map((chapter, idx) => (
          <li key={chapter.id}>
            <div className="grid grid-cols-[2fr_1fr_1fr_1fr_auto] items-center gap-4 px-4 py-3">
              {/* Name */}
              <div className="flex items-center gap-2.5 min-w-0">
                <span className="w-5 shrink-0 text-xs tabular-nums text-zinc-600">
                  {String(idx + 1).padStart(2, "0")}
                </span>
                <p className="truncate text-sm text-zinc-200">{chapter.title}</p>
              </div>

              {/* Words */}
              <span className="text-sm tabular-nums text-zinc-400">
                {chapter.wordCount.toLocaleString()}
              </span>

              {/* Duration */}
              <span className="text-sm tabular-nums text-zinc-400">
                {wordsToDuration(chapter.wordCount)}
              </span>

              {/* Status */}
              <StatusBadge
                status={
                  currentGeneratingId === chapter.id ? "generating" : chapter.status
                }
              />

              {/* Actions */}
              <Button
                variant="ghost"
                size="sm"
                onClick={() => onRegenerateChapter(chapter.id)}
                disabled={chapter.status === "generating" || currentGeneratingId === chapter.id}
                className="h-7 gap-1.5 px-2 text-xs text-zinc-500 hover:text-zinc-200"
              >
                {chapter.status === "done" ? (
                  <RefreshCw className="h-3.5 w-3.5" />
                ) : (
                  <Play className="h-3.5 w-3.5" />
                )}
              </Button>
            </div>

            {/* Audio player if done */}
            {chapter.status === "done" && chapter.audioPath && (
              <div className="px-4 pb-3">
                <AudioPlayer src={chapter.audioPath} compact />
              </div>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
