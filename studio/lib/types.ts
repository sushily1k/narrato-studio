// Domain types — match the Narrato v2 API backend (narrato/api/v2/router.py)

export type ChapterStatus =
  | "pending"
  | "approved"
  | "generating"
  | "done"
  | "failed";

export type TranslationStatus = "none" | "pending" | "done" | "edited" | "skipped";

export interface Chapter {
  id: string;
  index: number;
  title: string;
  slug: string;
  text: string;
  wordCount: number;
  estimatedMinutes: number;
  status: ChapterStatus;
  warnings: string[];
  outputUrl?: string;
  translated_text?: string;
  source_language?: string;
  target_language?: string;
  translation_status?: TranslationStatus;
}

export interface TranslationLanguage {
  iso: string;
  name: string;
  nllb_code: string;
}

export interface TranslateJobStatus {
  job_id: string;
  status: "queued" | "running" | "done" | "failed" | "cancelled";
  source_lang: string;
  target_lang: string;
  total_chapters: number;
  completed_chapters: number;
  current_chapter: string | null;
  errors: string[];
}

export interface Voice {
  name: string;
  file: string;
  sizeBytes: number;
}

// Cleanup option types — must match backend CleanupOptions model exactly
export type NumberMode = "expand" | "literal" | "raw";
export type BulletMode = "prose" | "numbered" | "skip";
export type HeadingMode = "announce" | "skip";
export type TableMode = "announce_read" | "placeholder";
export type UrlMode = "remove" | "placeholder" | "keep";
export type WorksheetMode = "placeholder" | "skip";

export interface CleanupOptions {
  numbers: NumberMode;
  bullets: BulletMode;
  headings: HeadingMode;
  tables: TableMode;
  urls: UrlMode;
  worksheets: WorksheetMode;
  url_custom_text?: string;
  table_custom_text?: string;
  worksheet_custom_text?: string;
}

export interface IngestResult {
  chapter_count: number;
  chapters: Chapter[];
}

export interface ProjectSummary {
  title: string;
  source_file: string;
  chapter_count: number;
  chapters_by_status: Record<string, number>;
  active_jobs: string[];
}

export interface PronunciationRule {
  from: string;
  to: string;
  whole_word: boolean;
  match_case: boolean;
}

export interface JobStatusResponse {
  job_id: string;
  status: "queued" | "running" | "done" | "failed" | "cancelled";
  total_chapters: number;
  completed_chapters: number;
  current_chapter: string | null;
  current_chunk: number | null;
  total_chunks: number | null;
  eta_seconds: number | null;
  errors: string[];
}

export interface ModelInfo {
  id: string;
  name: string;
  description: string;
  multilingual: boolean;
  languages: Record<string, string>;
  downloaded: boolean;
  loaded: boolean;
}

export interface GenerateRequest {
  chapter_ids?: string[];
  voice?: string;
  temperature?: number;
  chunk_size?: number;
  sent_silence?: number;
  para_silence?: number;
  seed?: number;
  model_id?: string;
  language_id?: string;
}

export interface RepairClipRequest {
  text: string;
  voice?: string;
  temperature?: number;
  seed?: number;
}

export interface RepairPatchRequest {
  chapter_id: string;
  bad_phrase: string;
  replacement: string;
  voice?: string;
  temperature?: number;
  seed?: number;
}

export interface RepairRegenRequest {
  chapter_id: string;
  voice?: string;
  temperature?: number;
  seed?: number;
}

export type ExportFormat = "wav" | "mp3" | "acx" | "m4b";

export interface ExportRequest {
  chapter_ids?: string[];
  format?: ExportFormat;
  output_name?: string;
  title?: string;
  author?: string;
}
