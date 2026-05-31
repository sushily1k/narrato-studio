"use client";

import { useEffect, useState } from "react";
import { Download, Loader2, Globe, Zap, Mic } from "lucide-react";
import { api } from "@/lib/api";
import type { ModelInfo } from "@/lib/types";

const MODEL_ICONS: Record<string, React.ElementType> = {
  turbo: Zap,
  standard: Mic,
  multilingual: Globe,
};

interface ModelSelectorProps {
  modelId: string;
  languageId: string;
  onModelChange: (modelId: string) => void;
  onLanguageChange: (languageId: string) => void;
  disabled?: boolean;
}

export function ModelSelector({
  modelId,
  languageId,
  onModelChange,
  onLanguageChange,
  disabled,
}: ModelSelectorProps) {
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [downloading, setDownloading] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.models.list().then(setModels).catch(() => {}).finally(() => setLoading(false));
  }, []);

  const selected = models.find((m) => m.id === modelId);
  const isMultilingual = selected?.multilingual ?? false;
  const languages = selected?.languages ?? {};

  async function handleDownload(e: React.MouseEvent, mid: string) {
    e.stopPropagation();
    setDownloading(mid);
    try {
      await api.models.download(mid);
      // Poll for completion
      const poll = setInterval(async () => {
        const updated = await api.models.list().catch(() => []);
        setModels(updated);
        if (updated.find((m) => m.id === mid)?.downloaded) {
          clearInterval(poll);
          setDownloading(null);
        }
      }, 3000);
    } catch {
      setDownloading(null);
    }
  }

  if (loading) {
    return (
      <div style={{ display: "flex", gap: 6, flexDirection: "column" }}>
        {[0, 1, 2].map((i) => (
          <div key={i} className="n-skel" style={{ height: 56, borderRadius: 8 }} />
        ))}
      </div>
    );
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
      {models.map((m) => {
        const Icon = MODEL_ICONS[m.id] ?? Mic;
        const isSelected = m.id === modelId;
        const isDownloading = downloading === m.id;

        return (
          <button
            key={m.id}
            type="button"
            disabled={disabled || (!m.downloaded && !isDownloading)}
            onClick={() => m.downloaded && onModelChange(m.id)}
            style={{
              display: "flex",
              alignItems: "flex-start",
              gap: 10,
              padding: "10px 12px",
              borderRadius: 8,
              border: `1px solid ${isSelected ? "var(--n-primary)" : "var(--n-border)"}`,
              background: isSelected ? "var(--n-primary-glow)" : "var(--n-raised)",
              cursor: m.downloaded ? (disabled ? "not-allowed" : "pointer") : "default",
              textAlign: "left",
              width: "100%",
              transition: "border-color 0.15s, background 0.15s",
              opacity: disabled ? 0.6 : 1,
            }}
          >
            <div
              style={{
                width: 28,
                height: 28,
                borderRadius: 6,
                background: isSelected ? "rgba(124,106,247,0.2)" : "var(--n-surface)",
                display: "grid",
                placeItems: "center",
                color: isSelected ? "var(--n-primary-2)" : "var(--n-ts)",
                flexShrink: 0,
                marginTop: 1,
              }}
            >
              <Icon size={14} />
            </div>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 2 }}>
                <span style={{ fontSize: 13, fontWeight: 600, color: "var(--n-tp)" }}>
                  {m.name}
                </span>
                {m.multilingual && (
                  <span className="n-badge" style={{ fontSize: 9, padding: "1px 5px" }}>
                    {Object.keys(m.languages).length} langs
                  </span>
                )}
              </div>
              <div style={{ fontSize: 11, color: "var(--n-ts)", lineHeight: 1.4 }}>
                {m.description}
              </div>
            </div>
            {!m.downloaded && (
              <button
                type="button"
                onClick={(e) => handleDownload(e, m.id)}
                disabled={isDownloading}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 4,
                  padding: "3px 8px",
                  borderRadius: 5,
                  border: "1px solid var(--n-border)",
                  background: "var(--n-surface)",
                  color: "var(--n-ts)",
                  fontSize: 10,
                  fontWeight: 500,
                  cursor: isDownloading ? "not-allowed" : "pointer",
                  whiteSpace: "nowrap",
                  flexShrink: 0,
                }}
              >
                {isDownloading ? (
                  <Loader2 size={10} style={{ animation: "spin 1s linear infinite" }} />
                ) : (
                  <Download size={10} />
                )}
                {isDownloading ? "Downloading…" : "Download"}
              </button>
            )}
          </button>
        );
      })}

      {/* Language picker — only visible for multilingual */}
      {isMultilingual && (
        <div style={{ marginTop: 4 }}>
          <div
            style={{
              fontSize: 11,
              fontWeight: 600,
              color: "var(--n-ts)",
              textTransform: "uppercase",
              letterSpacing: "0.05em",
              marginBottom: 6,
            }}
          >
            Language
          </div>
          <select
            value={languageId}
            onChange={(e) => onLanguageChange(e.target.value)}
            disabled={disabled}
            className="n-input"
            style={{ width: "100%", height: 36, fontSize: 13, paddingLeft: 10 }}
          >
            {Object.entries(languages).map(([code, name]) => (
              <option key={code} value={code}>
                {name} ({code})
              </option>
            ))}
          </select>
        </div>
      )}
    </div>
  );
}
