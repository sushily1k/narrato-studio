"use client";

import { useState, useEffect } from "react";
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
import type { Chapter, ExportResult } from "@/lib/types";

export default function ExportPage() {
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [format, setFormat] = useState<"mp3" | "wav" | "m4b">("mp3");
  const [mergeChapters, setMergeChapters] = useState(true);
  const [exporting, setExporting] = useState(false);
  const [result, setResult] = useState<ExportResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.chapters.list().then(setChapters).catch(console.error);
  }, []);

  const doneChapters = chapters.filter((c) => c.status === "done");
  const totalWords = doneChapters.reduce((s, c) => s + c.wordCount, 0);
  const estimatedMins = Math.round(totalWords / 140);

  const handleExport = async () => {
    setExporting(true);
    setError(null);
    setResult(null);
    try {
      const res = await api.export.start({ format, mergeChapters });
      setResult(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Export failed");
    } finally {
      setExporting(false);
    }
  };

  function formatDuration(secs: number) {
    const h = Math.floor(secs / 3600);
    const m = Math.floor((secs % 3600) / 60);
    const s = secs % 60;
    return h > 0 ? `${h}h ${m}m ${s}s` : `${m}m ${s}s`;
  }

  return (
    <div className="mx-auto max-w-2xl px-6 py-8">
      <div className="mb-8">
        <h1 className="text-2xl font-bold tracking-tight text-zinc-100">Export</h1>
        <p className="mt-1.5 text-sm text-zinc-500">
          Download your completed audiobook in your preferred format.
        </p>
      </div>

      {/* Summary */}
      <div className="mb-6 grid grid-cols-3 gap-4">
        {[
          {
            label: "Chapters ready",
            value: `${doneChapters.length} / ${chapters.length}`,
          },
          { label: "Total words", value: totalWords.toLocaleString() },
          {
            label: "Estimated duration",
            value: `~${estimatedMins} min`,
          },
        ].map(({ label, value }) => (
          <div
            key={label}
            className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-4 text-center"
          >
            <p className="text-lg font-semibold text-zinc-100">{value}</p>
            <p className="text-xs text-zinc-600">{label}</p>
          </div>
        ))}
      </div>

      <div className="space-y-5 rounded-xl border border-white/[0.06] bg-white/[0.02] p-5">
        {/* Format */}
        <div className="space-y-2">
          <Label className="text-xs text-zinc-400">Output Format</Label>
          <Select
            value={format}
            onValueChange={(v: "mp3" | "wav" | "m4b" | null) => { if (v != null) setFormat(v); }}
          >
            <SelectTrigger className="border-white/[0.08] bg-white/[0.03] text-zinc-200">
              <SelectValue />
            </SelectTrigger>
            <SelectContent className="border-white/[0.08] bg-[#181820]">
              <SelectItem value="mp3" className="text-zinc-200">
                MP3 — best compatibility
              </SelectItem>
              <SelectItem value="wav" className="text-zinc-200">
                WAV — lossless
              </SelectItem>
              <SelectItem value="m4b" className="text-zinc-200">
                M4B — audiobook with chapters
              </SelectItem>
            </SelectContent>
          </Select>
        </div>

        {/* Merge option */}
        <div className="flex items-center gap-3">
          <input
            id="merge"
            type="checkbox"
            checked={mergeChapters}
            onChange={(e) => setMergeChapters(e.target.checked)}
            className="h-4 w-4 rounded border-zinc-700 bg-zinc-900 accent-indigo-500"
          />
          <Label htmlFor="merge" className="cursor-pointer text-sm text-zinc-300">
            Merge all chapters into a single file
          </Label>
        </div>

        {error && (
          <p className="rounded-lg bg-red-500/10 px-3 py-2 text-sm text-red-400">
            {error}
          </p>
        )}

        {/* Export button */}
        <Button
          onClick={handleExport}
          disabled={doneChapters.length === 0 || exporting}
          className="w-full bg-indigo-600 text-white hover:bg-indigo-500"
          size="lg"
        >
          {exporting ? (
            <>
              <Loader className="mr-2 h-4 w-4 animate-spin" />
              Exporting...
            </>
          ) : (
            <>
              <FileOutput className="mr-2 h-4 w-4" />
              Export Audiobook
            </>
          )}
        </Button>

        {/* Download link */}
        {result && (
          <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-4">
            <p className="mb-1 text-sm font-semibold text-emerald-400">
              Export complete
            </p>
            <p className="mb-3 text-xs text-zinc-500">
              {result.filename} &middot;{" "}
              {formatDuration(result.totalDurationSecs)}
            </p>
            <a
              href={result.downloadUrl}
              download={result.filename}
              className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-emerald-500"
            >
              <Download className="h-4 w-4" />
              Download {result.filename}
            </a>
          </div>
        )}
      </div>

      {doneChapters.length === 0 && (
        <p className="mt-4 text-center text-xs text-zinc-600">
          Generate audio for at least one chapter before exporting.
        </p>
      )}
    </div>
  );
}
