"use client";

import { useEffect, useRef, useState } from "react";
import { Play, Square, Mic } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { api } from "@/lib/api";
import type { Voice } from "@/lib/types";

interface VoiceSelectorProps {
  value: string;
  onChange: (name: string) => void;
  disabled?: boolean;
}

export function VoiceSelector({ value, onChange, disabled }: VoiceSelectorProps) {
  const [voices, setVoices] = useState<Voice[]>([]);
  const [previewing, setPreviewing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    api.voices.list().then(setVoices).catch(() => setVoices([]));
  }, []);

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
      const blob = await api.voices.preview(value);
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

  return (
    <div className="flex flex-col gap-1.5">
      <label className="text-xs font-medium text-zinc-400">Voice</label>
      <div className="flex items-center gap-2">
        <Select value={value} onValueChange={(v) => v && onChange(v)} disabled={disabled || voices.length === 0}>
          <SelectTrigger className="h-9 flex-1 bg-zinc-900 border-zinc-700 text-sm text-zinc-200">
            <div className="flex items-center gap-2">
              <Mic className="h-3.5 w-3.5 text-zinc-500" />
              <SelectValue placeholder={voices.length === 0 ? "No voices found" : "Select voice"} />
            </div>
          </SelectTrigger>
          <SelectContent className="bg-zinc-900 border-zinc-700">
            {voices.map((v) => (
              <SelectItem key={v.name} value={v.name} className="text-zinc-200 focus:bg-zinc-800">
                <span className="font-medium">{v.name}</span>
                <span className="ml-2 text-xs text-zinc-500">
                  {(v.sizeBytes / 1024 / 1024).toFixed(1)} MB
                </span>
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <Button
          variant="outline"
          size="sm"
          onClick={handlePreview}
          disabled={disabled || !value || voices.length === 0}
          className="h-9 w-9 p-0 border-zinc-700 bg-zinc-900 text-zinc-400 hover:text-zinc-200"
          title={previewing ? "Stop preview" : "Preview voice"}
        >
          {previewing ? <Square className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
        </Button>
      </div>
      {error && <p className="text-xs text-red-400">{error}</p>}
    </div>
  );
}
