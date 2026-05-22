"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, BookOpen } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ChapterList } from "@/components/editor/ChapterList";
import { ScriptEditor } from "@/components/editor/ScriptEditor";
import { api } from "@/lib/api";
import type { Chapter } from "@/lib/types";

export default function EditorPage() {
  const router = useRouter();
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.chapters
      .list()
      .then((data) => {
        setChapters(data);
        if (data.length > 0) setSelectedId(data[0].id);
      })
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : "Failed to load chapters")
      )
      .finally(() => setLoading(false));
  }, []);

  const handleSave = async (id: string, text: string) => {
    const updated = await api.chapters.update(id, text);
    setChapters((prev) => prev.map((c) => (c.id === id ? updated : c)));
  };

  const selectedChapter = chapters.find((c) => c.id === selectedId);

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="text-center">
          <BookOpen className="mx-auto mb-3 h-8 w-8 animate-pulse text-zinc-700" />
          <p className="text-sm text-zinc-500">Loading chapters...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="max-w-sm rounded-xl border border-red-500/20 bg-red-500/5 p-6 text-center">
          <p className="mb-2 text-sm font-semibold text-red-400">
            Could not load chapters
          </p>
          <p className="text-xs text-zinc-500">{error}</p>
          <p className="mt-3 text-xs text-zinc-600">
            Make sure you&apos;ve processed a manuscript in the Ingest stage first.
          </p>
        </div>
      </div>
    );
  }

  if (chapters.length === 0) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="max-w-sm text-center">
          <BookOpen className="mx-auto mb-4 h-10 w-10 text-zinc-700" />
          <h2 className="mb-2 text-base font-semibold text-zinc-300">
            No chapters yet
          </h2>
          <p className="mb-6 text-sm text-zinc-500">
            Process a manuscript in the Ingest stage to generate chapter scripts.
          </p>
          <Button
            onClick={() => router.push("/ingest")}
            className="bg-indigo-600 text-white hover:bg-indigo-500"
          >
            Go to Ingest
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-full flex-col">
      {/* Action bar */}
      <div className="flex shrink-0 items-center justify-between border-b border-white/[0.06] px-6 py-3">
        <div>
          <h1 className="text-sm font-semibold text-zinc-200">Script Editor</h1>
          <p className="text-xs text-zinc-600">
            {chapters.length} chapters &middot; Review and edit before generating
          </p>
        </div>
        <Button
          onClick={() => router.push("/generate")}
          className="gap-2 bg-indigo-600 text-white hover:bg-indigo-500"
        >
          Continue to Generate
          <ArrowRight className="h-4 w-4" />
        </Button>
      </div>

      {/* Split pane */}
      <div className="flex min-h-0 flex-1">
        {/* Sidebar */}
        <div className="w-64 shrink-0 border-r border-white/[0.06] p-4">
          <ChapterList
            chapters={chapters}
            selectedId={selectedId}
            onSelect={setSelectedId}
          />
        </div>

        {/* Editor */}
        <div className="flex-1 p-6">
          {selectedChapter ? (
            <ScriptEditor chapter={selectedChapter} onSave={handleSave} />
          ) : (
            <div className="flex h-full items-center justify-center text-sm text-zinc-600">
              Select a chapter to edit
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
