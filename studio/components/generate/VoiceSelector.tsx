"use client";

import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Mic } from "lucide-react";
import type { Voice } from "@/lib/types";

interface VoiceSelectorProps {
  voices: Voice[];
  selectedId: string | null;
  onChange: (id: string) => void;
}

export function VoiceSelector({ voices, selectedId, onChange }: VoiceSelectorProps) {
  return (
    <div className="flex flex-col gap-1.5">
      <label className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-widest text-zinc-600">
        <Mic className="h-3.5 w-3.5" />
        Voice
      </label>
      <Select value={selectedId ?? ""} onValueChange={(v: string | null) => { if (v) onChange(v); }}>
        <SelectTrigger className="h-10 border-white/[0.08] bg-white/[0.03] text-zinc-200 focus:ring-indigo-500/50">
          <SelectValue placeholder="Select a voice reference..." />
        </SelectTrigger>
        <SelectContent className="border-white/[0.08] bg-[#181820]">
          {voices.map((v) => (
            <SelectItem key={v.id} value={v.id} className="text-zinc-200">
              <span className="flex items-center gap-2">
                {v.name}
                {v.isDefault && (
                  <span className="rounded-full bg-indigo-500/20 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-400">
                    default
                  </span>
                )}
              </span>
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}
