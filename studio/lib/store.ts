"use client";

// Narrato project store — a single, dependency-free source of truth that lives
// OUTSIDE the React route tree, so navigating between pipeline pages never loses
// state. Backend-committed data (project + chapters) is rehydrated from the API;
// the pre-commit ingest draft + the active job id are persisted to localStorage
// so a refresh or a misclick never makes you redo a step.
//
// Implemented with React 19's useSyncExternalStore — no Zustand/Redux needed.

import { useSyncExternalStore } from "react";
import { api } from "./api";
import type { Chapter, CleanupOptions, ProjectSummary } from "./types";

export const DEFAULT_CLEANUP_OPTIONS: CleanupOptions = {
  numbers:    "expand",
  bullets:    "prose",
  headings:   "announce",
  tables:     "announce_read",
  urls:       "remove",
  worksheets: "placeholder",
};

export type IngestStage = "upload" | "preview" | "committed";

export interface IngestDraft {
  stage:           IngestStage;
  options:         CleanupOptions;
  previewChapters: Chapter[];
  selectedId:      string | null;
  /** File name only — for a resume hint. The File object itself is held in a
   *  non-persisted module variable (it survives in-app navigation but not a
   *  hard reload, which is the expected browser security boundary). */
  fileName:        string | null;
}

interface StoreState {
  /** True once a backend hydrate has been attempted (so the UI can tell
   *  "loading" apart from "genuinely empty project"). */
  hydrated:    boolean;
  project:     ProjectSummary | null;
  chapters:    Chapter[];
  ingest:      IngestDraft;
  activeJobId: string | null;
}

const STORAGE_KEY = "narrato.store.v1";

function defaultIngest(): IngestDraft {
  return {
    stage:           "upload",
    options:         { ...DEFAULT_CLEANUP_OPTIONS },
    previewChapters: [],
    selectedId:      null,
    fileName:        null,
  };
}

let state: StoreState = {
  hydrated:    false,
  project:     null,
  chapters:    [],
  ingest:      defaultIngest(),
  activeJobId: null,
};

// The uploaded File can't be serialized to localStorage; keep it in memory only.
let draftFile: File | null = null;

const listeners = new Set<() => void>();
let storageLoaded = false;

function emit() {
  for (const l of listeners) l();
}

function persist() {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({ ingest: state.ingest, activeJobId: state.activeJobId })
    );
  } catch {
    /* ignore quota / private-mode errors */
  }
}

function setState(patch: Partial<StoreState>) {
  state = { ...state, ...patch };
  persist();
  emit();
}

export const projectStore = {
  subscribe(listener: () => void) {
    listeners.add(listener);
    return () => {
      listeners.delete(listener);
    };
  },
  getSnapshot: (): StoreState => state,
  getServerSnapshot: (): StoreState => state,

  /** Restore the persisted ingest draft + active job from localStorage. Called
   *  once on the client after mount, so server and first client render match. */
  loadFromStorage() {
    if (storageLoaded || typeof window === "undefined") return;
    storageLoaded = true;
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw) as Partial<StoreState>;
      state = {
        ...state,
        ingest:      { ...defaultIngest(), ...(parsed.ingest ?? {}) },
        activeJobId: parsed.activeJobId ?? null,
      };
      emit();
    } catch {
      /* ignore corrupt payload */
    }
  },

  /** Pull committed project + chapters from the backend. */
  async hydrate() {
    try {
      const project = await api.project.get();
      const chapters =
        project.chapter_count > 0 ? await api.chapters.list() : [];
      setState({ hydrated: true, project, chapters });
    } catch {
      // API offline or no project yet — mark hydrated so the UI stops "loading".
      setState({ hydrated: true });
    }
  },

  // ── Ingest draft ──────────────────────────────────────────────────────────
  getFile: (): File | null => draftFile,
  setFile(file: File | null) {
    draftFile = file;
    setState({ ingest: { ...state.ingest, fileName: file?.name ?? null } });
  },
  patchIngest(patch: Partial<IngestDraft>) {
    setState({ ingest: { ...state.ingest, ...patch } });
  },
  resetIngest() {
    draftFile = null;
    setState({ ingest: defaultIngest() });
  },

  // ── Committed data ──────────────────────────────────────────────────────────
  setChapters(chapters: Chapter[]) {
    setState({ chapters });
  },
  setActiveJob(id: string | null) {
    setState({ activeJobId: id });
  },
};

/** Subscribe a component to the whole store. */
export function useProjectStore(): StoreState {
  return useSyncExternalStore(
    projectStore.subscribe,
    projectStore.getSnapshot,
    projectStore.getServerSnapshot
  );
}
