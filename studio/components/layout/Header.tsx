"use client";

import { usePathname } from "next/navigation";

const CRUMBS: Record<string, [string, string]> = {
  "/":         ["Dashboard", "No project"],
  "/ingest":   ["Pipeline",  "Ingest"],
  "/editor":   ["Pipeline",  "Script Editor"],
  "/generate": ["Pipeline",  "Generate"],
  "/repair":   ["Pipeline",  "Repair Studio"],
  "/export":   ["Pipeline",  "Export"],
  "/voices":   ["Library",   "Voices"],
  "/pronunciations": ["Library", "Pronunciations"],
  "/docs":     ["Help",      "Docs"],
  "/settings": ["Settings",  "Settings"],
};

export function Header({ right }: { right?: React.ReactNode }) {
  const pathname = usePathname();
  const [section, page] = CRUMBS[pathname] ?? ["Narrato", ""];

  return (
    <div
      style={{
        height: 52, minHeight: 52,
        borderBottom: "1px solid var(--n-border)",
        display: "flex", alignItems: "center",
        padding: "0 24px", gap: 12,
        background: "var(--n-bg)",
      }}
    >
      <div style={{ fontSize: 13, color: "var(--n-ts)" }}>
        {section}
        <span style={{ color: "var(--n-tx)", margin: "0 6px" }}>/</span>
        <b style={{ color: "var(--n-tp)", fontWeight: 500 }}>{page}</b>
      </div>
      {right && <div style={{ marginLeft: "auto", display: "flex", alignItems: "center", gap: 10 }}>{right}</div>}
    </div>
  );
}
