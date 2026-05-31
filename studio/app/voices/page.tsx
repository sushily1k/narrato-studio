"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import {
  Mic, Play, Square, Trash2, Upload, Search,
  Circle, StopCircle, RotateCcw, Check, Loader,
} from "lucide-react";
import { api } from "@/lib/api";
import type { Voice } from "@/lib/types";

/* ── Waveform bars ──────────────────────────────────────────────────────────── */
function MiniWave({ live = false }: { live?: boolean }) {
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!live) return;
    const id = setInterval(() => setTick((t) => t + 1), 80);
    return () => clearInterval(id);
  }, [live]);

  const bars = Array.from({ length: 56 }, (_, i) => {
    const base = 4 + Math.abs(Math.sin(i * 0.45) * 14 + Math.cos(i * 0.21) * 10) + (i % 5 === 0 ? 3 : 0);
    return live ? base * (0.4 + Math.abs(Math.sin((tick + i) * 0.3)) * 0.6) : base;
  });

  return (
    <div style={{ display: "flex", alignItems: "center", gap: 2, height: 28, marginBottom: 14 }}>
      {bars.map((h, i) => (
        <div key={i} style={{
          width: 2, height: h, borderRadius: 1, flexShrink: 0,
          background: live
            ? "var(--n-danger)"
            : i < bars.length * 0.3 ? "var(--n-primary-2)"
            : i < bars.length * 0.6 ? "var(--n-primary)"
            : "var(--n-tx)",
          transition: live ? "height 80ms ease" : "none",
        }} />
      ))}
    </div>
  );
}

/* ── Module-level preview job registry — survives Next.js SPA navigation ─────── */
type PJob = {
  jobId: string;
  startedAt: number;
  url: string | null;
  error: string | null;
  status: "running" | "done" | "failed";
};
const _pjobs = new Map<string, PJob>();

