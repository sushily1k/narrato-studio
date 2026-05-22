"use client";

import { useState } from "react";
import { BookOpen, ChevronDown, ChevronRight } from "lucide-react";
import { ScrollArea } from "@/components/ui/scroll-area";
import { cn } from "@/lib/utils";
import type { Chapter } from "@/lib/types";

interface ChapterPreviewProps {
  chapters: Chapter[];
  /** When true, show the text snippet inline (preview mode). */
  expandable?: boolean;
}

function minutesToDisplay(mins: number): string {
  if (mins < 1) return "<1 min";
  const h = Math.floor(mins / 60);
  const m = Math.round(mins % 60);
  if (h === 0) return `~${m} min`;
  return `~${h}h ${m}m`;
}

export function ChapterPreview({ chapters, expandable = true }: ChapterPreviewProps) {
  const [expanded, setExpanded] = useState<string | null>(null);

  if (chapters.length === 0) return null;

  const totalWords = chapters.reduce((sum, c) => sum + c.wordCount, 0);
  const totalMins  = chapters.reduce((sum, c) => sum + c.estimatedMinutes, 0);

  return (
    <div className="rounded-xl border border-white/[0.06] bg-white/[0.02]">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-white/[0.06] px-4 py-3">
        <div className="flex items-center gap-2">
          <BookOpen className="h-4 w-4 text-indigo-400" />
          <span className="text-sm font-medium text-zinc-200">Detected Chapters</span>
          <span className="rounded-full bg-indigo-500/20 px-2 py-0.5 text-xs font-semibold text-indigo-300">
            {chapters.length}
          </span>
        </div>
        <div className="text-xs text-zinc-500">
          {totalWords.toLocaleString()} words · {minutesToDisplay(totalMins)} audio
        </div>
      </div>

      {/* List */}
      <ScrollArea className="max-h-80">
        <ul className="divide-y divide-white/[0.04]">
          {chapters.map((chapter, idx) => {
            const isOpen = expanded === chapter.id;
            const preview = chapter.text?.slice(0, 400);
            return (
              <li key={chapter.id}>
                <button
                  onClick={() => expandable && setExpanded(isOpen ? null : chapter.id)}
                  className={cn(
                    "flex w-full items-center gap-3 px-4 py-3 text-left transition-colors",
                    expandable && "hover:bg-white/[0.02]",
                    !expandable && "cursor-default"
                  )}
                >
                  <span className="w-6 shrink-0 text-center text-xs tabular-nums text-zinc-600">
                    {idx + 1}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm text-zinc-200">{chapter.title}</p>
                  </div>
                  <div className="flex shrink-0 items-center gap-3 text-xs text-zinc-500">
                    <span>{chapter.wordCount.toLocaleString()} words</span>
                    <span>{minutesToDisplay(chapter.estimatedMinutes)}</span>
                    {expandable && (
                      isOpen
                        ? <ChevronDown className="h-3.5 w-3.5 text-zinc-600" />
                        : <ChevronRight className="h-3.5 w-3.5 text-zinc-600" />
                    )}
                  </div>
                </button>
                {isOpen && preview && (
                  <div className="border-t border-white/[0.04] bg-white/[0.01] px-4 py-3">
                    <p className="font-mono text-xs leading-relaxed text-zinc-400">
                      {preview}
                      {chapter.text.length > 400 && (
                        <span className="text-zinc-600"> …</span>
                      )}
                    </p>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      </ScrollArea>
    </div>
  );
}
