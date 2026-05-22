"use client";

import { useRef, useState, useCallback } from "react";
import { Upload, Mic } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { cn } from "@/lib/utils";
import { api } from "@/lib/api";
import type { Voice } from "@/lib/types";

interface VoiceUploadProps {
  onUploaded: (voice: Voice) => void;
}

const ACCEPTED = [".wav", ".mp3", ".flac", ".m4a"];

export function VoiceUpload({ onUploaded }: VoiceUploadProps) {
  const [dragging, setDragging] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const handleFile = useCallback((f: File) => {
    setFile(f);
    // Pre-fill name from filename (without extension)
    const base = f.name.replace(/\.[^.]+$/, "");
    setName(base);
    setError(null);
  }, []);

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragging(false);
      const f = e.dataTransfer.files[0];
      if (f) handleFile(f);
    },
    [handleFile]
  );

  const handleUpload = async () => {
    if (!file || !name.trim()) return;
    setUploading(true);
    setError(null);
    try {
      const voice = await api.voices.upload(file, name.trim());
      onUploaded(voice);
      setFile(null);
      setName("");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="flex flex-col gap-4 rounded-xl border border-dashed border-white/[0.1] bg-white/[0.02] p-5">
      <div className="flex items-center gap-2">
        <Mic className="h-4 w-4 text-zinc-500" />
        <p className="text-sm font-medium text-zinc-300">Add New Voice</p>
      </div>

      {/* Drop zone */}
      <div
        onDrop={handleDrop}
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onClick={() => inputRef.current?.click()}
        className={cn(
          "flex cursor-pointer flex-col items-center gap-2 rounded-lg border-2 border-dashed py-8 transition-all",
          dragging
            ? "border-indigo-500 bg-indigo-500/10"
            : file
              ? "border-emerald-500/40 bg-emerald-500/5"
              : "border-white/[0.08] hover:border-white/[0.18]"
        )}
      >
        <input
          ref={inputRef}
          type="file"
          accept={ACCEPTED.join(",")}
          onChange={(e) => { const f = e.target.files?.[0]; if (f) handleFile(f); }}
          className="hidden"
        />
        <Upload
          className={cn(
            "h-5 w-5 transition-colors",
            dragging ? "text-indigo-400" : file ? "text-emerald-400" : "text-zinc-600"
          )}
        />
        <p className="text-xs text-zinc-500">
          {file ? file.name : "Drop audio file here — .wav, .mp3, .flac, .m4a"}
        </p>
      </div>

      {/* Name input */}
      <div className="space-y-1.5">
        <Label className="text-xs text-zinc-400">Voice name</Label>
        <Input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="e.g. Sushil"
          className="border-white/[0.08] bg-white/[0.03] text-zinc-200 placeholder-zinc-700"
        />
      </div>

      {error && (
        <p className="text-xs text-red-400">{error}</p>
      )}

      <Button
        onClick={handleUpload}
        disabled={!file || !name.trim() || uploading}
        className="bg-indigo-600 text-white hover:bg-indigo-500"
      >
        {uploading ? "Uploading..." : "Upload Voice"}
      </Button>
    </div>
  );
}
