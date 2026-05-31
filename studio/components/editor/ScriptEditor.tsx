"use client";

import { useState, useEffect, useCallback } from "react";
import { Check, CheckCircle2, Clock, RefreshCw } from "lucide-react";
import { Textarea } from "@/components/ui/textarea";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { cn } from "@/lib/utils";
import type { Chapter } from "@/lib/types";

type EditorTab = "original" | "translated";

interface ScriptEditorProps {
  chapter: Chapter;
  onSave:    (id: string, text: string) => Promise<void>;
  onApprove: (id: string) => Promise<void>;
}

function estimateDuration(wordCount: number): string {
  const mins = wordCount / 150;
  if (mins < 1) return `<1 min`;
  const h = Math.floor(mins / 60);
  const m = Math.round(mins % 60);
  if (h === 0) return `~${m} min`;
  return `~${h}h ${m}m`;
}

export function ScriptEditor({ chapter, onSave, onApprove }: ScriptEditorProps) {
  const hasTranslation = Boolean(chapter.translated_text);
  const [activeTab, setActiveTab]   = useState<EditorTab>(hasTranslation ? "translated" : "original");
  const [text, setText]             = useState(chapter.text);
  const [dirty, setDirty]           = useState(false);
  const [saving, setSaving]         = useState(false);
  const [approving, setApproving]   = useState(false);
  const [savedAt, setSavedAt]       = useState<Date | null>(null);

  useEffect(() => {
    setText(chapter.text);
    setDirty(false);
    setSavedAt(null);
    // When chapter switches, default to translated tab if available
    setActiveTab(chapter.translated_text ? "translated" : "original");
  }, [chapter.id, chapter.text, chapter.translated_text]);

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

  const handleApprove = async () => {
    if (dirty) await handleSave();
    setApproving(true);
    try {
      await onApprove(chapter.id);
    } finally {
      setApproving(false);
    }
  };

  const wordCount = text.trim().split(/\s+/).filter(Boolean).length;
  const isApproved = chapter.status === "approved" || chapter.status === "done";

  const translationLangLabel = chapter.target_language
    ? chapter.target_language.toUpperCase()
    : "Translated";

  return (
    <div className="flex h-full flex-col gap-3">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-3">
          <h2 className="text-sm font-semibold text-zinc-200">{chapter.title}</h2>
          <StatusBadge status={chapter.status} />
          {dirty && (
            <span className="rounded-full bg-amber-500/15 px-2 py-0.5 text-[11px] font-medium text-amber-400">
              Unsaved
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          {/* Stats */}
          <span className="flex items-center gap-1 text-xs tabular-nums text-zinc-600">
            <Clock className="h-3 w-3" />
            {estimateDuration(wordCount)}
          </span>
          <span className="text-xs tabular-nums text-zinc-600">
            {wordCount.toLocaleString()} words
          </span>

          {savedAt && !dirty && (
            <span className="flex items-center gap-1 text-xs text-emerald-500">
              <Check className="h-3.5 w-3.5" />
              Saved
            </span>
          )}

          {activeTab === "original" && (
            <>
              <Button
                size="sm"
                onClick={handleSave}
                disabled={!dirty || saving}
                className={cn(
                  "h-7 gap-1.5 px-3 text-xs",
                  dirty
                    ? "bg-zinc-700 text-zinc-200 hover:bg-zinc-600"
                    : "bg-zinc-800 text-zinc-600 cursor-not-allowed"
                )}
              >
                {saving && <RefreshCw className="h-3 w-3 animate-spin" />}
                Save
              </Button>

              <Button
                size="sm"
                onClick={handleApprove}
                disabled={approving || isApproved}
                className={cn(
                  "h-7 gap-1.5 px-3 text-xs",
                  isApproved
                    ? "bg-emerald-500/10 text-emerald-400 cursor-default"
                    : "bg-indigo-600 text-white hover:bg-indigo-500"
                )}
              >
                {approving ? (
                  <RefreshCw className="h-3 w-3 animate-spin" />
                ) : (
                  <CheckCircle2 className="h-3.5 w-3.5" />
                )}
                {isApproved ? "Approved" : "Approve"}
              </Button>
            </>
          )}
        </div>
      </div>

      {/* Translation tab toggle — only when translated_text exists */}
      {hasTranslation && (
        <div className="flex items-center gap-1 rounded-lg border border-white/[0.06] bg-[#0d0d10] p-1 w-fit">
          <button
            onClick={() => setActiveTab("original")}
            className={cn(
              "h-7 rounded-md px-3 text-xs font-medium transition-colors",
              activeTab === "original"
                ? "bg-zinc-700 text-zinc-100"
                : "text-zinc-500 hover:text-zinc-300"
            )}
          >
            Original {chapter.source_language ? chapter.source_language.toUpperCase() : "EN"}
          </button>
          <button
            onClick={() => setActiveTab("translated")}
            className={cn(
              "h-7 rounded-md px-3 text-xs font-medium transition-colors",
              activeTab === "translated"
                ? "bg-zinc-700 text-zinc-100"
                : "text-zinc-500 hover:text-zinc-300"
            )}
          >
            {translationLangLabel} ✎
          </button>
        </div>
      )}

      {/* Warnings */}
      {chapter.warnings.length > 0 && (
        <div className="rounded-lg border border-amber-500/20 bg-amber-500/5 px-3 py-2 text-xs text-amber-400">
          {chapter.warnings.map((w, i) => <div key={i}>⚠ {w}</div>)}
        </div>
      )}

      {/* Editor — original tab (editable) */}
      {activeTab === "original" && (
        <Textarea
          value={text}
          onChange={handleChange}
          className={cn(
            "flex-1 resize-none rounded-xl border bg-[#0d0d10] font-mono text-sm leading-relaxed text-zinc-200 placeholder-zinc-700 transition-colors focus-visible:ring-1",
            dirty
              ? "border-amber-500/30 focus-visible:ring-amber-500/50"
              : "border-white/[0.06] focus-visible:ring-indigo-500/50"
          )}
          placeholder="Script text will appear here after ingestion…"
        />
      )}

      {/* Translated tab — read-only with note */}
      {activeTab === "translated" && hasTranslation && (
        <div className="flex flex-1 flex-col gap-2">
          <div className="rounded-lg border border-indigo-500/20 bg-indigo-500/5 px-3 py-2 text-xs text-indigo-400">
            Translated text is read-only. Full editing support coming in a future version.
          </div>
          <Textarea
            value={chapter.translated_text ?? ""}
            readOnly
            className="flex-1 resize-none rounded-xl border border-white/[0.06] bg-[#0d0d10] font-mono text-sm leading-relaxed text-zinc-300 placeholder-zinc-700 focus-visible:ring-1 focus-visible:ring-indigo-500/30 cursor-default"
          />
        </div>
      )}
    </div>
  );
}
