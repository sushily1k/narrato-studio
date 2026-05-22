"use client";

import { usePathname } from "next/navigation";
import { ChevronRight } from "lucide-react";

const pageLabels: Record<string, string> = {
  "/ingest": "Ingest & Cleanup",
  "/editor": "Script Editor",
  "/generate": "Audiobook Studio",
  "/repair": "Repair Studio",
  "/voices": "Voice Library",
  "/export": "Export",
};

const stageOrder = ["/ingest", "/editor", "/generate", "/repair"];

export function Header() {
  const pathname = usePathname();
  const currentLabel = pageLabels[pathname] ?? "Chatterbox Studio";
  const currentStageIdx = stageOrder.indexOf(pathname);

  return (
    <header className="flex h-14 shrink-0 items-center justify-between border-b border-white/[0.06] bg-[#0f0f11]/80 px-6 backdrop-blur">
      {/* Breadcrumb */}
      <div className="flex items-center gap-2 text-sm text-zinc-400">
        <span className="text-zinc-600">Chatterbox Studio</span>
        <ChevronRight className="h-3.5 w-3.5 text-zinc-700" />
        <span className="font-medium text-zinc-200">{currentLabel}</span>
      </div>

      {/* Pipeline progress — only on stage pages */}
      {currentStageIdx >= 0 && (
        <div className="flex items-center gap-1.5">
          {stageOrder.map((href, i) => {
            const label = pageLabels[href]?.split(" ")[0] ?? "";
            const isDone = i < currentStageIdx;
            const isActive = i === currentStageIdx;
            return (
              <div key={href} className="flex items-center gap-1.5">
                <div
                  className={
                    isActive
                      ? "flex items-center gap-1.5 rounded-full bg-indigo-500/20 px-3 py-0.5 text-xs font-medium text-indigo-300 ring-1 ring-indigo-500/40"
                      : isDone
                        ? "flex items-center gap-1.5 rounded-full px-3 py-0.5 text-xs font-medium text-emerald-500"
                        : "flex items-center gap-1.5 rounded-full px-3 py-0.5 text-xs font-medium text-zinc-600"
                  }
                >
                  <span
                    className={
                      isActive
                        ? "flex h-4 w-4 items-center justify-center rounded-full bg-indigo-500 text-[9px] font-bold text-white"
                        : isDone
                          ? "flex h-4 w-4 items-center justify-center rounded-full bg-emerald-500 text-[9px] font-bold text-white"
                          : "flex h-4 w-4 items-center justify-center rounded-full bg-zinc-800 text-[9px] font-bold text-zinc-500"
                    }
                  >
                    {isDone ? "✓" : i + 1}
                  </span>
                  {label}
                </div>
                {i < stageOrder.length - 1 && (
                  <div
                    className={
                      isDone ? "h-px w-4 bg-emerald-700" : "h-px w-4 bg-zinc-800"
                    }
                  />
                )}
              </div>
            );
          })}
        </div>
      )}
    </header>
  );
}
