"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowRight, Languages, Check, X, Minus, AlertCircle, Clock, XCircle } from "lucide-react";
import { api } from "@/lib/api";
import type { Chapter, TranslateJobStatus, TranslationLanguage } from "@/lib/types";

const POLL_MS = 2000;

// ── Status badge sub-component ───────────────────────────────────────────────

type ChapterTranslateState =
  | "waiting"
  | "translating"
  | "done"
  | "failed"
  | "skipped";

function resolveChapterState(
  chapter: Chapter,
  job: TranslateJobStatus | null
): ChapterTranslateState {
  if (chapter.translation_status === "done" || chapter.translation_status === "edited") return "done";
  if (chapter.translation_status === "skipped") return "skipped";
  if (job && (job.status === "queued" || job.status === "running")) {
    if (job.current_chapter === chapter.id) return "translating";
  }
  return "waiting";
}

function TranslateStatusBadge({ state }: { state: ChapterTranslateState }) {
  if (state === "done") {
    return (
      <span
        style={{
          display: "inline-flex", alignItems: "center", gap: 5,
          fontSize: 11, fontWeight: 600, color: "var(--n-accent)",
          background: "rgba(16,185,129,0.1)", borderRadius: 4,
          padding: "2px 8px",
        }}
      >
        <Check size={11} />
        Done
      </span>
    );
  }

  if (state === "failed") {
    return (
      <span
        style={{
          display: "inline-flex", alignItems: "center", gap: 5,
          fontSize: 11, fontWeight: 600, color: "var(--n-danger)",
          background: "rgba(239,68,68,0.1)", borderRadius: 4,
          padding: "2px 8px",
        }}
      >
        <X size={11} />
        Failed
      </span>
    );
  }

  if (state === "skipped") {
    return (
      <span
        style={{
          display: "inline-flex", alignItems: "center", gap: 5,
          fontSize: 11, fontWeight: 600, color: "var(--n-ts)",
          background: "rgba(255,255,255,0.06)", borderRadius: 4,
          padding: "2px 8px",
        }}
      >
        <Minus size={11} />
        Skipped
      </span>
    );
  }

  if (state === "translating") {
    return (
      <span
        style={{
          display: "inline-flex", alignItems: "center", gap: 5,
          fontSize: 11, fontWeight: 600, color: "var(--n-primary-2)",
          background: "var(--n-primary-glow)", borderRadius: 4,
          padding: "2px 8px",
        }}
      >
        <span
          style={{
            width: 7, height: 7, borderRadius: "50%",
            background: "var(--n-primary)",
            animation: "n-pulse 1s ease-in-out infinite",
            display: "inline-block",
          }}
        />
        Translating…
      </span>
    );
  }

  // waiting
  return (
    <span
      style={{
        display: "inline-flex", alignItems: "center", gap: 5,
        fontSize: 11, fontWeight: 600, color: "var(--n-tm)",
        background: "rgba(255,255,255,0.04)", borderRadius: 4,
        padding: "2px 8px",
      }}
    >
      <span
        style={{
          width: 7, height: 7, borderRadius: "50%",
          background: "rgba(255,255,255,0.2)",
          display: "inline-block",
        }}
      />
      Waiting
    </span>
  );
}

// ── Main page ─────────────────────────────────────────────────────────────────

