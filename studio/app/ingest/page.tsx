"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Loader } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ManuscriptUpload } from "@/components/ingest/ManuscriptUpload";
import { CleanupWizard } from "@/components/ingest/CleanupWizard";
import { ChapterPreview } from "@/components/ingest/ChapterPreview";
import { api } from "@/lib/api";
import type { Chapter, CleanupOptions } from "@/lib/types";

const DEFAULT_OPTIONS: CleanupOptions = {
  numbers: "words",
  bullets: "prose",
  headings: "announce",
  tables: "announce",
  urls: "remove",
};

export default function IngestPage() {
  const router = useRouter();
  const [file, setFile] = useState<File | null>(null);
  const [options, setOptions] = useState<CleanupOptions>(DEFAULT_OPTIONS);
  const [processing, setProcessing] = useState(false);
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [error, setError] = useState<string | null>(null);

  const handleProcess = async () => {
    if (!file) return;
    setProcessing(true);
    setError(null);
    setChapters([]);
    try {
      const result = await api.ingest.clean(file, options);
      setChapters(result.chapters);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Processing failed");
    } finally {
      setProcessing(false);
    }
  };

  const handleContinue = () => {
    router.push("/editor");
  };

  return (
    <div className="mx-auto max-w-3xl px-6 py-8">
      <div className="mb-8">
        <h1 className="text-2xl font-bold tracking-tight text-zinc-100">
          Ingest & Cleanup
        </h1>
        <p className="mt-1.5 text-sm text-zinc-500">
          Upload your manuscript and configure how the text should be cleaned up
          for narration.
        </p>
      </div>

      <div className="space-y-8">
        {/* Upload zone */}
        <section>
          <h2 className="mb-3 text-xs font-semibold uppercase tracking-widest text-zinc-600">
            Manuscript
          </h2>
          <ManuscriptUpload
            onFileSelected={setFile}
            selectedFile={file}
            onClear={() => { setFile(null); setChapters([]); }}
          />
        </section>

        {/* Cleanup options */}
        {file && (
          <section>
            <h2 className="mb-3 text-xs font-semibold uppercase tracking-widest text-zinc-600">
              Cleanup Options
            </h2>
            <CleanupWizard options={options} onChange={setOptions} />
          </section>
        )}

        {/* Error */}
        {error && (
          <div className="rounded-xl border border-red-500/20 bg-red-500/5 px-4 py-3 text-sm text-red-400">
            {error}
          </div>
        )}

        {/* Process button */}
        {file && (
          <Button
            onClick={handleProcess}
            disabled={processing}
            size="lg"
            className="w-full bg-indigo-600 text-white hover:bg-indigo-500"
          >
            {processing ? (
              <>
                <Loader className="mr-2 h-4 w-4 animate-spin" />
                Processing Manuscript...
              </>
            ) : (
              "Process Manuscript"
            )}
          </Button>
        )}

        {/* Chapter preview */}
        {chapters.length > 0 && (
          <section>
            <h2 className="mb-3 text-xs font-semibold uppercase tracking-widest text-zinc-600">
              Detected Chapters
            </h2>
            <ChapterPreview chapters={chapters} />

            <div className="mt-4 flex justify-end">
              <Button
                onClick={handleContinue}
                className="gap-2 bg-indigo-600 text-white hover:bg-indigo-500"
              >
                Continue to Script Editor
                <ArrowRight className="h-4 w-4" />
              </Button>
            </div>
          </section>
        )}
      </div>
    </div>
  );
}
