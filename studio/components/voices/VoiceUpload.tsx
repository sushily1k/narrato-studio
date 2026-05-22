"use client";

import { useRef, useState } from "react";
import { Upload, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api } from "@/lib/api";
import type { Voice } from "@/lib/types";

interface VoiceUploadProps {
  onUploaded: (voice: Voice) => void;
}

export function VoiceUpload({ onUploaded }: VoiceUploadProps) {
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0];
    if (!f) return;
    setFile(f);
    if (!name) {
      // Pre-fill name from filename (strip extension)
      setName(f.name.replace(/\.[^.]+$/, "").replace(/[^a-z0-9_-]/gi, "_").toLowerCase());
    }
    setError(null);
  }

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!file || !name.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const voice = await api.voices.upload(file, name.trim());
      onUploaded(voice);
      setFile(null);
      setName("");
      if (inputRef.current) inputRef.current.value = "";
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <form
      onSubmit={handleUpload}
      className="rounded-lg border border-zinc-800 bg-zinc-900/40 p-4 flex flex-col gap-3"
    >
      <p className="text-sm font-medium text-zinc-300">Add voice reference</p>

      <div className="flex flex-col gap-1.5">
        <Label className="text-xs text-zinc-500">Audio file (WAV or MP3)</Label>
        <input
          ref={inputRef}
          type="file"
          accept=".wav,.mp3,.flac,.m4a"
          onChange={handleFileChange}
          className="text-sm text-zinc-400 file:mr-3 file:rounded-md file:border file:border-zinc-700 file:bg-zinc-800 file:px-3 file:py-1 file:text-xs file:text-zinc-300 file:cursor-pointer"
        />
      </div>

      <div className="flex flex-col gap-1.5">
        <Label className="text-xs text-zinc-500">Voice name</Label>
        <Input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="e.g. sushil"
          className="h-8 bg-zinc-900 border-zinc-700 text-zinc-200 placeholder:text-zinc-600 text-sm"
        />
      </div>

      {error && (
        <p className="text-xs text-red-400">{error}</p>
      )}

      <Button
        type="submit"
        size="sm"
        disabled={loading || !file || !name.trim()}
        className="bg-indigo-600 hover:bg-indigo-500 text-white"
      >
        {loading ? (
          <>
            <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
            Uploading…
          </>
        ) : (
          <>
            <Upload className="mr-1.5 h-3.5 w-3.5" />
            Upload Voice
          </>
        )}
      </Button>
    </form>
  );
}