/* ── Voice card ─────────────────────────────────────────────────────────────── */
function VoiceCard({ voice, onDeleted }: { voice: Voice; onDeleted: (n: string) => void }) {
  const qk = `${voice.name}:q`; // quick preview job key
  const sk = `${voice.name}:s`; // sample job key

  // Initialize from module-level map so state survives tab navigation
  const [qJob, setQJob] = useState<PJob | null>(() => _pjobs.get(qk) ?? null);
  const [sJob, setSJob] = useState<PJob | null>(() => _pjobs.get(sk) ?? null);
  const [playing, setPlaying] = useState<"q" | "s" | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [, forceRender] = useState(0);

  const [showSample, setShowSample] = useState(false);
  const [sampleText, setSampleText] = useState("The quick brown fox jumps over the lazy dog.");
  const [sampleModelId, setSampleModelId] = useState("turbo");
  const [sampleLangId, setSampleLangId] = useState("en");

  const initials = voice.name
    .split(/[\s_-]+/).slice(0, 2)
    .map((w) => w[0]?.toUpperCase() ?? "").join("");

  const elapsedS = (j: PJob | null) =>
    j ? Math.floor((Date.now() - j.startedAt) / 1000) : 0;
  const fmtS = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;

  // Tick every second while any job is running (for elapsed time display)
  useEffect(() => {
    if (qJob?.status !== "running" && sJob?.status !== "running") return;
    const id = setInterval(() => forceRender((n) => n + 1), 1000);
    return () => clearInterval(id);
  }, [qJob?.status, sJob?.status]);

  // Polling — quick preview job
  const qRunJobId = qJob?.status === "running" ? qJob.jobId : null;
  const qStartedAt = qJob?.startedAt ?? 0;
  useEffect(() => {
    if (!qRunJobId) return;
    let alive = true;
    (async () => {
      while (alive) {
        await new Promise<void>((r) => setTimeout(r, 1500));
        if (!alive) break;
        try {
          const res = await api.voices.pollPreview(voice.name, qRunJobId);
          if (!alive) break;
          if (res.done) {
            const url = URL.createObjectURL(res.blob);
            const u: PJob = { jobId: qRunJobId, startedAt: qStartedAt, url, error: null, status: "done" };
            _pjobs.set(qk, u);
            setQJob(u);
            return;
          }
        } catch (e) {
          if (!alive) break;
          const u: PJob = { jobId: qRunJobId, startedAt: qStartedAt, url: null, error: e instanceof Error ? e.message : "Preview failed", status: "failed" };
          _pjobs.set(qk, u);
          setQJob(u);
          return;
        }
      }
    })();
    return () => { alive = false; };
  }, [qRunJobId]); // eslint-disable-line react-hooks/exhaustive-deps

  // Polling — sample job
  const sRunJobId = sJob?.status === "running" ? sJob.jobId : null;
  const sStartedAt = sJob?.startedAt ?? 0;
  useEffect(() => {
    if (!sRunJobId) return;
    let alive = true;
    (async () => {
      while (alive) {
        await new Promise<void>((r) => setTimeout(r, 1500));
        if (!alive) break;
        try {
          const res = await api.voices.pollPreview(voice.name, sRunJobId);
          if (!alive) break;
          if (res.done) {
            const url = URL.createObjectURL(res.blob);
            const u: PJob = { jobId: sRunJobId, startedAt: sStartedAt, url, error: null, status: "done" };
            _pjobs.set(sk, u);
            setSJob(u);
            return;
          }
        } catch (e) {
          if (!alive) break;
          const u: PJob = { jobId: sRunJobId, startedAt: sStartedAt, url: null, error: e instanceof Error ? e.message : "Sample failed", status: "failed" };
          _pjobs.set(sk, u);
          setSJob(u);
          return;
        }
      }
    })();
    return () => { alive = false; };
  }, [sRunJobId]); // eslint-disable-line react-hooks/exhaustive-deps

  function stopAudio() {
    audioRef.current?.pause();
    audioRef.current = null;
    setPlaying(null);
  }

  function playUrl(url: string, type: "q" | "s") {
    stopAudio();
    const audio = new Audio(url);
    audioRef.current = audio;
    audio.onended = () => setPlaying(null);
    audio.onerror = () => { setPlaying(null); setErr("Playback failed"); };
    audio.play().catch(() => setPlaying(null));
    setPlaying(type);
  }

  async function handleQuickPlay() {
    if (playing === "q") { stopAudio(); return; }
    if (qJob?.status === "done" && qJob.url) { playUrl(qJob.url, "q"); return; }
    if (qJob?.status === "running") return;
    setErr(null);
    try {
      const { job_id } = await api.voices.previewStart(voice.name);
      const j: PJob = { jobId: job_id, startedAt: Date.now(), url: null, error: null, status: "running" };
      _pjobs.set(qk, j);
      setQJob(j);
    } catch (e) { setErr(e instanceof Error ? e.message : "Preview failed"); }
  }

  async function handleGenerateSample() {
    if (!sampleText.trim() || sJob?.status === "running") return;
    const existing = _pjobs.get(sk);
    if (existing?.url) URL.revokeObjectURL(existing.url);
    setErr(null);
    try {
      const { job_id } = await api.voices.previewStart(voice.name, {
        text: sampleText.trim(),
        model_id: sampleModelId,
        language_id: sampleLangId,
      });
      const j: PJob = { jobId: job_id, startedAt: Date.now(), url: null, error: null, status: "running" };
      _pjobs.set(sk, j);
      setSJob(j);
    } catch (e) { setErr(e instanceof Error ? e.message : "Sample generation failed"); }
  }

  async function handleDelete() {
    setDeleting(true);
    try {
      await api.voices.delete(voice.name);
      stopAudio();
      const qj = _pjobs.get(qk); if (qj?.url) URL.revokeObjectURL(qj.url);
      const sj = _pjobs.get(sk); if (sj?.url) URL.revokeObjectURL(sj.url);
      _pjobs.delete(qk); _pjobs.delete(sk);
      onDeleted(voice.name);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Delete failed");
      setDeleting(false);
    }
  }

  const qRunning = qJob?.status === "running";
  const sRunning = sJob?.status === "running";
  const qDone    = qJob?.status === "done" && !!qJob.url;
  const sDone    = sJob?.status === "done" && !!sJob.url;

  return (
    <div className="n-card" style={{ padding: 20, transition: "all 200ms var(--n-ease)" }}>
      {/* Header */}
      <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 14 }}>
        <div style={{
          width: 48, height: 48, borderRadius: 999, flexShrink: 0,
          background: "linear-gradient(135deg, #8e7df9 0%, #6c58f0 100%)",
          display: "grid", placeItems: "center",
          fontWeight: 600, fontSize: 14, letterSpacing: "0.04em",
          boxShadow: "0 6px 20px var(--n-primary-glow)",
        }}>
          {initials || <Mic size={18} />}
        </div>
        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{ fontSize: 14, fontWeight: 500, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
            {voice.name}
          </div>
          <div style={{ fontSize: 11, color: "var(--n-ts)", marginTop: 2 }}>
            {(voice.sizeBytes / 1024).toFixed(0)} KB · {voice.file}
          </div>
        </div>
      </div>

      <MiniWave />

      {/* Quick play / Sample / Delete buttons */}
      <div style={{ display: "flex", gap: 8 }}>
        <button
          onClick={handleQuickPlay}
          disabled={qRunning}
          className="n-btn n-btn-ghost"
          style={{ flex: 1, justifyContent: "center", height: 28, fontSize: 12 }}
        >
          {playing === "q"
            ? <><Square size={11} /> Stop</>
            : qRunning
              ? <><Loader size={11} className="animate-spin" /> {fmtS(elapsedS(qJob))}</>
              : qDone
                ? <><Play size={11} /> Play</>
                : <><Play size={11} /> Quick Play</>}
        </button>
        <button
          onClick={() => setShowSample((v) => !v)}
          className="n-btn n-btn-ghost"
          style={{ height: 28, fontSize: 12, padding: "0 10px", color: showSample ? "var(--n-primary-2)" : undefined }}
          title="Generate a sample with custom text"
        >
          <Mic size={11} /> Sample
        </button>
        <button
          onClick={handleDelete}
          disabled={deleting}
          className="n-btn n-btn-ghost"
          style={{ width: 28, height: 28, padding: 0, justifyContent: "center", color: "var(--n-ts)" }}
          title="Delete voice"
        >
          <Trash2 size={13} />
        </button>
      </div>

      {/* Progress bar + elapsed while quick preview is generating */}
      {qRunning && (
        <div style={{ marginTop: 8 }}>
          <div className="n-skel" style={{ height: 3, borderRadius: 999, width: "100%" }} />
          <div style={{ fontSize: 11, color: "var(--n-ts)", marginTop: 4, textAlign: "center" }}>
            Generating preview… {fmtS(elapsedS(qJob))} elapsed
          </div>
        </div>
      )}
      {qJob?.status === "failed" && (
        <div style={{ fontSize: 11, color: "var(--n-danger)", marginTop: 4 }}>
          {qJob.error ?? "Preview failed"} — click Quick Play to retry
        </div>
      )}

      {/* Sample generation panel */}
      {showSample && (
        <div style={{
          marginTop: 12, padding: 12, borderRadius: 8,
          background: "var(--n-surface)", border: "1px solid var(--n-border)",
          display: "flex", flexDirection: "column", gap: 8,
        }}>
          <div style={{ fontSize: 11, fontWeight: 600, color: "var(--n-ts)", textTransform: "uppercase", letterSpacing: "0.04em" }}>
            Generate Sample
          </div>
          <textarea
            value={sampleText}
            onChange={(e) => setSampleText(e.target.value)}
            rows={3}
            className="n-input"
            style={{ fontSize: 12, lineHeight: 1.5, resize: "vertical", padding: "8px 10px" }}
            placeholder="Enter text to synthesize…"
          />
          <div style={{ display: "flex", gap: 6 }}>
            <select
              value={sampleModelId}
              onChange={(e) => setSampleModelId(e.target.value)}
              className="n-input"
              style={{ flex: 1, height: 30, fontSize: 11, padding: "0 8px" }}
            >
              <option value="turbo">Chatterbox Turbo</option>
              <option value="standard">Chatterbox</option>
              <option value="multilingual">Multilingual</option>
            </select>
            {sampleModelId === "multilingual" && (
              <select
                value={sampleLangId}
                onChange={(e) => setSampleLangId(e.target.value)}
                className="n-input"
                style={{ flex: 1, height: 30, fontSize: 11, padding: "0 8px" }}
              >
                {[["ar","Arabic"],["da","Danish"],["de","German"],["el","Greek"],["en","English"],
                  ["es","Spanish"],["fi","Finnish"],["fr","French"],["he","Hebrew"],["hi","Hindi"],
                  ["it","Italian"],["ja","Japanese"],["ko","Korean"],["ms","Malay"],["nl","Dutch"],
                  ["no","Norwegian"],["pl","Polish"],["pt","Portuguese"],["ru","Russian"],["sv","Swedish"],
                  ["sw","Swahili"],["tr","Turkish"],["zh","Chinese"]
                ].map(([code, name]) => (
                  <option key={code} value={code}>{name}</option>
                ))}
              </select>
            )}
          </div>

          {/* Progress bar while sample is generating */}
          {sRunning && (
            <div>
              <div className="n-skel" style={{ height: 3, borderRadius: 999, width: "100%" }} />
              <div style={{ fontSize: 11, color: "var(--n-ts)", marginTop: 4, textAlign: "center" }}>
                Generating… {fmtS(elapsedS(sJob))} elapsed
              </div>
            </div>
          )}

          <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
            <button
              onClick={handleGenerateSample}
              disabled={sRunning || !sampleText.trim()}
              className="n-btn n-btn-primary"
              style={{ height: 28, fontSize: 12, flex: 1, justifyContent: "center" }}
            >
              {sRunning
                ? <><Loader size={11} className="animate-spin" /> Generating…</>
                : <><Mic size={11} /> Generate</>}
            </button>
            {sDone && (
              <button
                onClick={() => playing === "s" ? stopAudio() : playUrl(sJob!.url!, "s")}
                className="n-btn n-btn-ghost"
                style={{ height: 28, padding: "0 10px", fontSize: 12, gap: 4, justifyContent: "center", color: "var(--n-primary-2)" }}
              >
                {playing === "s" ? <><Square size={11} /> Stop</> : <><Play size={11} /> Play</>}
              </button>
            )}
            {sJob?.status === "failed" && (
              <span style={{ fontSize: 11, color: "var(--n-danger)" }}>{sJob.error ?? "Generation failed"}</span>
            )}
          </div>
        </div>
      )}

      {err && <div style={{ fontSize: 11, color: "var(--n-danger)", marginTop: 6 }}>{err}</div>}

      <div style={{ paddingTop: 12, marginTop: 8, borderTop: "1px solid var(--n-border-soft)", display: "flex" }}>
        <span className="n-badge" style={{ fontSize: 10 }}>Perth watermark</span>
      </div>
    </div>
  );
}

