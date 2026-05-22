"use client";

import { useState } from "react";
import { Play, Pause, Trash2, Star } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { Voice } from "@/lib/types";

interface VoiceCardProps {
  voice: Voice;
  onSetDefault: (id: string) => void;
  onDelete: (id: string) => void;
}

export function VoiceCard({ voice, onSetDefault, onDelete }: VoiceCardProps) {
  const [playing, setPlaying] = useState(false);
  const [audio, setAudio] = useState<HTMLAudioElement | null>(null);

  const handlePreview = () => {
    if (!voice.previewUrl) return;

    if (playing && audio) {
      audio.pause();
      audio.currentTime = 0;
      setPlaying(false);
      return;
    }

    const a = new Audio(voice.previewUrl);
    a.onended = () => setPlaying(false);
    a.play().catch(console.error);
    setAudio(a);
    setPlaying(true);
  };

  // Get initials for avatar
  const initials = voice.name
    .split(" ")
    .map((w) => w[0]?.toUpperCase() ?? "")
    .slice(0, 2)
    .join("");

  return (
    <div
      className={cn(
        "group relative flex flex-col gap-4 rounded-xl border p-5 transition-all",
        voice.isDefault
          ? "border-indigo-500/40 bg-indigo-500/5"
          : "border-white/[0.06] bg-white/[0.02] hover:border-white/[0.12] hover:bg-white/[0.04]"
      )}
    >
      {/* Default badge */}
      {voice.isDefault && (
        <Badge className="absolute right-3 top-3 bg-indigo-500/20 text-indigo-300 border-indigo-500/30 text-[10px]">
          Default
        </Badge>
      )}

      {/* Avatar + name */}
      <div className="flex items-center gap-3">
        <div
          className={cn(
            "flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-sm font-semibold",
            voice.isDefault
              ? "bg-indigo-500/30 text-indigo-200"
              : "bg-zinc-800 text-zinc-300"
          )}
        >
          {initials || "V"}
        </div>
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-semibold text-zinc-100">
            {voice.name}
          </p>
          <p className="truncate text-xs text-zinc-600">{voice.filePath}</p>
        </div>
      </div>

      {/* Actions */}
      <div className="flex items-center gap-2">
        {voice.previewUrl && (
          <Button
            size="sm"
            variant="outline"
            onClick={handlePreview}
            className={cn(
              "h-8 gap-1.5 border-white/[0.08] bg-white/[0.03] text-xs hover:bg-white/[0.08]",
              playing ? "text-indigo-400" : "text-zinc-300"
            )}
          >
            {playing ? (
              <Pause className="h-3.5 w-3.5" />
            ) : (
              <Play className="h-3.5 w-3.5" />
            )}
            {playing ? "Pause" : "Preview"}
          </Button>
        )}

        {!voice.isDefault && (
          <Button
            size="sm"
            variant="outline"
            onClick={() => onSetDefault(voice.id)}
            className="h-8 gap-1.5 border-white/[0.08] bg-white/[0.03] text-xs text-zinc-400 hover:bg-white/[0.08] hover:text-zinc-200"
          >
            <Star className="h-3.5 w-3.5" />
            Set Default
          </Button>
        )}

        <Button
          size="sm"
          variant="ghost"
          onClick={() => onDelete(voice.id)}
          className="ml-auto h-8 w-8 p-0 text-zinc-700 hover:bg-red-500/10 hover:text-red-400"
          aria-label="Delete voice"
        >
          <Trash2 className="h-4 w-4" />
        </Button>
      </div>
    </div>
  );
}
