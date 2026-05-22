"use client";

import { useState, useEffect, useCallback } from "react";
import { Check, RefreshCw } from "lucide-react";
import { Textarea } from "@/components/ui/textarea";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { Chapter } from "@/lib/types";

interface ScriptEditorProps {
  chapter: Chapter;
  onSave: (id: string, text: string) => Promise<void>;
}

export function ScriptEditor({ chapter, onSave }: ScriptEditorProps) {
  const [text, setText] = useState(chapter.text);
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [savedAt, setSavedAt] = useState<Date | null>(null);

  useEffect(() => {
    setText(chapter.text);
    setDirty(false);
    setSavedAt(null);
  }, [chapter.id, chapter.text]);

  const handleChange = useCallback((e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setText(e.target.value);
    setDirty(true);
  }, []);

  const handleSave = async () => {
    setSaving(true);
    try {
      await onSave(chapter.id, text);
      setDirty(false);
      setSavedAt(new Date());
    } finally {
      setSaving(false);
    }
  };

  const wordCount = text.trim().split(/\s+/).filter(Boolean).length;

  return (
    <div className="flex h-full flex-col gap-3">
      {/* Toolbar */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <h2 className="text-sm font-semibold text-zinc-200">{chapter.title}</h2>
          {dirty && (
            <span className="rounded-full bg-amber-500/15 px-2 py-0.5 text-[11px] font-medium text-amber-400">
              Unsaved changes
            </span>
          )}
        </div>
        <div className="flex items-center gap-3">
          <span className="text-xs tabular-nums text-zinc-600">
            {wordCount.toLocaleString()} words
          </span>
          {savedAt && !dirty && (
            <span className="flex items-center gap-1 text-xs text-emerald-500">
              <Check className="h-3.5 w-3.5" />
              Saved
            </span>
          )}
          <Button
            size="sm"
            onClick={handleSave}
            disabled={!dirty || saving}
            className={cn(
              "h-7 gap-1.5 px-3 text-xs",
              dirty
                ? "bg-indigo-600 text-white hover:bg-indigo-500"
                : "bg-zinc-800 text-zinc-500"
            )}
          >
            {saving && <RefreshCw className="h-3 w-3 animate-spin" />}
            Save
          </Button>
        </div>
      </div>

      {/* Editor area */}
      <Textarea
        value={text}
        onChange={handleChange}
        className={cn(
          "flex-1 resize-none rounded-xl border bg-[#0d0d10] font-mono text-sm leading-relaxed text-zinc-200 placeholder-zinc-700 transition-colors focus-visible:ring-1",
          dirty
            ? "border-amber-500/30 focus-visible:ring-amber-500/50"
            : "border-white/[0.06] focus-visible:ring-indigo-500/50"
        )}
        placeholder="Script text will appear here after ingestion..."
      />
    </div>
  );
}
