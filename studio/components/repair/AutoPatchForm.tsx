"use client";

import { useState } from "react";
import { Wand, RefreshCw } from "lucide-react";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { AudioPlayer } from "@/components/shared/AudioPlayer";
import { api } from "@/lib/api";
import type { Chapter, Voice } from "@/lib/types";

interface AutoPatchFormProps {
  chapters: Chapter[];
  voices: Voice[];
}

export function AutoPatchForm({ chapters, voices }: AutoPatchFormProps) {
  const [chapterId, setChapterId] = useState<string>("");
  const [findText, setFindText] = useState("");
  const [replaceText, setReplaceText] = useState("");
  const [loading, setLoading] = useState(false);
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  const defaultVoice = voices.find((v) => v.isDefault)?.id ?? voices[0]?.id;

  const handlePatch = async () => {
    if (!chapterId || !findText.trim() || !replaceText.trim()) return;
    setLoading(true);
    setError(null);
    setAudioUrl(null);
    setSuccess(false);
    try {
      const result = await api.repair.patch({
        chapterId,
        findText,
        replaceText,
        voice: defaultVoice,
      });
      setAudioUrl(result.audioUrl);
      setSuccess(true);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Patch failed");
    } finally {
      setLoading(false);
    }
  };

  const canPatch =
    !!chapterId && findText.trim().length > 0 && replaceText.trim().length > 0;

  return (
    <div className="max-w-lg space-y-5">
      <p className="text-sm text-zinc-400">
        Find a phrase in a chapter&apos;s script, replace it with corrected text,
        and re-generate only the affected audio segment.
      </p>

      {/* Chapter selector */}
      <div className="space-y-2">
        <Label className="text-xs text-zinc-400">Chapter</Label>
        <Select value={chapterId} onValueChange={(v: string | null) => { if (v != null) setChapterId(v); }}>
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

      {/* Find */}
      <div className="space-y-2">
        <Label className="text-xs text-zinc-400">Find this text</Label>
        <Input
          value={findText}
          onChange={(e) => setFindText(e.target.value)}
          placeholder="Exact phrase to find..."
          className="border-white/[0.08] bg-white/[0.03] text-zinc-200 placeholder-zinc-700"
        />
      </div>

      {/* Replace */}
      <div className="space-y-2">
        <Label className="text-xs text-zinc-400">Replace with</Label>
        <Input
          value={replaceText}
          onChange={(e) => setReplaceText(e.target.value)}
          placeholder="Corrected text..."
          className="border-white/[0.08] bg-white/[0.03] text-zinc-200 placeholder-zinc-700"
        />
      </div>

      {error && (
        <p className="rounded-lg bg-red-500/10 px-3 py-2 text-sm text-red-400">
          {error}
        </p>
      )}

      {success && (
        <p className="rounded-lg bg-emerald-500/10 px-3 py-2 text-sm text-emerald-400">
          Patch applied. Preview the result below.
        </p>
      )}

      <Button
        onClick={handlePatch}
        disabled={!canPatch || loading}
        className="bg-indigo-600 text-white hover:bg-indigo-500"
      >
        {loading ? (
          <RefreshCw className="mr-2 h-4 w-4 animate-spin" />
        ) : (
          <Wand className="mr-2 h-4 w-4" />
        )}
        Patch
      </Button>

      {audioUrl && (
        <div className="space-y-2">
          <Label className="text-xs text-zinc-400">Patched audio preview</Label>
          <AudioPlayer src={audioUrl} />
        </div>
      )}
    </div>
  );
}
