"use client";

import { BookOpen, ChevronRight } from "lucide-react";
import { ScrollArea } from "@/components/ui/scroll-area";
import type { Chapter } from "@/lib/types";

interface ChapterPreviewProps {
  chapters: Chapter[];
}

function wordCountToMinutes(words: number): string {
  // Audiobook average: ~140 wpm
  const mins = Math.round(words / 140);
  if (mins < 60) return `~${mins} min`;
  const h = Math.floor(mins / 60);
  const m = mins % 60;
  return `~${h}h ${m}m`;
}

export function ChapterPreview({ chapters }: ChapterPreviewProps) {
  if (chapters.length === 0) return null;

  const totalWords = chapters.reduce((sum, c) => sum + c.wordCount, 0);

  return (
    <div className="rounded-xl border border-white/[0.06] bg-white/[0.02]">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-white/[0.06] px-4 py-3">
        <div className="flex items-center gap-2">
          <BookOpen className="h-4 w-4 text-indigo-400" />
          <span className="text-sm font-medium text-zinc-200">
            Detected Chapters
          </span>
          <span className="rounded-full bg-indigo-500/20 px-2 py-0.5 text-xs font-semibold text-indigo-300">
            {chapters.length}
          </span>
        </div>
        <div className="text-xs text-zinc-500">
          {totalWords.toLocaleString()} words &middot;{" "}
          {wordCountToMinutes(totalWords)} audio
        </div>
      </div>

      {/* List */}
      <ScrollArea className="h-72">
        <ul className="divide-y divide-white/[0.04]">
          {chapters.map((chapter, idx) => (
            <li
              key={chapter.id}
              className="flex items-center gap-3 px-4 py-3 transition-colors hover:bg-white/[0.02]"
            >
              <span className="w-6 shrink-0 text-center text-xs tabular-nums text-zinc-600">
                {idx + 1}
              </span>
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm text-zinc-200">{chapter.title}</p>
              </div>
              <div className="flex shrink-0 items-center gap-3 text-xs text-zinc-500">
                <span>{chapter.wordCount.toLocaleString()} words</span>
                <span>{wordCountToMinutes(chapter.wordCount)}</span>
                <ChevronRight className="h-3.5 w-3.5 text-zinc-700" />
              </div>
            </li>
          ))}
        </ul>
      </ScrollArea>
    </div>
  );
}
