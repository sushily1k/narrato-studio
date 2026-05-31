"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { projectStore } from "@/lib/store";
import type { Chapter, GenerateRequest, JobStatusResponse, Voice } from "@/lib/types";
import { VoiceSelector } from "@/components/generate/VoiceSelector";
import { GenerationSettings } from "@/components/generate/GenerationSettings";
import { ModelSelector } from "@/components/generate/ModelSelector";
import { ProgressCard } from "@/components/generate/ProgressCard";
import { ChapterQueue } from "@/components/generate/ChapterQueue";
import { Separator } from "@/components/ui/separator";

const POLL_INTERVAL_MS = 2000;

export default function GeneratePage() {
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [voices, setVoices] = useState<Voice[]>([]);
  const [selectedVoice, setSelectedVoice] = useState<string>("default");
  const [settings, setSettings] = useState<Partial<GenerateRequest>>({
    temperature: 0.8,
    seed: 42,
    chunk_size: 230,
    sent_silence: 0.4,
    para_silence: 1.5,
    model_id: "turbo",
    language_id: "en",
  });
  const [job, setJob] = useState<JobStatusResponse | null>(null);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [translationBanner, setTranslationBanner] = useState<string | null>(null);
  const lastCompletedRef = useRef<number>(-1);

  const refreshChapters = useCallback(() => {
    api.chapters.list().then((ch) => { setChapters(ch); projectStore.setChapters(ch); }).catch(() => {});
  }, []);

  // Load chapters + voices on mount; reconnect to an in-flight job if one exists.
  useEffect(() => {
    api.chapters.list().then((ch) => {
      setChapters(ch);
      // Auto-select the multilingual model if a translation was run.
      const translated = ch.find((c) => c.target_language);
      if (translated?.target_language) {
        const lang = translated.target_language;
        setSettings((s) => ({ ...s, model_id: "multilingual", language_id: lang }));
        setTranslationBanner(lang.toUpperCase());
      }
    }).catch(() => {});
    api.voices.list().then((vs) => {
      setVoices(vs);
      if (vs.length > 0) setSelectedVoice(vs[0].name);
    }).catch(() => {});

    // A generation may still be running from a previous visit — pick it back up.
    const activeId = projectStore.getSnapshot().activeJobId;
    if (activeId) {
      api.generate.status(activeId)
        .then((status) => {
          setJob(status);
          lastCompletedRef.current = status.completed_chapters;
          if (status.status === "queued" || status.status === "running") {
            setGenerating(true);
          } else {
            projectStore.setActiveJob(null);
          }
        })
        .catch(() => projectStore.setActiveJob(null));
    }
  }, []);

  // Declarative polling: runs only while the current job is active, and cleans
  // up automatically on unmount or when the job reaches a terminal state.
  useEffect(() => {
    if (!job) return;
    if (job.status !== "queued" && job.status !== "running") return;
    const jobId = job.job_id;
    const id = setInterval(async () => {
      try {
        const status = await api.generate.status(jobId);
        setJob(status);
        const terminal =
          status.status === "done" || status.status === "failed" || status.status === "cancelled";
        // Only re-fetch the (heavy) chapter list when progress actually changed.
        if (status.completed_chapters !== lastCompletedRef.current || terminal) {
          lastCompletedRef.current = status.completed_chapters;
          refreshChapters();
        }
        if (terminal) {
          setGenerating(false);
          projectStore.setActiveJob(null);
        }
      } catch {
        setGenerating(false);
      }
    }, POLL_INTERVAL_MS);
    return () => clearInterval(id);
  }, [job, refreshChapters]);

  async function handleGenerate() {
    setError(null);
    setGenerating(true);
    lastCompletedRef.current = -1;
    try {
      const req: GenerateRequest = {
        voice: selectedVoice,
        ...settings,
      };
      const status = await api.generate.start(req);
      setJob(status);
      projectStore.setActiveJob(status.job_id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to start generation");
      setGenerating(false);
    }
  }

  async function handleCancel() {
    const jobId = job?.job_id;
    if (!jobId) return;
    try {
      await api.generate.cancel(jobId);
    } catch {
      // ignore — job may have already finished
    }
    setGenerating(false);
    projectStore.setActiveJob(null);
    api.generate.status(jobId).then(setJob).catch(() => {});
    refreshChapters();
  }

  const approvedCount = chapters.filter(
    (c) => c.status === "approved" || c.status === "generating" || c.status === "done"
  ).length;

  const isActive = job && (job.status === "queued" || job.status === "running");

  return (
    <div className="flex h-full gap-0">
      {/* Left panel — settings */}
      <aside className="w-72 shrink-0 overflow-y-auto border-r border-zinc-800 p-5 flex flex-col gap-6">
        <div>
          <h2 className="mb-3 text-sm font-semibold text-zinc-200">Model</h2>
          <ModelSelector
            modelId={settings.model_id ?? "turbo"}
            languageId={settings.language_id ?? "en"}
            onModelChange={(id) => setSettings((s) => ({ ...s, model_id: id }))}
            onLanguageChange={(id) => setSettings((s) => ({ ...s, language_id: id }))}
            disabled={!!isActive}
          />
        </div>

        <Separator className="bg-zinc-800" />

        <div>
          <h2 className="mb-4 text-sm font-semibold text-zinc-200">Voice</h2>
          <VoiceSelector
            value={selectedVoice}
            onChange={setSelectedVoice}
            disabled={!!isActive}
          />
          {voices.length === 0 && (
            <p className="mt-2 text-xs text-zinc-500">
              Upload a voice reference in the Voices page.
            </p>
          )}
        </div>

        <Separator className="bg-zinc-800" />

        <div>
          <h2 className="mb-4 text-sm font-semibold text-zinc-200">Settings</h2>
          <GenerationSettings
            value={settings}
            onChange={setSettings}
            disabled={!!isActive}
          />
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-y-auto p-6 flex flex-col gap-5">
        <div>
          <h1 className="text-lg font-semibold text-zinc-100">Generate</h1>
          <p className="text-sm text-zinc-500">
            {approvedCount} approved chapter{approvedCount !== 1 ? "s" : ""} ready
          </p>
        </div>

        {translationBanner && (
          <div className="rounded-md border border-indigo-500/30 bg-indigo-500/10 px-4 py-3 text-sm text-indigo-300 flex items-center gap-2">
            <span>ℹ</span>
            <span>
              Translation detected ({translationBanner}) — using Chatterbox Multilingual automatically
            </span>
          </div>
        )}

        {error && (
          <div className="rounded-md border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-400">
            {error}
          </div>
        )}

        <ProgressCard
          job={job}
          totalApproved={approvedCount}
          onGenerate={handleGenerate}
          onCancel={handleCancel}
          generating={generating}
        />

        <div>
          <h2 className="mb-3 text-sm font-medium text-zinc-400">Chapters</h2>
          <ChapterQueue chapters={chapters} job={job} />
        </div>
      </main>
    </div>
  );
}
