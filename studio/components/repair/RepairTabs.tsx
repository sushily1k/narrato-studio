"use client";

import { useRef, useState } from "react";
import { Play, Square, Loader2 } from "lucide-react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Slider } from "@/components/ui/slider";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { AutoPatchForm } from "./AutoPatchForm";
import { api } from "@/lib/api";
import type { Chapter, JobStatusResponse } from "@/lib/types";

const POLL_INTERVAL_MS = 2000;

interface RepairTabsProps {
  chapters: Chapter[];
  voice: string;
  onChaptersRefresh: () => void;
}

// ── Flow 1: Clip ─────────────────────────────────────────────────────────────

function ClipTab({ voice }: { voice: string }) {
  const [text, setText] = useState("");
  const [temperature, setTemperature] = useState(0.8);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [playing, setPlaying] = useState(false);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  function scalar(v: number | readonly number[]): number {
    return Array.isArray(v) ? (v as number[])[0] : (v as number);
  }

  async function handleGenerate() {
    if (!text.trim()) return;
    setLoading(true);
    setError(null);
    if (audioUrl) {
      URL.revokeObjectURL(audioUrl);
      setAudioUrl(null);
    }
    audioRef.current?.pause();
    setPlaying(false);
    try {
      const blob = await api.repair.clip({ text: text.trim(), voice, temperature });
      setAudioUrl(URL.createObjectURL(blob));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Generation failed");
    } finally {
      setLoading(false);
    }
  }

  function togglePlay() {
    if (!audioUrl) return;
    if (playing) {
      audioRef.current?.pause();
      setPlaying(false);
      return;
    }
    const audio = audioRef.current ?? new Audio(audioUrl);
    audioRef.current = audio;
    audio.onended = () => setPlaying(false);
    audio.play();
    setPlaying(true);
  }

  function handleDownload() {
    if (!audioUrl) return;
    const a = document.createElement("a");
    a.href = audioUrl;
    a.download = "clip.wav";
    a.click();
  }

  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-zinc-500">
        Generate a one-off WAV clip — useful for testing phrasing before committing a patch.
      </p>

      <div className="flex flex-col gap-1.5">
        <Label className="text-xs text-zinc-400">Text</Label>
        <Textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Type the text you want to synthesise…"
          rows={4}
          className="resize-none bg-zinc-900 border-zinc-700 text-zinc-200 placeholder:text-zinc-600"
        />
      </div>

      <div className="flex flex-col gap-2">
        <div className="flex items-center justify-between">
          <Label className="text-xs text-zinc-400">Temperature</Label>
          <span className="text-xs tabular-nums text-zinc-300">{temperature.toFixed(2)}</span>
        </div>
        <Slider
          min={0.1}
          max={1.5}
          step={0.05}
          value={[temperature]}
          onValueChange={(v) => setTemperature(scalar(v))}
        />
      </div>

      {error && (
        <p className="rounded-md border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-400">
          {error}
        </p>
      )}

      <Button
        onClick={handleGenerate}
        disabled={loading || !text.trim()}
        className="bg-indigo-600 hover:bg-indigo-500 text-white"
      >
        {loading ? (
          <>
            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            Generating…
          </>
        ) : (
          "Generate Clip"
        )}
      </Button>

      {audioUrl && (
        <div className="flex items-center gap-3 rounded-lg border border-indigo-500/30 bg-indigo-500/5 px-4 py-3">
          <Button
            variant="ghost"
            size="sm"
            onClick={togglePlay}
            className="h-8 w-8 p-0 text-indigo-400 hover:text-indigo-200"
          >
            {playing ? <Square className="h-4 w-4" /> : <Play className="h-4 w-4" />}
          </Button>
          <div className="flex-1">
            <p className="text-sm font-medium text-indigo-300">Clip ready</p>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={handleDownload}
            className="border-zinc-700 text-zinc-400 hover:text-zinc-200"
          >
            Download
          </Button>
        </div>
      )}
    </div>
  );
}

// ── Flow 3: Regen ─────────────────────────────────────────────────────────────

