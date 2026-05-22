"use client";

import { useRef, useState } from "react";
import { Mic, Play, Square, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import type { Voice } from "@/lib/types";

interface VoiceCardProps {
  voice: Voice;
  onDeleted: (name: string) => void;
}

export function VoiceCard({ voice, onDeleted }: VoiceCardProps) {
  const [previewing, setPreviewing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  async function handlePreview() {
    if (previewing) {
      audioRef.current?.pause();
      audioRef.current = null;
      setPreviewing(false);
      return;
    }
    try {
      setError(null);
      setPreviewing(true);
      const blob = await api.voices.preview(voice.name);
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audioRef.current = audio;
      audio.onended = () => {
        setPreviewing(false);
        URL.revokeObjectURL(url);
      };
      audio.onerror = () => {
        setPreviewing(false);
        setError("Preview failed");
        URL.revokeObjectURL(url);
      };
      audio.play();
    } catch {
      setPreviewing(false);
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
        className="h-8 w-8 p-0 text-zinc-400 hover:text-zinc-200"
        title={previewing ? "Stop" : "Preview voice"}
      >
        {previewing ? <Square className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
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
