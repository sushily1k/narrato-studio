"use client";

import { useEffect } from "react";
import { projectStore } from "@/lib/store";

/** Mounts once at the app root: restores persisted ingest/job state from
 *  localStorage, then rehydrates the committed project from the backend.
 *  Renders nothing. */
export function StoreHydrator() {
  useEffect(() => {
    projectStore.loadFromStorage();
    projectStore.hydrate();
  }, []);
  return null;
}
