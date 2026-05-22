"use client";

import { useState, useEffect } from "react";
import { Mic } from "lucide-react";
import { VoiceCard } from "@/components/voices/VoiceCard";
import { VoiceUpload } from "@/components/voices/VoiceUpload";
import { api } from "@/lib/api";
import type { Voice } from "@/lib/types";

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

  const handleSetDefault = async (id: string) => {
    try {
      const updated = await api.voices.setDefault(id);
      setVoices((prev) =>
        prev.map((v) => ({ ...v, isDefault: v.id === updated.id }))
      );
    } catch (err) {
      console.error(err);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await api.voices.delete(id);
      setVoices((prev) => prev.filter((v) => v.id !== id));
    } catch (err) {
      console.error(err);
    }
  };

  const handleUploaded = (voice: Voice) => {
    setVoices((prev) => [...prev, voice]);
  };

  return (
    <div className="mx-auto max-w-4xl px-6 py-8">
      <div className="mb-8">
        <h1 className="text-2xl font-bold tracking-tight text-zinc-100">
          Voice Library
        </h1>
        <p className="mt-1.5 text-sm text-zinc-500">
          Manage voice reference audio files. The default voice is used for all
          generation unless overridden.
        </p>
      </div>

      {loading ? (
        <div className="flex h-40 items-center justify-center">
          <Mic className="h-8 w-8 animate-pulse text-zinc-700" />
        </div>
      ) : error ? (
        <div className="rounded-xl border border-red-500/20 bg-red-500/5 px-4 py-3 text-sm text-red-400">
          {error}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {voices.map((voice) => (
            <VoiceCard
              key={voice.id}
              voice={voice}
              onSetDefault={handleSetDefault}
              onDelete={handleDelete}
            />
          ))}

          {/* Upload card always visible */}
          <VoiceUpload onUploaded={handleUploaded} />
        </div>
      )}

      {!loading && !error && voices.length === 0 && (
        <div className="mt-4 text-center">
          <p className="text-sm text-zinc-500">
            No voices yet. Upload a reference audio file to get started.
          </p>
        </div>
      )}
    </div>
  );
}
