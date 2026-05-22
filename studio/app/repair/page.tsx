"use client";

import { useState, useEffect } from "react";
import { Wrench } from "lucide-react";
import { RepairTabs } from "@/components/repair/RepairTabs";
import { api } from "@/lib/api";
import type { Chapter, Voice } from "@/lib/types";

export default function RepairPage() {
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [voices, setVoices] = useState<Voice[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.chapters.list(), api.voices.list()])
      .then(([chs, vs]) => {
        setChapters(chs);
        setVoices(vs);
      })
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : "Failed to load data")
      )
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="text-center">
          <Wrench className="mx-auto mb-3 h-8 w-8 animate-pulse text-zinc-700" />
          <p className="text-sm text-zinc-500">Loading repair studio...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="max-w-sm rounded-xl border border-red-500/20 bg-red-500/5 p-6 text-center">
          <p className="mb-2 text-sm font-semibold text-red-400">Error</p>
          <p className="text-xs text-zinc-500">{error}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl px-6 py-8">
      <div className="mb-8">
        <h1 className="text-2xl font-bold tracking-tight text-zinc-100">
          Repair Studio
        </h1>
        <p className="mt-1.5 text-sm text-zinc-500">
          Fix audio issues by regenerating chapters, creating replacement clips,
          or patching specific phrases.
        </p>
      </div>

      <div className="rounded-xl border border-white/[0.06] bg-white/[0.02]">
        <RepairTabs chapters={chapters} voices={voices} />
      </div>
    </div>
  );
}