/* ── Upload card ────────────────────────────────────────────────────────────── */
function UploadCard({ onUploaded }: { onUploaded: (v: Voice) => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [hover, setHover] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  function handleFile(f: File) {
    setFile(f);
    if (!name) setName(f.name.replace(/\.[^.]+$/, "").replace(/[^a-z0-9_-]/gi, "_").toLowerCase());
    setErr(null);
  }

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!file || !name.trim()) return;
    setLoading(true);
    setErr(null);
    try {
      const voice = await api.voices.upload(file, name.trim());
      onUploaded(voice);
      setFile(null);
      setName("");
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Upload failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="n-card" style={{ padding: 20 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 16 }}>
        <div style={{ width: 28, height: 28, borderRadius: 6, background: "var(--n-primary-glow)", display: "grid", placeItems: "center", color: "var(--n-primary-2)" }}>
          <Upload size={14} />
        </div>
        <div style={{ fontSize: 14, fontWeight: 600 }}>Upload reference file</div>
      </div>

      <form onSubmit={handleUpload} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        <div
          onClick={() => inputRef.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setHover(true); }}
          onDragLeave={() => setHover(false)}
          onDrop={(e) => { e.preventDefault(); setHover(false); const f = e.dataTransfer.files[0]; if (f) handleFile(f); }}
          style={{
            height: 90, border: `1.5px dashed ${hover || file ? "var(--n-primary)" : "var(--n-border)"}`,
            borderRadius: 8, display: "flex", flexDirection: "column",
            alignItems: "center", justifyContent: "center",
            background: file ? "var(--n-primary-glow)" : "transparent",
            cursor: "pointer", transition: "all 200ms var(--n-ease)",
          }}
        >
          <Upload size={15} style={{ color: "var(--n-primary-2)", marginBottom: 5 }} />
          <div style={{ fontSize: 12, color: file ? "var(--n-tp)" : "var(--n-ts)" }}>
            {file ? file.name : "Drop MP3 or WAV, or click to browse"}
          </div>
          {!file && <div style={{ fontSize: 11, color: "var(--n-tm)", marginTop: 2 }}>min 10s · ideal 30s–2min</div>}
          <input ref={inputRef} type="file" accept=".wav,.mp3,.flac,.m4a" style={{ display: "none" }}
            onChange={(e) => { const f = e.target.files?.[0]; if (f) handleFile(f); }} />
        </div>

        <div>
          <div style={{ fontSize: 12, fontWeight: 500, color: "var(--n-ts)", marginBottom: 6 }}>Voice name</div>
          <input className="n-input" placeholder="e.g. sushil" value={name}
            onChange={(e) => setName(e.target.value)} style={{ height: 36 }} />
        </div>

        {err && <div style={{ fontSize: 11, color: "var(--n-danger)" }}>{err}</div>}

        <button type="submit" className="n-btn n-btn-primary"
          style={{ justifyContent: "center", opacity: !file || !name.trim() ? 0.5 : 1 }}
          disabled={loading || !file || !name.trim()}>
          {loading ? "Uploading…" : <><Upload size={13} /> Save Voice</>}
        </button>
      </form>
    </div>
  );
}

