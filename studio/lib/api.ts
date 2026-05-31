// Narrato API client — all requests go to the FastAPI backend on port 8765

import type {
  Chapter,
  CleanupOptions,
  ExportRequest,
  GenerateRequest,
  IngestResult,
  JobStatusResponse,
  ModelInfo,
  ProjectSummary,
  PronunciationRule,
  RepairClipRequest,
  RepairPatchRequest,
  RepairRegenRequest,
  TranslateJobStatus,
  TranslationLanguage,
  Voice,
} from "./types";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8765";

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string
  ) {
    super(message);
    this.name = "ApiError";
  }
}

// ── Internal helpers ──────────────────────────────────────────────────────────

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...init?.headers },
    ...init,
  });
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      msg = body.detail ?? body.message ?? msg;
    } catch {
      // ignore
    }
    throw new ApiError(res.status, msg);
  }
  return res.json() as Promise<T>;
}

// Normalise a raw chapter from the backend (snake_case) to our camelCase type.
function normaliseChapter(raw: Record<string, unknown>): Chapter {
  return {
    id:               raw.id as string,
    index:            raw.index as number,
    title:            raw.title as string,
    slug:             raw.slug as string,
    text:             raw.text as string,
    wordCount:        (raw.word_count ?? raw.wordCount ?? 0) as number,
    estimatedMinutes: (raw.estimated_minutes ?? raw.estimatedMinutes ?? 0) as number,
    status:           (raw.status ?? "pending") as Chapter["status"],
    warnings:         (raw.warnings ?? []) as string[],
    outputUrl:        (raw.output_url ?? raw.outputUrl ?? undefined) as string | undefined,
    translated_text:     (raw.translated_text ?? undefined) as string | undefined,
    source_language:     (raw.source_language ?? undefined) as string | undefined,
    target_language:     (raw.target_language ?? undefined) as string | undefined,
    translation_status:  (raw.translation_status ?? undefined) as Chapter["translation_status"],
  };
}

// ── Public API surface ────────────────────────────────────────────────────────