function RegenTab({
  chapters,
  voice,
  onChaptersRefresh,
}: {
  chapters: Chapter[];
  voice: string;
  onChaptersRefresh: () => void;
}) {
  const [chapterId, setChapterId] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [job, setJob] = useState<JobStatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  function stopPolling() {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }

  async function handleRegen() {
    if (!chapterId) return;
    setLoading(true);
    setError(null);
    setJob(null);
    stopPolling();
    try {
      const result = await api.repair.regen({ chapter_id: chapterId, voice });
      const j: JobStatusResponse = {
        job_id: result.job_id,
        status: result.status as JobStatusResponse["status"],
        total_chapters: 1,
        completed_chapters: 0,
        current_chapter: null,
        current_chunk: null,
        total_chunks: null,
        eta_seconds: null,
        errors: [],
      };
      setJob(j);
      pollRef.current = setInterval(async () => {
        try {
          const status = await api.generate.status(result.job_id);
          setJob(status);
          onChaptersRefresh();
          if (status.status === "done" || status.status === "failed" || status.status === "cancelled") {
            stopPolling();
            setLoading(false);
          }
        } catch {
          stopPolling();
          setLoading(false);
        }
      }, POLL_INTERVAL_MS);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Regen failed");
      setLoading(false);
    }
  }

  const chapter = chapters.find((c) => c.id === chapterId);

  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-zinc-500">
        Re-generate an entire chapter from the current approved script. The old WAV is replaced.
      </p>

      <div className="flex flex-col gap-1.5">
        <Label className="text-xs text-zinc-400">Chapter</Label>
        <Select value={chapterId} onValueChange={(v) => v && setChapterId(v)}>
          <SelectTrigger className="bg-zinc-900 border-zinc-700 text-zinc-200">
            <SelectValue placeholder={chapters.length === 0 ? "No chapters" : "Select chapter"} />
          </SelectTrigger>
          <SelectContent className="bg-zinc-900 border-zinc-700">
            {chapters.map((c) => (
              <SelectItem key={c.id} value={c.id} className="text-zinc-200 focus:bg-zinc-800">
                <div className="flex items-center gap-2">
                  <span>{c.index + 1}. {c.title}</span>
                  <StatusBadge status={c.status} />
                </div>
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {chapter && (
        <div className="rounded-lg border border-zinc-800 bg-zinc-900/40 px-4 py-3 text-sm text-zinc-400">
          {chapter.wordCount.toLocaleString()} words · ~{chapter.estimatedMinutes.toFixed(1)} min
        </div>
      )}

      {error && (
        <p className="rounded-md border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-400">
          {error}
        </p>
      )}

      {job && (
        <div className="rounded-lg border border-zinc-800 bg-zinc-900/40 px-4 py-3">
          <div className="flex items-center justify-between text-sm">
            <span className="text-zinc-300 capitalize">{job.status}</span>
            {job.current_chapter && (
              <span className="text-xs text-zinc-500 truncate max-w-[60%]">
                {job.current_chapter}
                {job.current_chunk != null && job.total_chunks != null && (
                  <span className="ml-1 text-zinc-600">
                    chunk {job.current_chunk}/{job.total_chunks}
                  </span>
                )}
              </span>
            )}
          </div>
          {job.errors.map((e, i) => (
            <p key={i} className="mt-1 text-xs text-red-400">{e}</p>
          ))}
        </div>
      )}

      <Button
        onClick={handleRegen}
        disabled={loading || !chapterId}
        className="bg-amber-600 hover:bg-amber-500 text-white"
      >
        {loading ? (
          <>
            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            Regenerating…
          </>
        ) : (
          "Regenerate Chapter"
        )}
      </Button>
    </div>
  );
}

// ── Container ─────────────────────────────────────────────────────────────────

export function RepairTabs({ chapters, voice, onChaptersRefresh }: RepairTabsProps) {
  return (
    <Tabs defaultValue="clip">
      <TabsList className="mb-6 bg-zinc-900 border border-zinc-800">
        <TabsTrigger value="clip" className="data-[state=active]:bg-zinc-800 text-zinc-400 data-[state=active]:text-zinc-100">
          Generate Clip
        </TabsTrigger>
        <TabsTrigger value="patch" className="data-[state=active]:bg-zinc-800 text-zinc-400 data-[state=active]:text-zinc-100">
          Auto-Patch
        </TabsTrigger>
        <TabsTrigger value="regen" className="data-[state=active]:bg-zinc-800 text-zinc-400 data-[state=active]:text-zinc-100">
          Regen Chapter
        </TabsTrigger>
      </TabsList>

      <TabsContent value="clip">
        <ClipTab voice={voice} />
      </TabsContent>

      <TabsContent value="patch">
        <AutoPatchForm chapters={chapters} voice={voice} />
      </TabsContent>

      <TabsContent value="regen">
        <RegenTab chapters={chapters} voice={voice} onChaptersRefresh={onChaptersRefresh} />
      </TabsContent>
    </Tabs>
  );
}
