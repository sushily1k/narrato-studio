"use client";

import { useEffect, useState } from "react";
import { Plus, Trash2, Save, Loader, Volume2 } from "lucide-react";
import { api } from "@/lib/api";
import type { PronunciationRule } from "@/lib/types";

function emptyRule(): PronunciationRule {
  return { from: "", to: "", whole_word: true, match_case: false };
}

export default function PronunciationsPage() {
  const [rules, setRules] = useState<PronunciationRule[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.pronunciations.get()
      .then((r) => setRules(r.length ? r : [emptyRule()]))
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load"))
      .finally(() => setLoading(false));
  }, []);

  const update = (i: number, patch: Partial<PronunciationRule>) =>
    setRules((rs) => rs.map((r, idx) => (idx === i ? { ...r, ...patch } : r)));
  const addRow = () => setRules((rs) => [...rs, emptyRule()]);
  const removeRow = (i: number) => setRules((rs) => rs.filter((_, idx) => idx !== i));

  const handleSave = async () => {
    setSaving(true);
    setError(null);
    setSaved(false);
    try {
      // Drop blank rows before saving.
      const clean = rules.filter((r) => r.from.trim());
      const result = await api.pronunciations.save(clean);
      setRules(result.length ? result : [emptyRule()]);
      setSaved(true);
      setTimeout(() => setSaved(false), 2500);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to save");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div style={{ padding: "48px 64px", maxWidth: 880, margin: "0 auto" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 8 }}>
        <Volume2 size={22} style={{ color: "var(--n-primary-2)" }} />
        <h1 style={{ fontSize: 26, fontWeight: 600, letterSpacing: "-0.02em", margin: 0 }}>Pronunciations</h1>
      </div>
      <p style={{ color: "var(--n-ts)", fontSize: 14, margin: "0 0 8px", lineHeight: 1.6 }}>
        Teach Narrato how to say names, brands, and jargon. Each rule respells a word
        phonetically <em>at narration time only</em> — your script stays exactly as written.
      </p>
      <p style={{ color: "var(--n-tm)", fontSize: 13, margin: "0 0 28px" }}>
        e.g. <code style={{ fontFamily: "var(--font-geist-mono), monospace" }}>Nguyen → Win</code> ·
        {" "}<code style={{ fontFamily: "var(--font-geist-mono), monospace" }}>GIF → jiff</code> ·
        {" "}<code style={{ fontFamily: "var(--font-geist-mono), monospace" }}>Cholmondeley → Chumley</code>
      </p>

      {loading ? (
        <div style={{ color: "var(--n-ts)", fontSize: 14 }}>Loading…</div>
      ) : (
        <>
          {/* Header row */}
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 92px 92px 36px", gap: 10, padding: "0 4px 8px", fontSize: 11, color: "var(--n-tm)", textTransform: "uppercase", letterSpacing: "0.06em" }}>
            <div>Written as</div><div>Say it as</div><div>Whole word</div><div>Match case</div><div />
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {rules.map((r, i) => (
              <div key={i} style={{ display: "grid", gridTemplateColumns: "1fr 1fr 92px 92px 36px", gap: 10, alignItems: "center" }}>
                <input
                  value={r.from}
                  onChange={(e) => update(i, { from: e.target.value })}
                  placeholder="Nguyen"
                  style={inputStyle}
                />
                <input
                  value={r.to}
                  onChange={(e) => update(i, { to: e.target.value })}
                  placeholder="Win"
                  style={inputStyle}
                />
                <label style={checkWrap}>
                  <input type="checkbox" checked={r.whole_word} onChange={(e) => update(i, { whole_word: e.target.checked })} />
                </label>
                <label style={checkWrap}>
                  <input type="checkbox" checked={r.match_case} onChange={(e) => update(i, { match_case: e.target.checked })} />
                </label>
                <button onClick={() => removeRow(i)} aria-label="Remove rule"
                  style={{ background: "transparent", border: "none", color: "var(--n-tm)", cursor: "pointer", display: "grid", placeItems: "center" }}>
                  <Trash2 size={15} />
                </button>
              </div>
            ))}
          </div>

          <button className="n-btn n-btn-ghost" style={{ marginTop: 14, fontSize: 13 }} onClick={addRow}>
            <Plus size={14} /> Add rule
          </button>

          {error && (
            <div style={{ marginTop: 16, padding: "10px 14px", borderRadius: 8, background: "rgba(239,68,68,0.08)", border: "1px solid rgba(239,68,68,0.25)", color: "var(--n-danger)", fontSize: 13 }}>
              {error}
            </div>
          )}

          <div style={{ marginTop: 24, display: "flex", alignItems: "center", gap: 12 }}>
            <button className="n-btn n-btn-primary" style={{ height: 40, padding: "0 18px", fontSize: 14 }} onClick={handleSave} disabled={saving}>
              {saving ? <><Loader size={15} className="animate-spin" /> Saving…</> : <><Save size={15} /> Save lexicon</>}
            </button>
            {saved && <span style={{ color: "var(--n-accent)", fontSize: 13 }}>✓ Saved — applies to the next generation</span>}
          </div>
        </>
      )}
    </div>
  );
}

const inputStyle: React.CSSProperties = {
  background: "var(--n-surface)", border: "1px solid var(--n-border)", borderRadius: 6,
  padding: "9px 12px", fontSize: 14, color: "var(--n-tp)", outline: "none", width: "100%",
};
const checkWrap: React.CSSProperties = { display: "grid", placeItems: "center", height: 38 };