/* ── Record card ────────────────────────────────────────────────────────────── */
type RecordState = "idle" | "requesting" | "recording" | "stopped" | "uploading" | "done";

function RecordCard({ onUploaded }: { onUploaded: (v: Voice) => void }) {
  const [state, setState] = useState<RecordState>("idle");
  const [name, setName] = useState("");
  const [elapsed, setElapsed] = useState(0);
  const [blob, setBlob] = useState<Blob | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [playing, setPlaying] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const mediaRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const stopTimer = () => { if (timerRef.current) clearInterval(timerRef.current); };

  const startRecording = useCallback(async () => {
    setState("requesting");
    setErr(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream, { mimeType: MediaRecorder.isTypeSupported("audio/webm") ? "audio/webm" : "audio/ogg" });
      chunksRef.current = [];
      mr.ondataavailable = (e) => { if (e.data.size > 0) chunksRef.current.push(e.data); };
      mr.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        const recorded = new Blob(chunksRef.current, { type: mr.mimeType });
        setBlob(recorded);
        const url = URL.createObjectURL(recorded);
        setPreviewUrl(url);
        setState("stopped");
        stopTimer();
      };
      mr.start(100);
      mediaRef.current = mr;
      setState("recording");
      setElapsed(0);
      timerRef.current = setInterval(() => setElapsed((s) => s + 1), 1000);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Microphone access denied");
      setState("idle");
    }
  }, []);

  const stopRecording = useCallback(() => {
    mediaRef.current?.stop();
    stopTimer();
  }, []);

  const reset = useCallback(() => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setBlob(null);
    setPreviewUrl(null);
    setElapsed(0);
    setName("");
    setErr(null);
    setState("idle");
  }, [previewUrl]);

  const playPreview = useCallback(() => {
    if (!previewUrl) return;
    if (playing) {
      audioRef.current?.pause();
      setPlaying(false);
      return;
    }
    const audio = new Audio(previewUrl);
    audioRef.current = audio;
    setPlaying(true);
    audio.onended = () => setPlaying(false);
    audio.play();
  }, [previewUrl, playing]);

  const uploadRecording = useCallback(async (e: React.FormEvent) => {
    e.preventDefault();
    if (!blob || !name.trim()) return;
    setState("uploading");
    setErr(null);
    try {
      const ext = blob.type.includes("webm") ? "webm" : "ogg";
      const file = new File([blob], `${name.trim()}.${ext}`, { type: blob.type });
      const voice = await api.voices.upload(file, name.trim());
      onUploaded(voice);
      reset();
      setState("done");
      setTimeout(() => setState("idle"), 1800);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Upload failed");
      setState("stopped");
    }
  }, [blob, name, onUploaded, reset]);

  useEffect(() => () => { stopTimer(); if (previewUrl) URL.revokeObjectURL(previewUrl); }, [previewUrl]);

  const fmt = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;

  return (
    <div className="n-card" style={{ padding: 20 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 16 }}>
        <div style={{ width: 28, height: 28, borderRadius: 6, background: "rgba(239,68,68,0.12)", display: "grid", placeItems: "center", color: "var(--n-danger)" }}>
          <Mic size={14} />
        </div>
        <div style={{ fontSize: 14, fontWeight: 600 }}>Record your voice</div>
      </div>

      {/* IDLE */}
      {state === "idle" && (
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 14, padding: "24px 0" }}>
          <div style={{ fontSize: 13, color: "var(--n-ts)", textAlign: "center", lineHeight: 1.55, maxWidth: 260 }}>
            Read 30s–2min of natural speech. A quiet room and consistent volume give the best clone quality.
          </div>
          <button onClick={startRecording} className="n-btn n-btn-ghost"
            style={{ gap: 8, padding: "0 20px", height: 40 }}>
            <Circle size={13} style={{ color: "var(--n-danger)", fill: "var(--n-danger)" }} />
            Start recording
          </button>
        </div>
      )}

      {/* REQUESTING MIC */}
      {state === "requesting" && (
        <div style={{ textAlign: "center", padding: "24px 0", fontSize: 13, color: "var(--n-ts)" }}>
          Waiting for microphone permission…
        </div>
      )}

      {/* RECORDING */}
      {state === "recording" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <MiniWave live />
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <span style={{ width: 8, height: 8, borderRadius: "50%", background: "var(--n-danger)", animation: "n-pulse 1s ease-in-out infinite", display: "inline-block" }} />
            <span style={{ fontSize: 13, color: "var(--n-tp)", fontWeight: 500 }}>Recording</span>
            <span style={{ marginLeft: "auto", fontFamily: "var(--font-geist-mono), monospace", fontSize: 14, fontWeight: 600, color: "var(--n-danger)" }}>
              {fmt(elapsed)}
            </span>
          </div>
          <button onClick={stopRecording} className="n-btn"
            style={{ justifyContent: "center", background: "var(--n-danger)", color: "white", border: "none" }}>
            <StopCircle size={14} /> Stop recording
          </button>
        </div>
      )}

      {/* STOPPED — preview + name + save */}
      {(state === "stopped" || state === "uploading") && (
        <form onSubmit={uploadRecording} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          {/* Playback */}
          <div className="n-card" style={{ padding: "12px 14px", background: "var(--n-bg)" }}>
            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
              <button type="button" onClick={playPreview} className="n-btn n-btn-ghost"
                style={{ width: 32, height: 32, padding: 0, justifyContent: "center", borderRadius: 999, flexShrink: 0 }}>
                {playing ? <Square size={12} /> : <Play size={12} />}
              </button>
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: 12, color: "var(--n-ts)" }}>Recorded · {fmt(elapsed)}</div>
                <div style={{ height: 3, background: "var(--n-raised)", borderRadius: 999, marginTop: 5, overflow: "hidden" }}>
                  <div style={{ width: playing ? "50%" : "0%", height: "100%", background: "var(--n-primary)", transition: "width 0.5s linear" }} />
                </div>
              </div>
              <button type="button" onClick={reset} className="n-btn n-btn-ghost"
                style={{ width: 28, height: 28, padding: 0, justifyContent: "center", flexShrink: 0 }}
                title="Discard and re-record">
                <RotateCcw size={12} />
              </button>
            </div>
          </div>

          {/* Name */}
          <div>
            <div style={{ fontSize: 12, fontWeight: 500, color: "var(--n-ts)", marginBottom: 6 }}>Voice name</div>
            <input className="n-input" placeholder="e.g. sushil" value={name}
              onChange={(e) => setName(e.target.value)} style={{ height: 36 }}
              autoFocus />
          </div>

          {err && <div style={{ fontSize: 11, color: "var(--n-danger)" }}>{err}</div>}

          <div style={{ display: "flex", gap: 8 }}>
            <button type="button" onClick={reset} className="n-btn n-btn-ghost"
              style={{ flex: 1, justifyContent: "center" }}>
              Re-record
            </button>
            <button type="submit" className="n-btn n-btn-primary"
              style={{ flex: 1, justifyContent: "center", opacity: !name.trim() ? 0.5 : 1 }}
              disabled={state === "uploading" || !name.trim()}>
              {state === "uploading" ? "Saving…" : <><Check size={13} /> Save Voice</>}
            </button>
          </div>
        </form>
      )}

      {/* DONE */}
      {state === "done" && (
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 8, padding: "24px 0" }}>
          <div style={{ width: 36, height: 36, borderRadius: 999, background: "rgba(16,185,129,0.15)", display: "grid", placeItems: "center", color: "var(--n-accent)" }}>
            <Check size={18} />
          </div>
          <div style={{ fontSize: 13, color: "var(--n-accent)", fontWeight: 500 }}>Voice saved!</div>
        </div>
      )}

      {err && state === "idle" && (
        <div style={{ fontSize: 11, color: "var(--n-danger)", marginTop: 8 }}>{err}</div>
      )}
    </div>
  );
}

