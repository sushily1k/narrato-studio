"use client";

import { useEffect, useRef, useState } from "react";
import { Loader, Mic, Play, Square, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import type { Voice } from "@/lib/types";

interface VoiceCardProps {
  voice: Voice;
  onDeleted: (name: string) => void;
}

export function VoiceCard({ voice, onDeleted }: VoiceCardProps) {
  const [jobId, setJobId] = useState<string | null>(null);
  const [jobUrl, setJobUrl] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  // Poll while a job is running
  useEffect(() => {
    if (!jobId || !generating) return;
    let alive = true;
    (async () => {
      while (alive) {
        await new Promise<void>((r) => setTimeout(r, 1500));
        if (!alive) break;
        try {
          const res = await api.voices.pollPreview(voice.name, jobId);
          if (!alive) break;
          if (res.done) {
            const url = URL.createObjectURL(res.blob);
            setJobUrl(url);
            setGenerating(false);
            // Attempt autoplay; if blocked, ▶ Play button becomes visible
            const audio = new Audio(url);
            audioRef.current = audio;
            audio.onended = () => setPlaying(false);
            audio.play()
              .then(() => setPlaying(true))
              .catch(() => {});
            return;
          }
        } catch (e) {
          if (!alive) break;
          setGenerating(false);
          setError(e instanceof Error ? e.message : "Preview failed");
          return;
        }
      }
    })();
    return () => { alive = false; };
  }, [jobId]); // eslint-disable-line react-hooks/exhaustive-deps

  async function handlePreview() {
    if (playing) {
      audioRef.current?.pause();
      setPlaying(false);
      return;
    }
    if (jobUrl) {
      // Audio ready — play via direct user gesture
      const audio = new Audio(jobUrl);
      audioRef.current = audio;
      audio.onended = () => setPlaying(false);
      audio.play().catch(() => {});
      setPlaying(true);
      return;
    }
    if (generating) return;
    setError(null);
    try {
      const { job_id } = await api.voices.previewStart(voice.name);
      setJobId(job_id);
      setGenerating(true);
    } catch {
      setError("Preview failed");
    }
  }

  async function handleDelete() {
    setDeleting(true);
    setError(null);
    try {
      await api.voices.delete(voice.name);
      onDeleted(voice.name);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
      setDeleting(false);
    }
  }

  return (
    <div className="flex items-center gap-3 rounded-lg border border-zinc-800 bg-zinc-900/40 px-4 py-3">
      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-indigo-500/10">
        <Mic className="h-4 w-4 text-indigo-400" />
      </div>

      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium text-zinc-200">{voice.name}</p>
        <p className="text-xs text-zinc-600">
          {voice.file} · {(voice.sizeBytes / 1024).toFixed(0)} KB
        </p>
        {error && <p className="text-xs text-red-400">{error}</p>}
      </div>

      <Button
        variant="ghost"
        size="sm"
        onClick={handlePreview}
        disabled={generating && !jobUrl}
        className="h-8 w-8 p-0 text-zinc-400 hover:text-zinc-200"
        title={playing ? "Stop" : jobUrl ? "Play" : generating ? "Generating…" : "Preview voice"}
      >
        {playing
          ? <Square className="h-3.5 w-3.5" />
          : generating
            ? <Loader className="h-3.5 w-3.5 animate-spin" />
            : <Play className="h-3.5 w-3.5" />}
      </Button>

      <Button
        variant="ghost"
        size="sm"
        onClick={handleDelete}
        disabled={deleting}
        className="h-8 w-8 p-0 text-zinc-600 hover:text-red-400 hover:bg-red-500/10"
        title="Delete voice"
      >
        <Trash2 className="h-3.5 w-3.5" />
      </Button>
    </div>
  );
}
