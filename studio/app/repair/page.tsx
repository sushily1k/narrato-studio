"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Chapter, Voice } from "@/lib/types";
import { RepairTabs } from "@/components/repair/RepairTabs";
import { VoiceSelector } from "@/components/generate/VoiceSelector";

export default function RepairPage() {
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [voices, setVoices] = useState<Voice[]>([]);
  const [selectedVoice, setSelectedVoice] = useState<string>("default");

  const refreshChapters = useCallback(() => {
    api.chapters.list().then(setChapters).catch(() => {});
  }, []);

  useEffect(() => {
    refreshChapters();
    api.voices.list().then((vs) => {
      setVoices(vs);
      if (vs.length > 0) setSelectedVoice(vs[0].name);
    }).catch(() => {});
  }, [refreshChapters]);

  void voices; // loaded for VoiceSelector's internal use

  return (
    <div className="mx-auto max-w-2xl px-6 py-8">
      <div className="mb-6">
        <h1 className="text-lg font-semibold text-zinc-100">Repair</h1>
        <p className="mt-1 text-sm text-zinc-500">
          Fix audio issues without re-generating the whole project.
        </p>
      </div>

      <div className="mb-6">
        <VoiceSelector value={selectedVoice} onChange={setSelectedVoice} />
      </div>

      <RepairTabs
        chapters={chapters}
        voice={selectedVoice}
        onChaptersRefresh={refreshChapters}
      />
    </div>
  );
}
