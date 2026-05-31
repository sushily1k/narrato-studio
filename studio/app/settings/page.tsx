"use client";

import { useCallback, useEffect, useState } from "react";
import { RefreshCw, Cpu, Server, HardDrive, CheckCircle2, XCircle } from "lucide-react";
import { api } from "@/lib/api";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8765";

interface Health {
  status: string;
  device: string;
  model_loaded: boolean;
}

export default function SettingsPage() {
  const [health, setHealth] = useState<Health | null>(null);
  const [online, setOnline] = useState<boolean | null>(null);
  const [loading, setLoading] = useState(false);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const h = await api.health();
      setHealth(h);
      setOnline(true);
    } catch {
      setOnline(false);
      setHealth(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  const rows: { icon: typeof Cpu; label: string; value: React.ReactNode }[] = [
    { icon: Server, label: "API endpoint", value: <span style={{ fontFamily: "var(--font-geist-mono), monospace" }}>{API_BASE}</span> },
    {
      icon: online ? CheckCircle2 : XCircle,
      label: "Connection",
      value: online === null ? "Checking…" : online ? <span style={{ color: "var(--n-accent)" }}>Connected</span> : <span style={{ color: "var(--n-danger)" }}>Offline — start the API server</span>,
    },
    { icon: Cpu, label: "Compute device", value: health?.device ? <span style={{ fontFamily: "var(--font-geist-mono), monospace", textTransform: "uppercase" }}>{health.device}</span> : "—" },
    { icon: HardDrive, label: "Model loaded", value: health ? (health.model_loaded ? <span style={{ color: "var(--n-accent)" }}>Yes</span> : <span style={{ color: "var(--n-warning)" }}>Not yet — loads on first generation</span>) : "—" },
  ];

  return (
    <div style={{ padding: "48px 64px", maxWidth: 760, margin: "0 auto" }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 8 }}>
        <h1 style={{ fontSize: 26, fontWeight: 600, letterSpacing: "-0.02em", margin: 0 }}>Settings</h1>
        <button className="n-btn n-btn-ghost" style={{ fontSize: 13 }} onClick={refresh} disabled={loading}>
          <RefreshCw size={14} className={loading ? "animate-spin" : ""} /> Refresh
        </button>
      </div>
      <p style={{ color: "var(--n-ts)", fontSize: 14, margin: "0 0 28px" }}>
        Narrato runs entirely on your machine. Configuration is read from environment
        variables (<span style={{ fontFamily: "var(--font-geist-mono), monospace" }}>NARRATO_*</span>) and the API server.
      </p>

      <div className="n-card" style={{ padding: 0, overflow: "hidden" }}>
        {rows.map((row, i) => {
          const Icon = row.icon;
          return (
            <div key={row.label} style={{
              display: "flex", alignItems: "center", gap: 14, padding: "16px 20px",
              borderTop: i === 0 ? "none" : "1px solid var(--n-border-soft)",
            }}>
              <Icon size={17} style={{ color: "var(--n-ts)", flexShrink: 0 }} />
              <span style={{ fontSize: 14, color: "var(--n-ts)", width: 160 }}>{row.label}</span>
              <span style={{ fontSize: 14, color: "var(--n-tp)", marginLeft: "auto" }}>{row.value}</span>
            </div>
          );
        })}
      </div>

      <p style={{ color: "var(--n-tm)", fontSize: 12, margin: "20px 2px 0", lineHeight: 1.6 }}>
        To change the voices or output directory, set <span style={{ fontFamily: "var(--font-geist-mono), monospace" }}>NARRATO_VOICES_DIR</span> /
        <span style={{ fontFamily: "var(--font-geist-mono), monospace" }}> NARRATO_OUTPUT_DIR</span> before launching the API server, then Refresh.
      </p>
    </div>
  );
}
