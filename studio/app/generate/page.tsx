"use client";

import { useState, useEffect, useRef, useCallback } from "react";
import { Play, Pause, ArrowRight, Headphones } from "lucide-react";
import { Button } from "@/components/ui/button";
import { VoiceSelector } from "@/components/generate/VoiceSelector";
import { GenerationSettings, type Settings } from "@/components/generate/GenerationSettings";
import { ChapterQueue } from "@/components/generate/ChapterQueue";
import { ProgressCard } from "@/components/generate/ProgressCard";
import { api } from "@/lib/api";
import type { Chapter, Voice, GenerationStatus } from "@/lib/types";
import { useRouter } from "next/navigation";

const DEFAULT_SETTINGS: Settings = {
  temperature: 0.3,
  chunkSize: 400,
  silenceBetweenChunks: 200,
};

const IDLE_STATUS: GenerationStatus = {
  jobId: "",
  phase: "idle",
  completedChapters: 0,
  totalChapters: 0,
};

export default function GeneratePage() {
  const router = useRouter();
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [voices, setVoices] = useState<Voice[]>([]);
  const [selectedVoiceId, setSelectedVoiceId] = useState<string | null>(null);
  const [settings, setSettings] = useState<Settings>(DEFAULT_SETTINGS);
  const [status, setStatus] = useState<GenerationStatus>(IDLE_STATUS);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    Promise.all([api.chapters.list(), api.voices.list()])
      .then(([chs, vs]) => {
        setChapters(chs);
        setVoices(vs);
        const def = vs.find((v) => v.isDefault) ?? vs[0];
        if (def) setSelectedVoiceId(def.id);
      })
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : "Failed to load data")
      )
      .finally(() => setLoading(false));

    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, []);

  const startPolling = useCallback((jobId: string) => {
    if (pollRef.current) clearInterval(pollRef.current);
    pollRef.current = setInterval(async () => {
      try {
        const s = await api.generate.status(jobId);
        setStatus(s);
        if (s.phase === "done" || s.phase === "error") {
          if (pollRef.current) clearInterval(pollRef.current);
          // Refresh chapters to get updated statuses
          const updated = await api.chapters.list();
          setChapters(updated);
        }
      } catch {
        if (pollRef.current) clearInterval(pollRef.current);
      }
    }, 1500);
  }, []);

  const handleGenerateAll = async () => {
    if (!selectedVoiceId) return;
    setError(null);
    try {
      const { jobId } = await api.generate.start({
        voiceId: selectedVoiceId,
        ...settings,
      });
      setStatus({
        jobId,
        phase: "running",
        completedChapters: 0,
        totalChapters: chapters.length,
      });
      startPolling(jobId);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to start generation");
    }
  };

  const handlePause = async () => {
    if (!status.jobId) return;
    await api.generate.pause(status.jobId);
    setStatus((s) => ({ ...s, phase: "paused" }));
  };

  const handleResume = async () => {
    if (!status.jobId) return;
    await api.generate.resume(status.jobId);
    setStatus((s) => ({ ...s, phase: "running" }));
    startPolling(status.jobId);
  };

  const handleRegenerateChapter = async (id: string) => {
    if (!selectedVoiceId) return;
    const { jobId } = await api.generate.start({
      chapterIds: [id],
      voiceId: selectedVoiceId,
      ...settings,
    });
    setStatus({
      jobId,
      phase: "running",
      completedChapters: 0,
      totalChapters: 1,
    });
    startPolling(jobId);
  };

  const isRunning = status.phase === "running";
  const isPaused = status.phase === "paused";

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="text-center">
          <Headphones className="mx-auto mb-3 h-8 w-8 animate-pulse text-zinc-700" />
          <p className="text-sm text-zinc-500">Loading studio...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl px-6 py-8">
      <div className="mb-8 flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-zinc-100">
            Audiobook Studio
          </h1>
          <p className="mt-1.5 text-sm text-zinc-500">
            Configure voice and settings, then generate audio for each chapter.
          </p>
        </div>
        <Button
          onClick={() => router.push("/repair")}
          variant="outline"
          className="gap-2 border-white/[0.08] text-zinc-400 hover:text-zinc-200"
        >
          Go to Repair
          <ArrowRight className="h-4 w-4" />
        </Button>
      </div>

      <div className="space-y-5">
        {/* Voice + controls row */}
        <div className="flex items-end gap-4">
          <div className="w-64 shrink-0">
            <VoiceSelector
              voices={voices}
              selectedId={selectedVoiceId}
              onChange={setSelectedVoiceId}
            />
          </div>
          <div className="flex gap-2">
            {!isRunning && !isPaused && (
              <Button
                onClick={handleGenerateAll}
                disabled={!selectedVoiceId || chapters.length === 0}
                className="gap-2 bg-indigo-600 text-white hover:bg-indigo-500"
              >
                <Play className="h-4 w-4" />
                Generate All
              </Button>
            )}
            {isRunning && (
              <Button
                onClick={handlePause}
                variant="outline"
                className="gap-2 border-white/[0.08] text-zinc-300 hover:text-zinc-100"
              >
                <Pause className="h-4 w-4" />
                Pause
              </Button>
            )}
            {isPaused && (
              <Button
                onClick={handleResume}
                className="gap-2 bg-indigo-600 text-white hover:bg-indigo-500"
              >
                <Play className="h-4 w-4" />
                Resume
              </Button>
            )}
          </div>
        </div>

        {/* Settings */}
        <GenerationSettings settings={settings} onChange={setSettings} />

        {/* Error */}
        {error && (
          <div className="rounded-xl border border-red-500/20 bg-red-500/5 px-4 py-3 text-sm text-red-400">
            {error}
          </div>
        )}

        {/* Progress card */}
        <ProgressCard status={status} />

        {/* Chapter queue */}
        {chapters.length > 0 ? (
          <ChapterQueue
            chapters={chapters}
            onRegenerateChapter={handleRegenerateChapter}
            currentGeneratingId={status.currentChapterId}
          />
        ) : (
          <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-12 text-center">
            <Headphones className="mx-auto mb-4 h-10 w-10 text-zinc-700" />
            <p className="text-sm text-zinc-500">
              No chapters found. Process a manuscript first.
            </p>
            <Button
              onClick={() => router.push("/ingest")}
              className="mt-4 bg-indigo-600 text-white hover:bg-indigo-500"
            >
              Go to Ingest
            </Button>
          </div>
        )}
      </div>
    </div>
  );
}
