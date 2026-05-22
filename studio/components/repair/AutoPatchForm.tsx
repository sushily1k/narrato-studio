"use client";

import { useRef, useState } from "react";
import { Play, Square, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { api } from "@/lib/api";
import type { Chapter } from "@/lib/types";

interface AutoPatchFormProps {
  chapters: Chapter[];
  voice: string;
}

export function AutoPatchForm({ chapters, voice }: AutoPatchFormProps) {
  const [chapterId, setChapterId] = useState<string>("");
  const [badPhrase, setBadPhrase] = useState("");
  const [replacement, setReplacement] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [playing, setPlaying] = useState(false);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const doneChapters = chapters.filter((c) => c.status === "done");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!chapterId || !badPhrase.trim() || !replacement.trim()) return;

    setLoading(true);
    setError(null);
    if (audioUrl) {
      URL.revokeObjectURL(audioUrl);
      setAudioUrl(null);
    }
    audioRef.current?.pause();
    setPlaying(false);

    try {
      const blob = await api.repair.patch({
        chapter_id: chapterId,
        bad_phrase: badPhrase.trim(),
        replacement: replacement.trim(),
        voice,
      });
      setAudioUrl(URL.createObjectURL(blob));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Patch failed");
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

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-4">
      <div className="flex flex-col gap-1.5">
        <Label className="text-xs text-zinc-400">Chapter</Label>
        <Select value={chapterId} onValueChange={(v) => v && setChapterId(v)}>
          <SelectTrigger className="bg-zinc-900 border-zinc-700 text-zinc-200">
            <SelectValue placeholder={doneChapters.length === 0 ? "No generated chapters" : "Select chapter"} />
          </SelectTrigger>
          <SelectContent className="bg-zinc-900 border-zinc-700">
            {doneChapters.map((c) => (
              <SelectItem key={c.id} value={c.id} className="text-zinc-200 focus:bg-zinc-800">
                {c.index + 1}. {c.title}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <div className="flex flex-col gap-1.5">
        <Label className="text-xs text-zinc-400">Bad phrase (exact words to find)</Label>
        <Input
          value={badPhrase}
          onChange={(e) => setBadPhrase(e.target.value)}
          placeholder="e.g. the quick brawn fox"
          className="bg-zinc-900 border-zinc-700 text-zinc-200 placeholder:text-zinc-600"
        />
        <p className="text-xs text-zinc-600">
          Whisper will locate these words in the chapter audio and replace them.
        </p>
      </div>

      <div className="flex flex-col gap-1.5">
        <Label className="text-xs text-zinc-400">Replacement text</Label>
        <Input
          value={replacement}
          onChange={(e) => setReplacement(e.target.value)}
          placeholder="e.g. the quick brown fox"
          className="bg-zinc-900 border-zinc-700 text-zinc-200 placeholder:text-zinc-600"
        />
      </div>

      {error && (
        <p className="rounded-md border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-400">
          {error}
        </p>
      )}

      <Button
        type="submit"
        disabled={loading || !chapterId || !badPhrase.trim() || !replacement.trim() || doneChapters.length === 0}
        className="bg-indigo-600 hover:bg-indigo-500 text-white"
      >
        {loading ? (
          <>
            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            Patching (may take 30–90 s)…
          </>
        ) : (
          "Apply Patch"
        )}
      </Button>

      {audioUrl && (
        <div className="flex items-center gap-3 rounded-lg border border-emerald-500/30 bg-emerald-500/5 px-4 py-3">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={togglePlay}
            className="h-8 w-8 p-0 text-emerald-400 hover:text-emerald-200"
          >
            {playing ? <Square className="h-4 w-4" /> : <Play className="h-4 w-4" />}
          </Button>
          <div>
            <p className="text-sm font-medium text-emerald-400">Patch applied</p>
            <p className="text-xs text-zinc-500">Chapter WAV updated. Press play to verify.</p>
          </div>
        </div>
      )}
    </form>
  );
}
