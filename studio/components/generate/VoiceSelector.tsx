"use client";

import { useEffect, useRef, useState } from "react";
import { Loader, Play, Square, Mic } from "lucide-react";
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
  const [jobId, setJobId] = useState<string | null>(null);
  const [jobUrl, setJobUrl] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    api.voices.list().then(setVoices).catch(() => setVoices([]));
  }, []);

  // Reset job state when selected voice changes
  useEffect(() => {
    audioRef.current?.pause();
    setJobId(null); setJobUrl(null); setGenerating(false); setPlaying(false);
  }, [value]);

  // Poll while a job is running
  useEffect(() => {
    if (!jobId || !generating) return;
    let alive = true;
    (async () => {
      while (alive) {
        await new Promise<void>((r) => setTimeout(r, 1500));
        if (!alive) break;
        try {
          const res = await api.voices.pollPreview(value, jobId);
          if (!alive) break;
          if (res.done) {
            const url = URL.createObjectURL(res.blob);
            setJobUrl(url);
            setGenerating(false);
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
      const { job_id } = await api.voices.previewStart(value);
      setJobId(job_id);
      setGenerating(true);
    } catch {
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
          disabled={disabled || !value || voices.length === 0 || (generating && !jobUrl)}
          className="h-9 w-9 p-0 border-zinc-700 bg-zinc-900 text-zinc-400 hover:text-zinc-200"
          title={playing ? "Stop" : generating ? "Generating…" : jobUrl ? "Play again" : "Preview voice"}
        >
          {playing
            ? <Square className="h-3.5 w-3.5" />
            : generating
              ? <Loader className="h-3.5 w-3.5 animate-spin" />
              : <Play className="h-3.5 w-3.5" />}
        </Button>
      </div>
      {error && <p className="text-xs text-red-400">{error}</p>}
    </div>
  );
}
