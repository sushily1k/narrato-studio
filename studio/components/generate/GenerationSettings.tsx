"use client";

import { useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";
import { Slider } from "@/components/ui/slider";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { GenerateRequest } from "@/lib/types";

interface GenerationSettingsProps {
  value: Partial<GenerateRequest>;
  onChange: (v: Partial<GenerateRequest>) => void;
  disabled?: boolean;
}

export function GenerationSettings({ value, onChange, disabled }: GenerationSettingsProps) {
  const [showAdvanced, setShowAdvanced] = useState(false);

  const temperature = value.temperature ?? 0.8;
  const seed = value.seed ?? 42;
  const chunkSize = value.chunk_size ?? 230;
  const sentSilence = value.sent_silence ?? 0.4;
  const paraSilence = value.para_silence ?? 1.5;

  function scalar(v: number | readonly number[]): number {
    return Array.isArray(v) ? (v as number[])[0] : (v as number);
  }

  return (
    <div className="flex flex-col gap-4">
      {/* Temperature */}
      <div className="flex flex-col gap-2">
        <div className="flex items-center justify-between">
          <Label className="text-xs font-medium text-zinc-400">Temperature</Label>
          <span className="text-xs tabular-nums text-zinc-300">{temperature.toFixed(2)}</span>
        </div>
        <Slider
          min={0.1}
          max={1.5}
          step={0.05}
          value={[temperature]}
          onValueChange={(v) => onChange({ ...value, temperature: scalar(v) })}
          disabled={disabled}
          className="w-full"
        />
        <p className="text-xs text-zinc-600">
          Lower = more consistent · Higher = more expressive
        </p>
      </div>

      {/* Seed */}
      <div className="flex flex-col gap-1.5">
        <Label className="text-xs font-medium text-zinc-400">Seed</Label>
        <Input
          type="number"
          value={seed}
          onChange={(e) => onChange({ ...value, seed: parseInt(e.target.value, 10) || 42 })}
          disabled={disabled}
          className="h-9 bg-zinc-900 border-zinc-700 text-sm text-zinc-200 tabular-nums"
          min={0}
          max={99999}
        />
        <p className="text-xs text-zinc-600">Same seed + same text = reproducible audio</p>
      </div>

      {/* Advanced toggle */}
      <button
        type="button"
        onClick={() => setShowAdvanced((s) => !s)}
        className="flex items-center gap-1 text-xs text-zinc-500 hover:text-zinc-300 transition-colors"
        disabled={disabled}
      >
        {showAdvanced ? (
          <ChevronDown className="h-3.5 w-3.5" />
        ) : (
          <ChevronRight className="h-3.5 w-3.5" />
        )}
        Advanced
      </button>

      {showAdvanced && (
        <div className="flex flex-col gap-4 pl-3 border-l border-zinc-800">
          {/* Chunk size */}
          <div className="flex flex-col gap-2">
            <div className="flex items-center justify-between">
              <Label className="text-xs font-medium text-zinc-400">Chunk size (chars)</Label>
              <span className="text-xs tabular-nums text-zinc-300">{chunkSize}</span>
            </div>
            <Slider
              min={80}
              max={400}
              step={10}
              value={[chunkSize]}
              onValueChange={(v) => onChange({ ...value, chunk_size: scalar(v) })}
              disabled={disabled}
            />
          </div>

          {/* Sentence silence */}
          <div className="flex flex-col gap-2">
            <div className="flex items-center justify-between">
              <Label className="text-xs font-medium text-zinc-400">Sentence pause (s)</Label>
              <span className="text-xs tabular-nums text-zinc-300">{sentSilence.toFixed(2)}</span>
            </div>
            <Slider
              min={0.1}
              max={1.5}
              step={0.05}
              value={[sentSilence]}
              onValueChange={(v) => onChange({ ...value, sent_silence: scalar(v) })}
              disabled={disabled}
            />
          </div>

          {/* Paragraph silence */}
          <div className="flex flex-col gap-2">
            <div className="flex items-center justify-between">
              <Label className="text-xs font-medium text-zinc-400">Paragraph pause (s)</Label>
              <span className="text-xs tabular-nums text-zinc-300">{paraSilence.toFixed(2)}</span>
            </div>
            <Slider
              min={0.5}
              max={4.0}
              step={0.1}
              value={[paraSilence]}
              onValueChange={(v) => onChange({ ...value, para_silence: scalar(v) })}
              disabled={disabled}
            />
          </div>
        </div>
      )}
    </div>
  );
}
