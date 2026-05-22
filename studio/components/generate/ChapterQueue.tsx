"use client";

import { useRef, useState } from "react";
import { Play, Square, Download } from "lucide-react";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { cn } from "@/lib/utils";
import type { Chapter, JobStatusResponse } from "@/lib/types";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8765";

interface ChapterQueueProps {
  chapters: Chapter[];
  job: JobStatusResponse | null;
}

interface AudioRowProps {
  chapter: Chapter;
  isActive: boolean;
  currentChunk: number | null;
  totalChunks: number | null;
}

function AudioRow({ chapter, isActive, currentChunk, totalChunks }: AudioRowProps) {
  const [playing, setPlaying] = useState(false);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audioUrl = chapter.outputUrl
    ? `${BASE}${chapter.outputUrl}`
    : chapter.status === "done"
    ? `${BASE}/files/${chapter.slug}.wav`
    : null;

  function togglePlay() {
    if (!audioUrl) return;
    if (playing) {
      audioRef.current?.pause();
      setPlaying(false);
      return;
    }
    const audio = audioRef.current ?? new Audio(audioUrl);
    audioRef.current = audio;
    audio.onended = () => setPlaying(false);
    audio.play();
    setPlaying(true);
  }

  function handleDownload() {
    if (!audioUrl) return;
    const a = document.createElement("a");
    a.href = audioUrl;
    a.download = `${chapter.slug}.wav`;
    a.click();
  }

  return (
    <div
      className={cn(
        "flex items-center gap-3 rounded-lg border px-4 py-3 transition-colors",
        isActive
          ? "border-indigo-500/40 bg-indigo-500/5"
          : "border-zinc-800 bg-zinc-900/40"
      )}
    >
      {/* Index */}
      <span className="w-6 shrink-0 text-center text-xs tabular-nums text-zinc-600">
        {chapter.index + 1}
      </span>

      {/* Title + chunk progress */}
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium text-zinc-200">{chapter.title}</p>
        <p className="text-xs text-zinc-500">
          {chapter.estimatedMinutes.toFixed(1)} min
          {isActive && currentChunk != null && totalChunks != null && (
            <span className="ml-2 text-indigo-400">
              chunk {currentChunk}/{totalChunks}
            </span>
          )}
        </p>
      </div>

      {/* Status */}
      <StatusBadge status={chapter.status} />

      {/* Audio controls (only when done) */}
      {chapter.status === "done" && audioUrl && (
        <div className="flex items-center gap-1 ml-2">
          <Button
            variant="ghost"
            size="sm"
            onClick={togglePlay}
            className="h-7 w-7 p-0 text-zinc-400 hover:text-zinc-200"
            title={playing ? "Pause" : "Play"}
          >
            {playing ? <Square className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={handleDownload}
            className="h-7 w-7 p-0 text-zinc-400 hover:text-zinc-200"
            title="Download WAV"
          >
            <Download className="h-3.5 w-3.5" />
          </Button>
        </div>
      )}
    </div>
  );
}

export function ChapterQueue({ chapters, job }: ChapterQueueProps) {
  if (chapters.length === 0) {
    return (
      <p className="py-8 text-center text-sm text-zinc-500">
        No chapters — ingest a manuscript first.
      </p>
    );
  }

  const activeTitle = job?.current_chapter ?? null;

  return (
    <div className="flex flex-col gap-2">
      {chapters.map((ch) => {
        const isActive = ch.title === activeTitle;
        return (
          <AudioRow
            key={ch.id}
            chapter={ch}
            isActive={isActive}
            currentChunk={isActive ? (job?.current_chunk ?? null) : null}
            totalChunks={isActive ? (job?.total_chunks ?? null) : null}
          />
        );
      })}
    </div>
  );
}
