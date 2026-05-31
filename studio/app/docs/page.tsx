"use client";

import Link from "next/link";
import { Upload, Edit3, AudioLines, Wrench, Download, Mic } from "lucide-react";

const STEPS = [
  { icon: Upload, title: "1 · Ingest & Cleanup", href: "/ingest",
    body: "Upload a .md, .txt, or .docx manuscript. Narrato detects chapters and rewrites the text for narration — expanding numbers and currency, speaking tables and lists as prose, and removing URLs. Preview each chapter, then Commit." },
  { icon: Edit3, title: "2 · Script Editor", href: "/editor",
    body: "Review each chapter, fix anything that should read differently, and Approve. Only approved chapters are generated, so you stay in control of quality." },
  { icon: Mic, title: "Voice Library", href: "/voices",
    body: "Add a reference voice — a clean 15–30 second sample is enough. Narrato clones its timbre. Your samples never leave your machine." },
  { icon: AudioLines, title: "3 · Generate", href: "/generate",
    body: "Pick a voice and settings, then generate. Watch per-chapter progress; listen as each chapter finishes. A fixed seed keeps the voice consistent across the whole book." },
  { icon: Wrench, title: "4 · Repair Studio", href: "/repair",
    body: "Every TTS engine mangles the occasional phrase. Regenerate a chapter, generate a one-off replacement clip, or auto-patch a single phrase without re-rendering the whole chapter." },
  { icon: Download, title: "5 · Export", href: "/export",
    body: "Export individual chapter files or a single merged audiobook, as WAV or MP3." },
];

export default function DocsPage() {
  return (
    <div style={{ padding: "48px 64px", maxWidth: 820, margin: "0 auto" }}>
      <h1 style={{ fontSize: 28, fontWeight: 600, letterSpacing: "-0.02em", margin: "0 0 8px" }}>
        How Narrato works
      </h1>
      <p style={{ color: "var(--n-ts)", fontSize: 15, margin: "0 0 32px", lineHeight: 1.6 }}>
        A manuscript becomes a finished audiobook in five reviewable stages. Everything
        runs locally — no accounts, no uploads, no per-character meter.
      </p>

      <div style={{ display: "flex", flexDirection: "column", gap: 12, marginBottom: 36 }}>
        {STEPS.map((s) => {
          const Icon = s.icon;
          return (
            <Link key={s.title} href={s.href} style={{ textDecoration: "none" }}>
              <div className="n-card" style={{ padding: 20, display: "flex", gap: 16, cursor: "pointer" }}>
                <div style={{ width: 38, height: 38, borderRadius: 9, background: "var(--n-primary-glow)", color: "var(--n-primary-2)", display: "grid", placeItems: "center", flexShrink: 0 }}>
                  <Icon size={18} />
                </div>
                <div>
                  <div style={{ fontSize: 15, fontWeight: 600, color: "var(--n-tp)", marginBottom: 5 }}>{s.title}</div>
                  <div style={{ fontSize: 14, color: "var(--n-ts)", lineHeight: 1.6 }}>{s.body}</div>
                </div>
              </div>
            </Link>
          );
        })}
      </div>

      <div style={{ fontSize: 13, fontWeight: 600, color: "var(--n-ts)", letterSpacing: "0.04em", textTransform: "uppercase", marginBottom: 12 }}>
        Batch generation from the command line
      </div>
      <p style={{ color: "var(--n-ts)", fontSize: 14, margin: "0 0 12px", lineHeight: 1.6 }}>
        For large books you can generate straight from the CLI, with <span style={{ fontFamily: "var(--font-geist-mono), monospace" }}>--resume</span> to
        pick up where a run left off:
      </p>
      <pre style={{
        background: "var(--n-surface)", border: "1px solid var(--n-border)", borderRadius: 8,
        padding: 16, fontSize: 12.5, color: "var(--n-tp)", overflowX: "auto",
        fontFamily: "var(--font-geist-mono), monospace", lineHeight: 1.7, margin: 0,
      }}>{`python generate_audiobook_cli.py \\
  --scripts-dir ./output/scripts/original \\
  --reference   ./voices/my_voice.mp3 \\
  --output-dir  ./output/audiobook \\
  --resume`}</pre>
    </div>
  );
}
