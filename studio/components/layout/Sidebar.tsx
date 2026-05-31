"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard, Upload, Edit3, AudioLines, Wrench,
  Download, Mic, BookOpen, Settings, Lock, Check, Languages, Volume2,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useEffect, useState } from "react";

const NAV = [
  { section: "PROJECT",  id: "dashboard", href: "/",          label: "Dashboard",     icon: LayoutDashboard },
  { section: "PIPELINE", id: "ingest",    href: "/ingest",    label: "Ingest",        icon: Upload,    n: 1 },
  { section: "PIPELINE", id: "translate", href: "/translate", label: "Translate",     icon: Languages, n: 2 },
  { section: "PIPELINE", id: "editor",    href: "/editor",    label: "Script Editor", icon: Edit3,     n: 3 },
  { section: "PIPELINE", id: "generate",  href: "/generate",  label: "Generate",      icon: AudioLines,n: 4 },
  { section: "PIPELINE", id: "repair",    href: "/repair",    label: "Repair Studio", icon: Wrench,    n: 5 },
  { section: "PIPELINE", id: "export",    href: "/export",    label: "Export",        icon: Download,  n: 6 },
  { section: "LIBRARY",  id: "voices",    href: "/voices",    label: "Voice Library",  icon: Mic },
  { section: "LIBRARY",  id: "pron",      href: "/pronunciations", label: "Pronunciations", icon: Volume2 },
  { section: "BOTTOM",   id: "docs",      href: "/docs",      label: "Help & Docs",    icon: BookOpen },
];

const SECTIONS = ["PROJECT", "PIPELINE", "LIBRARY"];

export function Sidebar() {
  const pathname = usePathname();
  const [apiOnline, setApiOnline] = useState(false);

  useEffect(() => {
    const check = () =>
      fetch("http://localhost:8765/health", { signal: AbortSignal.timeout(2000) })
        .then(() => setApiOnline(true))
        .catch(() => setApiOnline(false));
    check();
    const id = setInterval(check, 10_000);
    return () => clearInterval(id);
  }, []);

  const grouped = SECTIONS.reduce<Record<string, typeof NAV>>((acc, s) => {
    acc[s] = NAV.filter((r) => r.section === s);
    return acc;
  }, {});
  const bottom = NAV.filter((r) => r.section === "BOTTOM");

  const isActive = (href: string) =>
    href === "/" ? pathname === "/" : pathname.startsWith(href);

  return (
    <aside
      style={{
        width: 240,
        minWidth: 240,
        height: "100vh",
        background: "var(--n-surface)",
        borderRight: "1px solid var(--n-border)",
        display: "flex",
        flexDirection: "column",
        padding: "16px 12px 12px",
      }}
    >
      {/* Brand */}
      <div style={{ display: "flex", alignItems: "center", gap: 10, padding: "6px 8px 18px" }}>
        <div
          style={{
            width: 28, height: 28, borderRadius: 7,
            background: "linear-gradient(135deg, #8e7df9 0%, #6c58f0 100%)",
            display: "grid", placeItems: "center",
            color: "white", fontWeight: 700, fontSize: 15,
            boxShadow: "0 0 0 1px rgba(255,255,255,.06) inset, 0 6px 18px var(--n-primary-glow)",
          }}
        >
          N
        </div>
        <span style={{ fontWeight: 600, fontSize: 15, letterSpacing: "-0.01em" }}>narrato</span>
      </div>

      {/* Sections */}
      {SECTIONS.map((sec) => (
        <div key={sec}>
          <div
            style={{
              color: "var(--n-tm)", fontSize: 11, fontWeight: 600,
              letterSpacing: "0.08em", textTransform: "uppercase",
              padding: "14px 10px 6px",
            }}
          >
            {sec}
          </div>
          {grouped[sec].map((r) => {
            const active = isActive(r.href);
            const Icon = r.icon;
            return (
              <Link key={r.id} href={r.href} style={{ textDecoration: "none" }}>
                <div
                  className={cn("sb-item", active && "sb-item-active")}
                  style={{
                    display: "flex", alignItems: "center", gap: 10,
                    padding: "7px 10px", fontSize: 13,
                    color: active ? "var(--n-tp)" : "var(--n-ts)",
                    borderRadius: 6, cursor: "pointer", position: "relative",
                    background: active ? "var(--n-raised)" : "transparent",
                    boxShadow: active ? "inset 2px 0 0 var(--n-primary)" : "none",
                    transition: "background 120ms var(--n-ease), color 120ms var(--n-ease)",
                  }}
                >
                  {r.n != null ? (
                    <span
                      style={{
                        width: 18, height: 18, borderRadius: 4,
                        background: active ? "var(--n-primary-glow)" : "#222229",
                        color: active ? "var(--n-primary-2)" : "var(--n-tm)",
                        display: "grid", placeItems: "center",
                        fontSize: 11, fontWeight: 600,
                        fontFamily: "var(--font-geist-mono), monospace",
                        flexShrink: 0,
                      }}
                    >
                      {r.n}
                    </span>
                  ) : (
                    <Icon size={15} />
                  )}
                  <span>{r.label}</span>
                </div>
              </Link>
            );
          })}
        </div>
      ))}

      {/* Bottom */}
      <div style={{ marginTop: "auto", paddingTop: 10, borderTop: "1px solid var(--n-border-soft)" }}>
        <Link href="/settings" style={{ textDecoration: "none" }}>
          <div
            style={{
              display: "flex", alignItems: "center", gap: 10,
              padding: "7px 10px", fontSize: 13, color: "var(--n-ts)",
              borderRadius: 6, cursor: "pointer",
              transition: "background 120ms var(--n-ease)",
            }}
          >
            <Settings size={15} />
            <span>Settings</span>
          </div>
        </Link>
        {bottom.map((r) => {
          const active = isActive(r.href);
          const Icon = r.icon;
          return (
            <Link key={r.id} href={r.href} style={{ textDecoration: "none" }}>
              <div
                style={{
                  display: "flex", alignItems: "center", gap: 10,
                  padding: "7px 10px", fontSize: 13,
                  color: active ? "var(--n-tp)" : "var(--n-ts)",
                  borderRadius: 6, cursor: "pointer",
                  background: active ? "var(--n-raised)" : "transparent",
                  boxShadow: active ? "inset 2px 0 0 var(--n-primary)" : "none",
                  transition: "background 120ms var(--n-ease)",
                }}
              >
                <Icon size={15} />
                <span>{r.label}</span>
              </div>
            </Link>
          );
        })}

        {/* API status pill */}
        <div
          style={{
            display: "flex", alignItems: "center", gap: 8,
            padding: "8px 10px", fontSize: 12, color: "var(--n-ts)",
            borderRadius: 6, marginTop: 8,
          }}
        >
          <span
            style={{
              width: 7, height: 7, borderRadius: "50%",
              background: apiOnline ? "var(--n-accent)" : "var(--n-danger)",
              boxShadow: apiOnline
                ? "0 0 0 3px rgba(16,185,129,0.18)"
                : "0 0 0 3px rgba(239,68,68,0.18)",
              animation: apiOnline ? "n-pulse 2s ease-in-out infinite" : "none",
            }}
          />
          <span>{apiOnline ? "API connected" : "API offline"}</span>
          <span
            style={{
              marginLeft: "auto", fontSize: 10, color: "var(--n-tm)",
              fontFamily: "var(--font-geist-mono), monospace",
            }}
          >
            :8765
          </span>
        </div>
      </div>
    </aside>
  );
}
