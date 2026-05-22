"use client";

import { ScrollArea } from "@/components/ui/scroll-area";
import { cn } from "@/lib/utils";
import { StatusBadge } from "@/components/shared/StatusBadge";
import type { Chapter } from "@/lib/types";

interface ChapterListProps {
  chapters: Chapter[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}

export function ChapterList({ chapters, selectedId, onSelect }: ChapterListProps) {
  return (
    <div className="flex h-full flex-col rounded-xl border border-white/[0.06] bg-white/[0.02]">
      <div className="border-b border-white/[0.06] px-4 py-3">
        <p className="text-xs font-semibold uppercase tracking-widest text-zinc-600">
          Chapters
        </p>
      </div>
      <ScrollArea className="flex-1">
        <ul className="divide-y divide-white/[0.04]">
          {chapters.map((chapter, idx) => (
            <li key={chapter.id}>
              <button
                onClick={() => onSelect(chapter.id)}
                className={cn(
                  "w-full px-4 py-3 text-left transition-colors hover:bg-white/[0.04]",
                  selectedId === chapter.id && "bg-indigo-500/10"
                )}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="text-xs tabular-nums text-zinc-600">
                        {String(idx + 1).padStart(2, "0")}
                      </span>
                      <p
                        className={cn(
                          "truncate text-sm font-medium",
                          selectedId === chapter.id
                            ? "text-indigo-300"
                            : "text-zinc-200"
                        )}
                      >
                        {chapter.title}
                      </p>
                    </div>
                    <p className="mt-0.5 text-xs text-zinc-600">
                      {chapter.wordCount.toLocaleString()} words
                    </p>
                  </div>
                  <StatusBadge status={chapter.status} />
                </div>
              </button>
            </li>
          ))}
        </ul>
      </ScrollArea>
    </div>
  );
}
