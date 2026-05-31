"use client";

import Link from "next/link";
import { Zap, Mic, List, Lock } from "lucide-react";

function EmptyIllo() {
  return (
    <svg width="120" height="80" viewBox="0 0 120 80" fill="none" style={{ marginBottom: 4 }}>
      <rect x="14" y="16" width="60" height="48" rx="4" stroke="#26262C" strokeWidth="1.2" />
      <rect x="20" y="22" width="48" height="3" rx="1.5" fill="#26262C" />
      <rect x="20" y="29" width="36" height="2" rx="1" fill="#26262C" />
      <rect x="20" y="34" width="40" height="2" rx="1" fill="#26262C" />
      <rect x="20" y="39" width="30" height="2" rx="1" fill="#26262C" />
      <g opacity="0.9">
        <rect x="58" y="26" width="48" height="36" rx="4" fill="#111113" stroke="#7C6AF7" strokeWidth="1.2" />
        <path
          d="M64 44 L68 40 L72 46 L76 38 L80 48 L84 42 L88 50 L92 38 L96 46 L100 42"
          stroke="#7C6AF7" strokeWidth="1.4" fill="none" strokeLinecap="round" strokeLinejoin="round"
        />
      </g>
    </svg>
  );
}

const FEATURES = [
  {
    icon: Mic,
    title: "Voice cloning",
    body: "Drop a 30-second sample. Narrato learns your timbre and reads your manuscript in your voice.",
    tag: "Chatterbox Turbo",
  },
  {
    icon: List,
    title: "4-stage pipeline",
    body: "Ingest, edit, generate, repair. Every step is reviewable, every chapter is replayable.",
    tag: "Reversible",
  },
  {
    icon: Lock,
    title: "Nothing leaves your laptop",
    body: "No accounts, no telemetry. Audio renders on Apple Silicon MPS or NVIDIA CUDA.",
    tag: "Local-first",
  },
];

export function DashboardEmpty() {
  return (
    <div style={{ padding: "80px 64px 48px", maxWidth: 1080, margin: "0 auto" }}>
      {/* Hero */}
      <div style={{ textAlign: "center", marginBottom: 56 }}>
        <div
          style={{
            display: "inline-flex", alignItems: "center", gap: 6,
            padding: "4px 10px", borderRadius: 999,
            background: "var(--n-primary-glow)",
            border: "1px solid rgba(124,106,247,0.22)",
            fontSize: 11, color: "var(--n-primary-2)", fontWeight: 500,
            marginBottom: 20,
          }}
        >
          <Zap size={11} /> v1.0 · LOCAL-FIRST
        </div>

        <h1
          style={{
            fontSize: 48, fontWeight: 600, letterSpacing: "-0.03em",
            margin: "0 0 14px", lineHeight: 1.05,
          }}
        >
          Turn your manuscript into{" "}
          <span
            style={{
              background: "linear-gradient(120deg, #9486FA 0%, #7C6AF7 60%, #10B981 130%)",
              WebkitBackgroundClip: "text",
              WebkitTextFillColor: "transparent",
            }}
          >
            an audiobook.
          </span>
        </h1>

        <p
          style={{
            color: "var(--n-ts)", fontSize: 16, margin: "0 0 28px",
            maxWidth: 580, marginLeft: "auto", marginRight: "auto", lineHeight: 1.5,
          }}
        >
          Your voice. Your story. On every device. Narrato runs entirely on your
          machine — no cloud, no subscription, no upload of unpublished work.
        </p>

        <div style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: 10 }}>
          <Link href="/ingest" style={{ textDecoration: "none" }}>
            <button
              className="n-btn n-btn-primary"
              style={{ height: 42, padding: "0 20px", fontSize: 14 }}
            >
              <Zap size={15} /> New Project
            </button>
          </Link>
          <Link href="/docs" style={{ textDecoration: "none" }}>
            <button className="n-btn n-btn-ghost" style={{ height: 42, padding: "0 20px", fontSize: 14 }}>
              Read the docs
            </button>
          </Link>
        </div>
      </div>

      {/* Feature cards */}
      <div
        style={{
          display: "grid", gridTemplateColumns: "repeat(3, 1fr)",
          gap: 14, marginBottom: 48,
        }}
      >
        {FEATURES.map((f) => {
          const Icon = f.icon;
          return (
            <div key={f.title} className="n-card" style={{ padding: 20 }}>
              <div
                style={{
                  width: 36, height: 36, borderRadius: 8,
                  background: "var(--n-primary-glow)",
                  display: "grid", placeItems: "center",
                  color: "var(--n-primary-2)", marginBottom: 14,
                }}
              >
                <Icon size={18} />
              </div>
              <div style={{ fontSize: 14, fontWeight: 600, marginBottom: 6 }}>{f.title}</div>
              <div style={{ fontSize: 13, color: "var(--n-ts)", lineHeight: 1.5, marginBottom: 14 }}>
                {f.body}
              </div>
              <span
                className="n-badge"
                style={{
                  fontSize: 10,
                  fontFamily: "var(--font-geist-mono), monospace",
                }}
              >
                {f.tag}
              </span>
            </div>
          );
        })}
      </div>

      {/* Recent projects */}
      <div>
        <div style={{ fontSize: 13, fontWeight: 600, color: "var(--n-ts)", letterSpacing: "0.04em", textTransform: "uppercase", marginBottom: 14 }}>
          Recent Projects
        </div>
        <div className="n-card">
          <div
            style={{
              display: "flex", flexDirection: "column", alignItems: "center",
              justifyContent: "center", padding: "48px 24px", textAlign: "center",
              color: "var(--n-ts)",
            }}
          >
            <EmptyIllo />
            <h3 style={{ color: "var(--n-tp)", fontSize: 16, fontWeight: 600, margin: "14px 0 6px" }}>
              Your projects will appear here
            </h3>
            <p style={{ fontSize: 13, margin: "0 0 18px", maxWidth: 360 }}>
              Start a new project to ingest a manuscript and begin narration. Each project lives in{" "}
              <span style={{ fontFamily: "var(--font-geist-mono), monospace", color: "var(--n-ts)" }}>
                ~/Narrato/projects/
              </span>
              .
            </p>
            <Link href="/ingest" style={{ textDecoration: "none" }}>
              <button className="n-btn n-btn-ghost">Start a new project</button>
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
