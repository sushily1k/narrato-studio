"use client";

import { useState, useEffect, useRef } from "react";
import { Download, FileOutput, Loader } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { api } from "@/lib/api";
import type { Chapter, ExportFormat } from "@/lib/types";

const FORMAT_INFO: Record<ExportFormat, { label: string; blurb: string; ext: string }> = {
  m4b: { label: "M4B — chapterised audiobook", blurb: "Single file with chapter markers + metadata. For Apple Books, Google Play, or direct sale.", ext: "m4b" },
  acx: { label: "ACX (Audible) — per-chapter zip", blurb: "One mastered 192 kbps MP3 per chapter (44.1 kHz, RMS −23…−18 dB, peak ≤ −3 dB, room tone). Ready to upload at acx.com.", ext: "zip" },
  mp3: { label: "MP3 — single merged file", blurb: "All chapters merged into one MP3. Best general compatibility.", ext: "mp3" },
  wav: { label: "WAV — single merged file, lossless", blurb: "All chapters merged into one lossless WAV.", ext: "wav" },
};

export default function ExportPage() {
  const [chapters, setChapters]       = useState<Chapter[]>([]);
  const [format, setFormat]           = useState<ExportFormat>("m4b");
  const [title, setTitle]             = useState("");
  const [author, setAuthor]           = useState("");
  const [exporting, setExporting]     = useState(false);
  const [downloadUrl, setDownloadUrl] = useState<string | null>(null);
  const [error, setError]             = useState<string | null>(null);
  const anchorRef = useRef<HTMLAnchorElement>(null);

  useEffect(() => {
    api.chapters.list().then(setChapters).catch(console.error);
  }, []);

  const doneChapters = chapters.filter((c) => c.status === "done");
  const totalMins    = Math.round(doneChapters.reduce((s, c) => s + c.estimatedMinutes, 0));
  const ext          = FORMAT_INFO[format].ext;
  const needsMeta    = format === "m4b";

  const handleExport = async () => {
    setExporting(true);
    setError(null);
    if (downloadUrl) URL.revokeObjectURL(downloadUrl);
    setDownloadUrl(null);
    try {
      const blob = await api.export.download({
        format,
        title:  title.trim() || undefined,
        author: author.trim() || undefined,
      });
      const url = URL.createObjectURL(blob);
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
          Download your completed audiobook — distribution-ready.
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
          <Select value={format} onValueChange={(v) => setFormat(v as ExportFormat)}>
            <SelectTrigger className="border-white/[0.08] bg-white/[0.03] text-zinc-200">
              <SelectValue />
            </SelectTrigger>
            <SelectContent className="border-white/[0.08] bg-[#181820]">
              {(Object.keys(FORMAT_INFO) as ExportFormat[]).map((f) => (
                <SelectItem key={f} value={f} className="text-zinc-200">{FORMAT_INFO[f].label}</SelectItem>
              ))}
            </SelectContent>
          </Select>
          <p className="text-xs text-zinc-600">{FORMAT_INFO[format].blurb}</p>
        </div>

        {needsMeta && (
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-2">
              <Label className="text-xs text-zinc-400">Book title</Label>
              <Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="My Book"
                className="border-white/[0.08] bg-white/[0.03] text-zinc-200" />
            </div>
            <div className="space-y-2">
              <Label className="text-xs text-zinc-400">Author</Label>
              <Input value={author} onChange={(e) => setAuthor(e.target.value)} placeholder="Author name"
                className="border-white/[0.08] bg-white/[0.03] text-zinc-200" />
            </div>
          </div>
        )}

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
              download={`narrato_audiobook.${ext}`}
              className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-500"
            >
              <Download className="h-4 w-4" />
              Download narrato_audiobook.{ext}
            </a>
          </div>
        )}
      </div>
    </div>
  );
}
