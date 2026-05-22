"use client";

import { useState, useEffect, useRef } from "react";
import { Download, FileOutput, Loader } from "lucide-react";
import { Button } from "@/components/ui/button";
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

export default function ExportPage() {
  const [chapters, setChapters]       = useState<Chapter[]>([]);
  const [format, setFormat]           = useState<"mp3" | "wav">("mp3");
  const [exporting, setExporting]     = useState(false);
  const [downloadUrl, setDownloadUrl] = useState<string | null>(null);
  const [error, setError]             = useState<string | null>(null);
  const anchorRef = useRef<HTMLAnchorElement>(null);

  useEffect(() => {
    api.chapters.list().then(setChapters).catch(console.error);
  }, []);

  const doneChapters = chapters.filter((c) => c.status === "done");
  const totalMins    = Math.round(doneChapters.reduce((s, c) => s + c.estimatedMinutes, 0));

  const handleExport = async () => {
    setExporting(true);
    setError(null);
    if (downloadUrl) URL.revokeObjectURL(downloadUrl);
    setDownloadUrl(null);
    try {
      const blob = await api.export.download({ format });
      const url  = URL.createObjectURL(blob);
      setDownloadUrl(url);
      setTimeout(() => anchorRef.current?.click(), 100);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Export failed");
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="mx-auto max-w-2xl px-6 py-8">
      <div className="mb-8">
        <h1 className="text-2xl font-bold tracking-tight text-zinc-100">Export</h1>
        <p className="mt-1.5 text-sm text-zinc-500">
          Download your completed audiobook.
        </p>
      </div>

      <div className="mb-6 grid grid-cols-3 gap-4">
        {[
          { label: "Chapters ready", value: `${doneChapters.length} / ${chapters.length}` },
          { label: "Total words",    value: doneChapters.reduce((s, c) => s + c.wordCount, 0).toLocaleString() },
          { label: "Est. duration",  value: `~${totalMins} min` },
        ].map(({ label, value }) => (
          <div key={label} className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-4 text-center">
            <p className="text-lg font-semibold text-zinc-100">{value}</p>
            <p className="text-xs text-zinc-600">{label}</p>
          </div>
        ))}
      </div>

      <div className="space-y-5 rounded-xl border border-white/[0.06] bg-white/[0.02] p-5">
        <div className="space-y-2">
          <Label className="text-xs text-zinc-400">Output Format</Label>
          <Select value={format} onValueChange={(v) => setFormat(v as "mp3" | "wav")}>
            <SelectTrigger className="border-white/[0.08] bg-white/[0.03] text-zinc-200">
              <SelectValue />
            </SelectTrigger>
            <SelectContent className="border-white/[0.08] bg-[#181820]">
              <SelectItem value="mp3" className="text-zinc-200">MP3 — best compatibility</SelectItem>
              <SelectItem value="wav" className="text-zinc-200">WAV — lossless</SelectItem>
            </SelectContent>
          </Select>
        </div>

        {error && (
          <p className="rounded-lg bg-red-500/10 px-3 py-2 text-sm text-red-400">{error}</p>
        )}

        <Button
          onClick={handleExport}
          disabled={doneChapters.length === 0 || exporting}
          className="w-full bg-indigo-600 text-white hover:bg-indigo-500"
          size="lg"
        >
          {exporting ? (
            <><Loader className="mr-2 h-4 w-4 animate-spin" />Exporting…</>
          ) : (
            <><FileOutput className="mr-2 h-4 w-4" />Export Audiobook</>
          )}
        </Button>

        {downloadUrl && (
          <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-4">
            <p className="mb-3 text-sm font-semibold text-emerald-400">Ready — downloading…</p>
            <a
              ref={anchorRef}
              href={downloadUrl}
              download={`audiobook.${format}`}
              className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-500"
            >
              <Download className="h-4 w-4" />
              Download audiobook.{format}
            </a>
          </div>
        )}
      </div>
    </div>
  );
}