export const api = {
  // ── Project ───────────────────────────────────────────────────────────────────
  project: {
    /** Current committed project state — used to rehydrate the UI on load. */
    get: async (): Promise<ProjectSummary> => {
      const raw = await req<Record<string, unknown>>("/v2/project");
      const project = (raw.project ?? {}) as Record<string, unknown>;
      return {
        title:              (project.title ?? "") as string,
        source_file:        (project.source_file ?? "") as string,
        chapter_count:      (raw.chapter_count ?? 0) as number,
        chapters_by_status: (raw.chapters_by_status ?? {}) as Record<string, number>,
        active_jobs:        (raw.active_jobs ?? []) as string[],
      };
    },
  },

  // ── Pronunciations ──────────────────────────────────────────────────────────
  pronunciations: {
    get: async (): Promise<PronunciationRule[]> => {
      const raw = await req<{ rules: PronunciationRule[] }>("/v2/pronunciations");
      return raw.rules ?? [];
    },
    save: async (rules: PronunciationRule[]): Promise<PronunciationRule[]> => {
      const raw = await req<{ rules: PronunciationRule[] }>("/v2/pronunciations", {
        method: "PUT",
        body: JSON.stringify({ rules }),
      });
      return raw.rules ?? [];
    },
  },

  // ── Ingest ──────────────────────────────────────────────────────────────────
  ingest: {
    /** Upload + cleanup → returns cleaned chapters without committing. */
    preview: async (file: File, options: CleanupOptions): Promise<IngestResult> => {
      const form = new FormData();
      form.append("file", file);
      form.append("options", JSON.stringify(options));
      const res = await fetch(`${BASE}/v2/ingest/preview`, { method: "POST", body: form });
      if (!res.ok) throw new ApiError(res.status, (await res.json().catch(() => ({}))).detail ?? `HTTP ${res.status}`);
      const body = await res.json();
      return { chapter_count: body.chapter_count, chapters: (body.previews ?? []).map(normaliseChapter) };
    },

    /** Upload + cleanup → commits chapters to project state. */
    clean: async (file: File, options: CleanupOptions): Promise<IngestResult> => {
      const form = new FormData();
      form.append("file", file);
      form.append("options", JSON.stringify(options));
      const res = await fetch(`${BASE}/v2/ingest/clean`, { method: "POST", body: form });
      if (!res.ok) throw new ApiError(res.status, (await res.json().catch(() => ({}))).detail ?? `HTTP ${res.status}`);
      const body = await res.json();
      return { chapter_count: body.chapter_count, chapters: (body.chapters ?? []).map(normaliseChapter) };
    },
  },

  // ── Chapters ─────────────────────────────────────────────────────────────────
  chapters: {
    list: async (): Promise<Chapter[]> => {
      const raw = await req<Record<string, unknown>[]>("/v2/chapters");
      return raw.map(normaliseChapter);
    },

    get: async (id: string): Promise<Chapter> => {
      const raw = await req<Record<string, unknown>>(`/v2/chapters/${id}`);
      return normaliseChapter(raw);
    },

    update: async (id: string, text: string): Promise<Chapter> => {
      const raw = await req<Record<string, unknown>>(`/v2/chapters/${id}`, {
        method: "PUT",
        body: JSON.stringify({ text }),
      });
      return normaliseChapter(raw);
    },

    approve: async (id: string): Promise<Chapter> => {
      const raw = await req<Record<string, unknown>>(`/v2/chapters/${id}/approve`, { method: "POST" });
      return normaliseChapter(raw);
    },

    approveAll: async (): Promise<{ approved: number }> =>
      req("/v2/chapters/approve-all", { method: "POST" }),
  },

  // ── Generate ─────────────────────────────────────────────────────────────────
  generate: {
    start: (body: GenerateRequest): Promise<JobStatusResponse> =>
      req("/v2/generate", { method: "POST", body: JSON.stringify(body) }),

    status: (jobId: string): Promise<JobStatusResponse> =>
      req(`/v2/generate/${jobId}`),

    cancel: (jobId: string): Promise<{ job_id: string; status: string }> =>
      req(`/v2/generate/${jobId}/cancel`, { method: "POST" }),
  },

  // ── Voices ───────────────────────────────────────────────────────────────────
  voices: {
    list: async (): Promise<Voice[]> => {
      const raw = await req<Record<string, unknown>[]>("/v2/voices");
      return raw.map((v) => ({
        name:      v.name as string,
        file:      v.file as string,
        sizeBytes: (v.size_bytes ?? 0) as number,
      }));
    },

    upload: async (file: File, name: string): Promise<Voice> => {
      const form = new FormData();
      form.append("file", file);
      form.append("name", name);
      const res = await fetch(`${BASE}/v2/voices`, { method: "POST", body: form });
      if (!res.ok) throw new ApiError(res.status, (await res.json().catch(() => ({}))).detail ?? `HTTP ${res.status}`);
      const v = await res.json();
      return { name: v.name, file: v.file, sizeBytes: v.size_bytes ?? 0 };
    },

    delete: (name: string): Promise<{ name: string; deleted: string }> =>
      req(`/v2/voices/${name}`, { method: "DELETE" }),

    /** Start an async preview generation job. Returns {job_id, status}. */
    previewStart: async (
      name: string,
      opts?: { text?: string; model_id?: string; language_id?: string }
    ): Promise<{ job_id: string; status: string }> => {
      const res = await fetch(`${BASE}/v2/voices/${name}/preview`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(opts ?? {}),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new ApiError(res.status, body.detail ?? `HTTP ${res.status}`);
      }
      return res.json();
    },

    /** Poll a preview job. Returns {done:true, blob} or {done:false, elapsed}. */
    pollPreview: async (
      name: string,
      jobId: string
    ): Promise<{ done: false; elapsed: number } | { done: true; blob: Blob }> => {
      const res = await fetch(`${BASE}/v2/voices/${name}/preview/${jobId}`);
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new ApiError(res.status, body.detail ?? `HTTP ${res.status}`);
      }
      const ct = res.headers.get("content-type") ?? "";
      if (ct.includes("audio/")) {
        return { done: true, blob: await res.blob() };
      }
      const body = await res.json();
      return { done: false, elapsed: (body.elapsed as number) ?? 0 };
    },
  },

  // ── Models ───────────────────────────────────────────────────────────────────
  models: {
    list: (): Promise<ModelInfo[]> => req("/v2/models"),

    download: (modelId: string): Promise<{ status: string; model_id: string }> =>
      req(`/v2/models/${modelId}/download`, { method: "POST" }),

    load: (modelId: string): Promise<{ status: string; model_id: string }> =>
      req(`/v2/models/${modelId}/load`, { method: "POST" }),
  },

  // ── Repair ───────────────────────────────────────────────────────────────────
  repair: {
    /** Generate a replacement clip and return it as a Blob. */
    clip: async (body: RepairClipRequest): Promise<Blob> => {
      const res = await fetch(`${BASE}/v2/repair/clip`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!res.ok) throw new ApiError(res.status, (await res.json().catch(() => ({}))).detail ?? `HTTP ${res.status}`);
      return res.blob();
    },

    /** Auto-patch using Whisper alignment. Returns the patched chapter WAV. */
    patch: async (body: RepairPatchRequest): Promise<Blob> => {
      const res = await fetch(`${BASE}/v2/repair/patch`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!res.ok) throw new ApiError(res.status, (await res.json().catch(() => ({}))).detail ?? `HTTP ${res.status}`);
      return res.blob();
    },

    /** Regenerate entire chapter — returns a job record. */
    regen: (body: RepairRegenRequest): Promise<{ job_id: string; status: string }> =>
      req("/v2/repair/regen", { method: "POST", body: JSON.stringify(body) }),
  },

  // ── Export ───────────────────────────────────────────────────────────────────
  export: {
    /** Returns the merged audio file as a Blob. */
    download: async (body: ExportRequest): Promise<Blob> => {
      const res = await fetch(`${BASE}/v2/export`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!res.ok) throw new ApiError(res.status, (await res.json().catch(() => ({}))).detail ?? `HTTP ${res.status}`);
      return res.blob();
    },
  },

  // ── Translate ─────────────────────────────────────────────────────────────────
  translate: {
    languages: (): Promise<TranslationLanguage[]> =>
      req("/v2/translate/languages"),

    start: (body: { source_lang: string; target_lang: string; chapter_ids?: string[] }): Promise<TranslateJobStatus> =>
      req("/v2/translate/start", { method: "POST", body: JSON.stringify(body) }),

    status: (jobId: string): Promise<TranslateJobStatus> =>
      req(`/v2/translate/${jobId}`),

    cancel: (jobId: string): Promise<{ job_id: string; status: string }> =>
      req(`/v2/translate/${jobId}/cancel`, { method: "POST" }),

    skip: (): Promise<{ skipped_count: number }> =>
      req("/v2/translate/skip", { method: "POST" }),
  },

  // ── Health ───────────────────────────────────────────────────────────────────
  health: (): Promise<{ status: string; device: string; model_loaded: boolean }> =>
    req("/health"),
};
