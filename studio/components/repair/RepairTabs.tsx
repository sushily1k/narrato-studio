"use client";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { AutoPatchForm } from "./AutoPatchForm";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { RefreshCw, Scissors } from "lucide-react";
import { AudioPlayer } from "@/components/shared/AudioPlayer";
import type { Chapter, Voice } from "@/lib/types";
import { api } from "@/lib/api";
import { useState } from "react";

interface RepairTabsProps {
  chapters: Chapter[];
  voices: Voice[];
}

export function RepairTabs({ chapters, voices }: RepairTabsProps) {
  return (
    <Tabs defaultValue="regenerate" className="w-full">
      <TabsList className="w-full border-b border-white/[0.06] bg-transparent">
        <TabsTrigger
          value="regenerate"
          className="data-[state=active]:border-b-2 data-[state=active]:border-indigo-500 data-[state=active]:text-indigo-300 rounded-none bg-transparent text-zinc-500"
        >
          Regenerate Chapter
        </TabsTrigger>
        <TabsTrigger
          value="clip"
          className="data-[state=active]:border-b-2 data-[state=active]:border-indigo-500 data-[state=active]:text-indigo-300 rounded-none bg-transparent text-zinc-500"
        >
          Generate Clip
        </TabsTrigger>
        <TabsTrigger
          value="patch"
          className="data-[state=active]:border-b-2 data-[state=active]:border-indigo-500 data-[state=active]:text-indigo-300 rounded-none bg-transparent text-zinc-500"
        >
          Auto-Patch
        </TabsTrigger>
      </TabsList>

      <TabsContent value="regenerate" className="pt-6">
        <RegenerateChapterPanel chapters={chapters} voices={voices} />
      </TabsContent>

      <TabsContent value="clip" className="pt-6">
        <GenerateClipPanel voices={voices} />
      </TabsContent>

      <TabsContent value="patch" className="pt-6">
        <AutoPatchForm chapters={chapters} voices={voices} />
      </TabsContent>
    </Tabs>
  );
}

// ─── Regenerate Chapter panel ─────────────────────────────────────────────────
function RegenerateChapterPanel({
  chapters,
  voices,
}: {
  chapters: Chapter[];
  voices: Voice[];
}) {
  const [chapterId, setChapterId] = useState<string>("");
  const [voiceId, setVoiceId] = useState<string>(
    voices.find((v) => v.isDefault)?.id ?? voices[0]?.id ?? ""
  );
  const [loading, setLoading] = useState(false);

  const handleRegenerate = async () => {
    if (!chapterId || !voiceId) return;
    setLoading(true);
    try {
      await api.repair.regenerate(chapterId, voiceId);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-lg space-y-5">
      <p className="text-sm text-zinc-400">
        Re-generate audio for an entire chapter using the current script and
        settings. This overwrites the existing audio file.
      </p>

      <div className="space-y-2">
        <Label className="text-xs text-zinc-400">Chapter</Label>
        <Select
          value={chapterId}
          onValueChange={(v: string | null) => { if (v != null) setChapterId(v); }}
        >
          <SelectTrigger className="border-white/[0.08] bg-white/[0.03] text-zinc-200">
            <SelectValue placeholder="Select chapter..." />
          </SelectTrigger>
          <SelectContent className="border-white/[0.08] bg-[#181820]">
            {chapters.map((c) => (
              <SelectItem key={c.id} value={c.id} className="text-zinc-200">
                {c.title}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <div className="space-y-2">
        <Label className="text-xs text-zinc-400">Voice</Label>
        <Select
          value={voiceId}
          onValueChange={(v: string | null) => { if (v != null) setVoiceId(v); }}
        >
          <SelectTrigger className="border-white/[0.08] bg-white/[0.03] text-zinc-200">
            <SelectValue placeholder="Select voice..." />
          </SelectTrigger>
          <SelectContent className="border-white/[0.08] bg-[#181820]">
            {voices.map((v) => (
              <SelectItem key={v.id} value={v.id} className="text-zinc-200">
                {v.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <Button
        onClick={handleRegenerate}
        disabled={!chapterId || !voiceId || loading}
        className="bg-indigo-600 text-white hover:bg-indigo-500"
      >
        {loading ? (
          <RefreshCw className="mr-2 h-4 w-4 animate-spin" />
        ) : (
          <RefreshCw className="mr-2 h-4 w-4" />
        )}
        Regenerate Chapter
      </Button>
    </div>
  );
}

// ─── Generate Clip panel ──────────────────────────────────────────────────────
function GenerateClipPanel({ voices }: { voices: Voice[] }) {
  const [text, setText] = useState("");
  const [voiceId, setVoiceId] = useState<string>(
    voices.find((v) => v.isDefault)?.id ?? voices[0]?.id ?? ""
  );
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleGenerate = async () => {
    if (!text.trim() || !voiceId) return;
    setLoading(true);
    setError(null);
    setAudioUrl(null);
    try {
      const result = await api.repair.clip({ text, voiceId });
      setAudioUrl(result.audioUrl);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Generation failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-lg space-y-5">
      <p className="text-sm text-zinc-400">
        Generate a short audio clip from any text — useful for testing voices or
        generating replacement sentences.
      </p>

      <div className="space-y-2">
        <Label className="text-xs text-zinc-400">Text</Label>
        <Textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Type the text you want to synthesize..."
          className="min-h-28 border-white/[0.08] bg-white/[0.03] text-zinc-200 placeholder-zinc-700"
        />
        <p className="text-right text-[11px] text-zinc-600">
          {text.length} chars
        </p>
      </div>

      <div className="space-y-2">
        <Label className="text-xs text-zinc-400">Voice</Label>
        <Select
          value={voiceId}
          onValueChange={(v: string | null) => { if (v != null) setVoiceId(v); }}
        >
          <SelectTrigger className="border-white/[0.08] bg-white/[0.03] text-zinc-200">
            <SelectValue placeholder="Select voice..." />
          </SelectTrigger>
          <SelectContent className="border-white/[0.08] bg-[#181820]">
            {voices.map((v) => (
              <SelectItem key={v.id} value={v.id} className="text-zinc-200">
                {v.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {error && (
        <p className="rounded-lg bg-red-500/10 px-3 py-2 text-sm text-red-400">
          {error}
        </p>
      )}

      <Button
        onClick={handleGenerate}
        disabled={!text.trim() || !voiceId || loading}
        className="bg-indigo-600 text-white hover:bg-indigo-500"
      >
        {loading ? (
          <RefreshCw className="mr-2 h-4 w-4 animate-spin" />
        ) : (
          <Scissors className="mr-2 h-4 w-4" />
        )}
        Generate Clip
      </Button>

      {audioUrl && (
        <div className="space-y-2">
          <Label className="text-xs text-zinc-400">Preview</Label>
          <AudioPlayer src={audioUrl} />
        </div>
      )}
    </div>
  );
}
