"use client";

import { useEffect, useState } from "react";
import { Mic } from "lucide-react";
import { api } from "@/lib/api";
import type { Voice } from "@/lib/types";
import { VoiceCard } from "@/components/voices/VoiceCard";
import { VoiceUpload } from "@/components/voices/VoiceUpload";

export default function VoicesPage() {
  const [voices, setVoices] = useState<Voice[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.voices
      .list()
      .then(setVoices)
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : "Failed to load voices")
      )
      .finally(() => setLoading(false));
  }, []);

  function handleUploaded(voice: Voice) {
    setVoices((prev) => {
      const exists = prev.some((v) => v.name === voice.name);
      return exists ? prev.map((v) => (v.name === voice.name ? voice : v)) : [...prev, voice];
    });
  }

  function handleDeleted(name: string) {
    setVoices((prev) => prev.filter((v) => v.name !== name));
  }

  return (
    <div className="mx-auto max-w-2xl px-6 py-8">
      <div className="mb-6">
        <h1 className="text-lg font-semibold text-zinc-100">Voice Library</h1>
        <p className="mt-1 text-sm text-zinc-500">
          Reference audio files used to clone voices during generation.
        </p>
      </div>

      <VoiceUpload onUploaded={handleUploaded} />

      <div className="mt-6">
        {loading && <p className="text-sm text-zinc-500">Loading…</p>}
        {error && <p className="text-sm text-red-400">{error}</p>}

        {!loading && voices.length === 0 && (
          <div className="rounded-lg border border-zinc-800 bg-zinc-900/20 py-10 text-center">
            <Mic className="mx-auto mb-3 h-8 w-8 text-zinc-700" />
            <p className="text-sm text-zinc-500">
              No voices yet. Upload a WAV or MP3 above, or drop files into the{" "}
              <code className="text-zinc-400">voices/</code> directory.
            </p>
          </div>
        )}

        {voices.length > 0 && (
          <div className="flex flex-col gap-2">
            {voices.map((v) => (
              <VoiceCard key={v.name} voice={v} onDeleted={handleDeleted} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