export default function TranslatePage() {
  const router = useRouter();

  const [chapters, setChapters]         = useState<Chapter[]>([]);
  const [languages, setLanguages]       = useState<TranslationLanguage[]>([]);
  const [sourceLang, setSourceLang]     = useState("en");
  const [targetLang, setTargetLang]     = useState("es");
  const [job, setJob]                   = useState<TranslateJobStatus | null>(null);
  const [loading, setLoading]           = useState(true);
  const [error, setError]               = useState<string | null>(null);
  const [skipping, setSkipping]         = useState(false);
  const [cancelling, setCancelling]     = useState(false);
  const [jobStartedAt, setJobStartedAt] = useState<number | null>(null);
  const [, tickFn]                      = useState(0);

  const pollRef  = useRef<ReturnType<typeof setInterval> | null>(null);
  const jobIdRef = useRef<string | null>(null);

  // Load chapters + languages on mount
  useEffect(() => {
    Promise.all([api.chapters.list(), api.translate.languages()])
      .then(([ch, langs]) => {
        setChapters(ch);
        setLanguages(langs);
      })
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : "Failed to load data")
      )
      .finally(() => setLoading(false));
  }, []);

  // Stop polling on unmount
  useEffect(() => {
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, []);

  const stopPolling = useCallback(() => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }, []);

  // Tick every second while translating (for elapsed + ETA display)
  const isRunning = job !== null && (job.status === "queued" || job.status === "running");
  useEffect(() => {
    if (!isRunning) return;
    const id = setInterval(() => tickFn((n) => n + 1), 1000);
    return () => clearInterval(id);
  }, [isRunning]);

  const elapsedS   = jobStartedAt ? Math.floor((Date.now() - jobStartedAt) / 1000) : 0;
  const fmtTime    = (s: number) => s < 60 ? `${s}s` : `${Math.floor(s / 60)}m ${s % 60}s`;
  const fmtTimeMin = (s: number) => s < 60 ? `<1 min` : `~${Math.round(s / 60)} min`;

  const avgSPerChapter = (job && job.completed_chapters > 0 && elapsedS > 0)
    ? elapsedS / job.completed_chapters
    : null;
  const remainingChapters = job ? job.total_chapters - job.completed_chapters : 0;
  const etaS = (avgSPerChapter && remainingChapters > 0)
    ? Math.round(avgSPerChapter * remainingChapters)
    : null;

  const pct = (job && job.total_chapters > 0)
    ? Math.round((job.completed_chapters / job.total_chapters) * 100)
    : 0;

  const refreshChapters = useCallback(() => {
    api.chapters.list().then(setChapters).catch(() => {});
  }, []);

  const startPolling = useCallback(
    (jobId: string) => {
      jobIdRef.current = jobId;
      pollRef.current = setInterval(async () => {
        try {
          const status = await api.translate.status(jobId);
          setJob(status);
          refreshChapters();
          if (
            status.status === "done" ||
            status.status === "failed" ||
            status.status === "cancelled"
          ) {
            stopPolling();
            if (status.errors.length > 0) {
              setError(`Translation failed: ${status.errors[0]}`);
            }
          }
        } catch {
          stopPolling();
        }
      }, POLL_MS);
    },
    [refreshChapters, stopPolling]
  );

  const handleTranslate = async () => {
    setError(null);
    stopPolling();
    setJobStartedAt(Date.now());
    try {
      const status = await api.translate.start({ source_lang: sourceLang, target_lang: targetLang });
      setJob(status);
      startPolling(status.job_id);
    } catch (e) {
      setJobStartedAt(null);
      setError(e instanceof Error ? e.message : "Failed to start translation");
    }
  };

  const handleCancel = async () => {
    if (!jobIdRef.current) return;
    setCancelling(true);
    try {
      await api.translate.cancel(jobIdRef.current);
      stopPolling();
      setJob((prev) => prev ? { ...prev, status: "cancelled" } : prev);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Cancel failed");
    } finally {
      setCancelling(false);
    }
  };

  const handleSkip = async () => {
    setSkipping(true);
    try {
      await api.translate.skip();
      router.push("/editor");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to skip translation");
      setSkipping(false);
    }
  };

  const doneCount = chapters.filter(
    (c) => c.translation_status === "done" || c.translation_status === "edited"
  ).length;
  const canContinue = doneCount > 0;

  const targetLanguages = languages.filter((l) => l.iso !== sourceLang);

  // ── Empty state ──────────────────────────────────────────────────────────────
  if (!loading && chapters.length === 0) {
    return (
      <div
        style={{
          display: "flex", flexDirection: "column", alignItems: "center",
          justifyContent: "center", height: "100%", gap: 16, padding: 32,
        }}
      >
        <Languages size={40} style={{ color: "var(--n-tm)" }} />
        <h2 style={{ fontSize: 16, fontWeight: 600, color: "var(--n-ts)", margin: 0 }}>
          No chapters yet
        </h2>
        <p style={{ fontSize: 13, color: "var(--n-tm)", margin: 0, textAlign: "center" }}>
          Ingest a manuscript first before translating.
        </p>
        <Link
          href="/ingest"
          style={{
            padding: "8px 18px", borderRadius: 7, fontSize: 13, fontWeight: 600,
            background: "var(--n-primary)", color: "white", textDecoration: "none",
          }}
        >
          Go to Ingest
        </Link>
      </div>
    );
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>

      {/* ── Header ── */}
      <div
        style={{
          display: "flex", alignItems: "center", justifyContent: "space-between",
          padding: "16px 24px",
          borderBottom: "1px solid var(--n-border)",
          flexShrink: 0,
        }}
      >
        <div>
          <h1 style={{ fontSize: 15, fontWeight: 600, margin: 0, color: "var(--n-tp)" }}>
            Translate Manuscript
          </h1>
          <p style={{ fontSize: 12, color: "var(--n-ts)", margin: "2px 0 0" }}>
            {chapters.length} chapter{chapters.length !== 1 ? "s" : ""}
          </p>
        </div>
        <button
          className="n-btn n-btn-ghost"
          onClick={handleSkip}
          disabled={skipping}
          style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 13 }}
        >
          Skip Translation
          <ArrowRight size={14} />
        </button>
      </div>

      {/* ── Error banner ── */}
      {error && (
        <div
          style={{
            margin: "12px 24px 0",
            padding: "10px 14px",
            borderRadius: 8,
            border: "1px solid rgba(239,68,68,0.3)",
            background: "rgba(239,68,68,0.08)",
            color: "var(--n-danger)",
            fontSize: 13,
            display: "flex", alignItems: "center", gap: 8,
            flexShrink: 0,
          }}
        >
          <AlertCircle size={15} />
          {error}
        </div>
      )}

      {/* ── Body ── */}
      <div style={{ display: "flex", flex: 1, minHeight: 0 }}>

        {/* ── Left sidebar — language selector ── */}
        <aside
          style={{
            width: 280, minWidth: 280,
            borderRight: "1px solid var(--n-border)",
            padding: "20px 16px",
            display: "flex", flexDirection: "column", gap: 20,
            overflowY: "auto",
          }}
        >
          {/* Source language */}
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            <label style={{ fontSize: 11, fontWeight: 600, color: "var(--n-ts)", letterSpacing: "0.05em", textTransform: "uppercase" }}>
              Source Language
            </label>
            <select
              className="n-input"
              value={sourceLang}
              onChange={(e) => setSourceLang(e.target.value)}
              disabled={isRunning || loading}
              style={{ width: "100%", cursor: "pointer" }}
            >
              {languages.map((l) => (
                <option key={l.iso} value={l.iso}>{l.name}</option>
              ))}
            </select>
          </div>

          {/* Target language */}
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            <label style={{ fontSize: 11, fontWeight: 600, color: "var(--n-ts)", letterSpacing: "0.05em", textTransform: "uppercase" }}>
              Target Language
            </label>
            <select
              className="n-input"
              value={targetLang}
              onChange={(e) => setTargetLang(e.target.value)}
              disabled={isRunning || loading}
              style={{ width: "100%", cursor: "pointer" }}
            >
              {targetLanguages.map((l) => (
                <option key={l.iso} value={l.iso}>{l.name}</option>
              ))}
            </select>
          </div>

          {/* Translate button */}
          <button
            className="n-btn n-btn-primary"
            onClick={handleTranslate}
            disabled={isRunning || loading || targetLanguages.length === 0}
            style={{ width: "100%", justifyContent: "center" }}
          >
            {isRunning ? "Translating…" : "Translate All Chapters"}
          </button>

          {/* Cancel button while running */}
          {isRunning && (
            <button
              className="n-btn n-btn-ghost"
              onClick={handleCancel}
              disabled={cancelling}
              style={{ width: "100%", justifyContent: "center", fontSize: 12, color: "var(--n-danger)", gap: 5 }}
            >
              <XCircle size={13} />
              {cancelling ? "Cancelling…" : "Cancel Translation"}
            </button>
          )}

          {/* Rich progress block while running */}
          {isRunning && job && (
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>

              {/* Progress bar */}
              <div style={{ height: 6, borderRadius: 999, background: "rgba(255,255,255,0.07)", overflow: "hidden" }}>
                <div style={{
                  height: "100%",
                  width: `${pct}%`,
                  background: "linear-gradient(90deg, var(--n-primary), var(--n-primary-2))",
                  borderRadius: 999,
                  transition: "width 600ms ease",
                }} />
              </div>

              {/* Chapter count + percent */}
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
                <span style={{ fontSize: 13, fontWeight: 600, color: "var(--n-tp)" }}>
                  {job.completed_chapters} / {job.total_chapters} chapters
                </span>
                <span style={{ fontSize: 12, color: "var(--n-ts)", fontWeight: 500 }}>
                  {pct}%
                </span>
              </div>

              {/* Elapsed + ETA */}
              <div style={{
                display: "flex", alignItems: "center", gap: 6,
                fontSize: 12, color: "var(--n-ts)",
              }}>
                <Clock size={12} style={{ flexShrink: 0 }} />
                <span>
                  {fmtTime(elapsedS)} elapsed
                  {etaS !== null && (
                    <span style={{ color: "var(--n-tm)" }}>
                      {" "}· {fmtTimeMin(etaS)} left
                    </span>
                  )}
                </span>
              </div>

              {/* Per-chapter rate once we have data */}
              {avgSPerChapter && (
                <div style={{ fontSize: 11, color: "var(--n-tm)" }}>
                  ~{fmtTime(Math.round(avgSPerChapter))} per chapter
                </div>
              )}

              {/* Model loading notice — no chapters done yet after 15s */}
              {elapsedS >= 15 && job.completed_chapters === 0 && (
                <div style={{
                  padding: "9px 11px", borderRadius: 7,
                  background: "rgba(99,102,241,0.07)",
                  border: "1px solid rgba(99,102,241,0.18)",
                  fontSize: 11, color: "var(--n-ts)", lineHeight: 1.55,
                }}>
                  {elapsedS < 90
                    ? "Loading translation model… this takes ~60s on first run."
                    : "Still loading or processing first chapter. Long chapters can take 1–3 min each."}
                </div>
              )}
            </div>
          )}

          {/* Done summary */}
          {job?.status === "done" && (
            <div style={{
              padding: "10px 12px", borderRadius: 7,
              background: "rgba(16,185,129,0.08)",
              border: "1px solid rgba(16,185,129,0.2)",
              fontSize: 12, color: "var(--n-accent)", lineHeight: 1.55,
            }}>
              <Check size={13} style={{ display: "inline", marginRight: 5 }} />
              {job.completed_chapters} chapters translated in {fmtTime(elapsedS)}.
            </div>
          )}

          {/* Cancelled notice */}
          {job?.status === "cancelled" && (
            <div style={{
              padding: "9px 11px", borderRadius: 7,
              background: "rgba(255,255,255,0.04)",
              border: "1px solid var(--n-border)",
              fontSize: 11, color: "var(--n-ts)",
            }}>
              Translation cancelled. {job.completed_chapters} of {job.total_chapters} chapters were completed.
            </div>
          )}

          <p style={{ fontSize: 11, color: "var(--n-tm)", margin: 0, lineHeight: 1.6 }}>
            Powered by NLLB-200 · runs fully local.{" "}
            <span style={{ color: "rgba(255,255,255,0.25)" }}>
              Expect ~15–40s/chapter on MPS, ~1–3 min on CPU.
            </span>
          </p>
        </aside>

        {/* ── Chapter list ── */}
        <main style={{ flex: 1, overflowY: "auto", padding: "16px 24px" }}>
          {loading ? (
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {[1, 2, 3, 4, 5].map((i) => (
                <div key={i} className="n-skel" style={{ height: 44, borderRadius: 8 }} />
              ))}
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              {chapters.map((chapter) => {
                const state = resolveChapterState(chapter, job);
                const active = state === "translating";
                return (
                  <div
                    key={chapter.id}
                    style={{
                      display: "flex", alignItems: "center",
                      justifyContent: "space-between",
                      padding: "10px 14px",
                      borderRadius: 8,
                      background: active ? "rgba(99,102,241,0.07)" : "var(--n-surface)",
                      border: active ? "1px solid rgba(99,102,241,0.22)" : "1px solid var(--n-border)",
                      transition: "background 300ms, border-color 300ms",
                    }}
                  >
                    <div style={{ display: "flex", alignItems: "center", gap: 10, minWidth: 0 }}>
                      <span
                        style={{
                          width: 22, height: 22, borderRadius: 5,
                          background: active ? "rgba(99,102,241,0.18)" : "#222229",
                          color: active ? "var(--n-primary-2)" : "var(--n-tm)",
                          display: "grid", placeItems: "center",
                          fontSize: 10, fontWeight: 600,
                          fontFamily: "var(--font-geist-mono, monospace)",
                          flexShrink: 0,
                          transition: "background 300ms, color 300ms",
                        }}
                      >
                        {chapter.index + 1}
                      </span>
                      <div style={{ minWidth: 0 }}>
                        <div style={{
                          fontSize: 13, fontWeight: 500,
                          color: active ? "var(--n-tp)" : "var(--n-tp)",
                          overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap",
                        }}>
                          {chapter.title}
                        </div>
                        <div style={{ fontSize: 11, color: "var(--n-tm)", marginTop: 1 }}>
                          {chapter.wordCount.toLocaleString()} words
                        </div>
                      </div>
                    </div>

                    <div style={{ display: "flex", alignItems: "center", gap: 10, flexShrink: 0 }}>
                      {/* Scanning bar for active chapter */}
                      {active && (
                        <div style={{ width: 64, height: 3, borderRadius: 2, background: "rgba(255,255,255,0.08)", overflow: "hidden" }}>
                          <div style={{
                            height: "100%", width: "45%",
                            background: "var(--n-primary)",
                            borderRadius: 2,
                            animation: "translate-scan 1.4s ease-in-out infinite",
                          }} />
                        </div>
                      )}
                      <TranslateStatusBadge state={state} />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </main>
      </div>

      {/* ── Bottom action bar ── */}
      <div
        style={{
          display: "flex", alignItems: "center", justifyContent: "space-between",
          padding: "12px 24px",
          borderTop: "1px solid var(--n-border)",
          flexShrink: 0,
          background: "var(--n-surface)",
        }}
      >
        <p style={{ fontSize: 13, color: "var(--n-ts)", margin: 0 }}>
          {doneCount} / {chapters.length} chapter{chapters.length !== 1 ? "s" : ""} translated
        </p>
        <button
          className="n-btn n-btn-primary"
          disabled={!canContinue}
          onClick={() => router.push("/editor")}
          style={{ display: "flex", alignItems: "center", gap: 6 }}
        >
          Continue to Script Editor
          <ArrowRight size={14} />
        </button>
      </div>

      {/* Inline keyframe for the scanning bar animation */}
      <style>{`
        @keyframes translate-scan {
          0%   { transform: translateX(-200%); }
          100% { transform: translateX(500%); }
        }
      `}</style>
    </div>
  );
}
