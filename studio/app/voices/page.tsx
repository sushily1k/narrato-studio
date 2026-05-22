"use client";

import { useState, useEffect } from "react";
import { Mic, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import type { Voice } from "@/lib/types";

export default function VoicesPage() {
  const [voices, setVoices] = useState<Voice[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError]     = useState<string | null>(null);

  useEffect(() => {
    api.voices.list()
      .then(setVoices)
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Failed to load voices"))
      .finally(() => setLoading(false));
  }, []);

  const handleDelete = async (name: string) => {
    try {
      await api.voices.delete(name);
      setVoices((prev) => prev.filter((v) => v.name !== name));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  };

  return (
    <div className="mx-auto max-w-2xl px-6 py-8">
      <div className="mb-8">
        <h1 className="text-2xl font-bold tracking-tight text-zinc-100">Voice Library</h1>
        <p className="mt-1.5 text-sm text-zinc-500">Reference voices used for TTS generation.</p>
      </div>

      {loading && <p className="text-sm text-zinc-500">Loading…</p>}
      {error && <p className="text-sm text-red-400">{error}</p>}

      {!loading && voices.length === 0 && (
        <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-8 text-center">
          <Mic className="mx-auto mb-3 h-8 w-8 text-zinc-700" />
          <p className="text-sm text-zinc-500">No voices found. Add a WAV or MP3 to the voices/ directory.</p>
        </div>
      )}

      <ul className="divide-y divide-white/[0.06] rounded-xl border border-white/[0.06]">
        {voices.map((v) => (
          <li key={v.name} className="flex items-center justify-between px-4 py-3">
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-500/10">
                <Mic className="h-4 w-4 text-indigo-400" />
              </div>
              <div>
                <p className="text-sm font-medium text-zinc-200">{v.name}</p>
                <p className="text-xs text-zinc-600">{v.file} · {(v.sizeBytes / 1024).toFixed(0)} KB</p>
              </div>
            </div>
            <button
              onClick={() => handleDelete(v.name)}
              className="rounded-md p-1.5 text-zinc-600 hover:bg-red-500/10 hover:text-red-400"
            >
              <Trash2 className="h-4 w-4" />
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
