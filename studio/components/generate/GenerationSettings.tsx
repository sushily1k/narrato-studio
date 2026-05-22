"use client";

import { useState } from "react";
import { SlidersHorizontal, ChevronDown, ChevronUp } from "lucide-react";
import { Label } from "@/components/ui/label";
import { Slider } from "@/components/ui/slider";

export interface Settings {
  temperature: number;
  chunkSize: number;
  silenceBetweenChunks: number;
}

interface GenerationSettingsProps {
  settings: Settings;
  onChange: (s: Settings) => void;
}

type SliderValue = number | readonly number[];

function toNum(v: SliderValue): number {
  if (typeof v === "number") return v;
  return (v as readonly number[])[0] ?? 0;
}

export function GenerationSettings({ settings, onChange }: GenerationSettingsProps) {
  const [expanded, setExpanded] = useState(false);

  const set = <K extends keyof Settings>(key: K, value: Settings[K]) =>
    onChange({ ...settings, [key]: value });

  return (
    <div className="rounded-xl border border-white/[0.06] bg-white/[0.02]">
      <button
        onClick={() => setExpanded((v) => !v)}
        className="flex w-full items-center justify-between px-4 py-3 text-sm text-zinc-300 transition hover:text-zinc-100"
      >
        <span className="flex items-center gap-2">
          <SlidersHorizontal className="h-4 w-4 text-zinc-500" />
          Generation Settings
        </span>
        {expanded ? (
          <ChevronUp className="h-4 w-4 text-zinc-600" />
        ) : (
          <ChevronDown className="h-4 w-4 text-zinc-600" />
        )}
      </button>

      {expanded && (
        <div className="grid grid-cols-3 gap-5 border-t border-white/[0.06] px-4 pb-4 pt-3">
          {/* Temperature */}
          <div className="flex flex-col gap-2">
            <div className="flex items-center justify-between">
              <Label className="text-xs text-zinc-400">Temperature</Label>
              <span className="text-xs tabular-nums text-zinc-500">
                {settings.temperature.toFixed(2)}
              </span>
            </div>
            <Slider
              value={[settings.temperature]}
              min={0}
              max={1}
              step={0.01}
              onValueChange={(v: SliderValue) => set("temperature", toNum(v))}
            />
            <p className="text-[11px] text-zinc-600">
              Lower = more consistent, higher = more expressive
            </p>
          </div>

          {/* Chunk size */}
          <div className="flex flex-col gap-2">
            <div className="flex items-center justify-between">
              <Label className="text-xs text-zinc-400">Chunk Size</Label>
              <span className="text-xs tabular-nums text-zinc-500">
                {settings.chunkSize} chars
              </span>
            </div>
            <Slider
              value={[settings.chunkSize]}
              min={100}
              max={800}
              step={50}
              onValueChange={(v: SliderValue) => set("chunkSize", toNum(v))}
            />
            <p className="text-[11px] text-zinc-600">
              Max characters per TTS chunk
            </p>
          </div>

          {/* Silence */}
          <div className="flex flex-col gap-2">
            <div className="flex items-center justify-between">
              <Label className="text-xs text-zinc-400">Silence Between Chunks</Label>
              <span className="text-xs tabular-nums text-zinc-500">
                {settings.silenceBetweenChunks} ms
              </span>
            </div>
            <Slider
              value={[settings.silenceBetweenChunks]}
              min={0}
              max={2000}
              step={50}
              onValueChange={(v: SliderValue) => set("silenceBetweenChunks", toNum(v))}
            />
            <p className="text-[11px] text-zinc-600">
              Pause between concatenated chunks
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
