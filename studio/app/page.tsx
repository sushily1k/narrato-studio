"use client";

import { useProjectStore } from "@/lib/store";
import { DashboardEmpty } from "@/components/shared/DashboardEmpty";
import { DashboardActive } from "@/components/shared/DashboardActive";

export default function Home() {
  const { hydrated, project } = useProjectStore();

  // Until the first backend hydrate resolves, render nothing to avoid an
  // empty-state flash before an existing project loads.
  if (!hydrated) return null;

  if (project && project.chapter_count > 0) return <DashboardActive />;
  return <DashboardEmpty />;
}