/* ── Page ───────────────────────────────────────────────────────────────────── */
export default function VoicesPage() {
  const [voices, setVoices] = useState<Voice[]>([]);
  const [loading, setLoading] = useState(true);
  const [apiErr, setApiErr] = useState<string | null>(null);
  const [q, setQ] = useState("");

  useEffect(() => {
    api.voices.list()
      .then(setVoices)
      .catch((e) => setApiErr(e instanceof Error ? e.message : "Failed to load voices"))
      .finally(() => setLoading(false));
  }, []);

  const filtered = voices.filter((v) => v.name.toLowerCase().includes(q.toLowerCase()));

  function handleAdded(v: Voice) {
    setVoices((p) => {
      const exists = p.some((x) => x.name === v.name);
      return exists ? p.map((x) => (x.name === v.name ? v : x)) : [...p, v];
    });
    setApiErr(null);
  }

  return (
    <div style={{ padding: "32px 40px 60px", maxWidth: 1180, margin: "0 auto" }}>

      {/* Header */}
      <div style={{ display: "flex", alignItems: "flex-end", marginBottom: 24 }}>
        <div>
          <div style={{ fontSize: 11, color: "var(--n-tm)", fontWeight: 600, letterSpacing: "0.08em", textTransform: "uppercase", marginBottom: 6, fontFamily: "var(--font-geist-mono), monospace" }}>
            LIBRARY
          </div>
          <h1 style={{ fontSize: 24, fontWeight: 600, letterSpacing: "-0.02em", margin: 0 }}>Voices</h1>
          <p style={{ fontSize: 13, color: "var(--n-ts)", margin: "4px 0 0" }}>
            Reference recordings live under{" "}
            <span style={{ fontFamily: "var(--font-geist-mono), monospace" }}>~/Narrato/voices/</span>.
            Keep clips clean, 30s–2min, single speaker, no music.
          </p>
        </div>
        <div style={{ marginLeft: "auto", display: "flex", gap: 8 }}>
          <div style={{ position: "relative" }}>
            <Search size={13} style={{ position: "absolute", left: 10, top: 9, color: "var(--n-tm)" }} />
            <input className="n-input" placeholder="Search voices…" value={q}
              onChange={(e) => setQ(e.target.value)} style={{ paddingLeft: 30, width: 220 }} />
          </div>
        </div>
      </div>

      {/* API error — show inline, non-blocking */}
      {apiErr && (
        <div className="n-card" style={{ padding: "12px 16px", marginBottom: 20, borderColor: "rgba(239,68,68,0.28)", background: "rgba(239,68,68,0.05)", display: "flex", alignItems: "center", gap: 10 }}>
          <div style={{ width: 6, height: 6, borderRadius: "50%", background: "var(--n-danger)", flexShrink: 0 }} />
          <div style={{ fontSize: 12, color: "var(--n-ts)", lineHeight: 1.5 }}>
            <span style={{ color: "var(--n-danger)", fontWeight: 500 }}>API error:</span> {apiErr} —
            the{" "}
            <span style={{ fontFamily: "var(--font-geist-mono), monospace", color: "var(--n-tp)" }}>/v2/voices</span>
            {" "}endpoint may not be running yet. You can still record and upload voices; they will be saved once the API is online.
          </div>
        </div>
      )}

      {/* Add voice row — upload + record always visible */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 14, marginBottom: 28 }}>
        <UploadCard onUploaded={handleAdded} />
        <RecordCard onUploaded={handleAdded} />
      </div>

      {/* Existing voices grid */}
      <div style={{ marginBottom: 14, display: "flex", alignItems: "center", gap: 8 }}>
        <div style={{ fontSize: 13, fontWeight: 600 }}>Your voices</div>
        <span className="n-badge">{voices.length}</span>
      </div>

      {loading ? (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 14 }}>
          {[1, 2, 3].map((i) => (
            <div key={i} className="n-card" style={{ padding: 20, height: 220 }}>
              <div className="n-skel" style={{ width: 48, height: 48, borderRadius: 999, marginBottom: 14 }} />
              <div className="n-skel" style={{ width: "60%", height: 14, marginBottom: 8 }} />
              <div className="n-skel" style={{ width: "40%", height: 11 }} />
            </div>
          ))}
        </div>
      ) : filtered.length > 0 ? (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 14 }}>
          {filtered.map((v) => (
            <VoiceCard key={v.name} voice={v}
              onDeleted={(name) => setVoices((p) => p.filter((x) => x.name !== name))} />
          ))}
        </div>
      ) : (
        <div className="n-card" style={{ padding: "40px 24px", textAlign: "center" }}>
          <Mic size={28} style={{ color: "var(--n-tx)", margin: "0 auto 12px" }} />
          <div style={{ fontSize: 14, fontWeight: 500, color: "var(--n-tp)", marginBottom: 6 }}>No voices yet</div>
          <div style={{ fontSize: 13, color: "var(--n-ts)" }}>
            Record your voice above or upload a reference MP3/WAV to get started.
          </div>
        </div>
      )}
    </div>
  );
}
