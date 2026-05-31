"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Upload, Edit3, AudioLines, Download, RotateCcw } from "lucide-react";
import { useProjectStore } from "@/lib/store";
import type { ProjectSummary } from "@/lib/types";

/** Decide where "Resume" should take the user, based on chapter progress. */
function resume(p: ProjectSummary): { href: string; label: string } {
  const s = p.chapters_by_status ?? {};
  if ((p.active_jobs?.length ?? 0) > 0) return { href: "/generate", label: "View generation in progress" };
  if (p.chapter_count > 0 && (s.done ?? 0) === p.chapter_count) return { href: "/export", label: "Export your audiobook" };
  if ((s.approved ?? 0) > 0 || (s.generating ?? 0) > 0) return { href: "/generate", label: "Continue to Generate" };
  if ((s.pending ?? 0) > 0) return { href: "/editor", label: "Continue editing scripts" };
  return { href: "/ingest", label: "Continue" };
}

const STAT_META: { key: string; label: string; color: string }[] = [
  { key: "pending",    label: "Pending",    color: "var(--n-ts)" },
  { key: "approved",   label: "Approved",   color: "var(--n-primary-2)" },
  { key: "generating", label: "Generating", color: "var(--n-warning)" },
  { key: "done",       label: "Done",       color: "var(--n-accent)" },
  { key: "failed",     label: "Failed",     color: "var(--n-danger)" },
];

const PIPELINE = [
  { href: "/ingest",   label: "Ingest & Cleanup", icon: Upload },
  { href: "/editor",   label: "Script Editor",    icon: Edit3 },
  { href: "/generate", label: "Generate",         icon: AudioLines },
  { href: "/export",   label: "Export",           icon: Download },
];

export function DashboardActive() {
  const router = useRouter();
  const { project, chapters } = useProjectStore();
  if (!project) return null;

  const r = resume(project);
  const status = project.chapters_by_status ?? {};
  const totalMinutes = chapters.reduce((sum, c) => sum + (c.estimatedMinutes ?? 0), 0);
  const durationLabel =
    totalMinutes < 60
      ? `~${Math.round(totalMinutes)} min`
      : `~${Math.floor(totalMinutes / 60)}h ${Math.round(totalMinutes % 60)}m`;

  return (
    <div style={{ padding: "48px 64px", maxWidth: 1080, margin: "0 auto" }}>
      {/* Project header */}
      <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: 16, marginBottom: 28 }}>
        <div>
          <div style={{ fontSize: 12, color: "var(--n-tm)", textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: 8 }}>
            Current Project
          </div>
          <h1 style={{ fontSize: 30, fontWeight: 600, letterSpacing: "-0.02em", margin: 0 }}>
            {project.title || "Untitled project"}
          </h1>
          <p style={{ color: "var(--n-ts)", fontSize: 14, margin: "8px 0 0" }}>
            {project.chapter_count} chapters · {durationLabel} estimated audio
            {project.source_file ? <> · <span style={{ fontFamily: "var(--font-geist-mono), monospace" }}>{project.source_file}</span></> : null}
          </p>
        </div>
        <button className="n-btn n-btn-primary" style={{ height: 42, padding: "0 18px", fontSize: 14, whiteSpace: "nowrap" }}
          onClick={() => router.push(r.href)}>
          {r.label} <ArrowRight size={15} />
        </button>
      </div>

      {/* Status stats */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(5, 1fr)", gap: 12, marginBottom: 32 }}>
        {STAT_META.map((m) => (
          <div key={m.key} className="n-card" style={{ padding: "16px 18px" }}>
            <div style={{ fontSize: 26, fontWeight: 600, color: m.color, fontFamily: "var(--font-geist-mono), monospace" }}>
              {status[m.key] ?? 0}
            </div>
            <div style={{ fontSize: 12, color: "var(--n-ts)", marginTop: 4 }}>{m.label}</div>
          </div>
        ))}
      </div>

      {/* Pipeline quick-nav */}
      <div style={{ fontSize: 13, fontWeight: 600, color: "var(--n-ts)", letterSpacing: "0.04em", textTransform: "uppercase", marginBottom: 14 }}>
        Pipeline
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 12, marginBottom: 28 }}>
        {PIPELINE.map((step) => {
          const Icon = step.icon;
          return (
            <Link key={step.href} href={step.href} style={{ textDecoration: "none" }}>
              <div className="n-card" style={{ padding: 18, display: "flex", alignItems: "center", gap: 12, cursor: "pointer" }}>
                <div style={{ width: 32, height: 32, borderRadius: 8, background: "var(--n-primary-glow)", color: "var(--n-primary-2)", display: "grid", placeItems: "center" }}>
                  <Icon size={16} />
                </div>
                <span style={{ fontSize: 14, color: "var(--n-tp)" }}>{step.label}</span>
              </div>
            </Link>
          );
        })}
      </div>

      {/* New project escape hatch */}
      <Link href="/ingest" style={{ textDecoration: "none" }}>
        <button className="n-btn n-btn-ghost" style={{ fontSize: 13 }}>
          <RotateCcw size={14} /> Start a different project
        </button>
      </Link>
    </div>
  );
}
