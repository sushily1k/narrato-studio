"use client";

import { Headphones } from "lucide-react";

// Full Generate screen is built in Step 4.
export default function GeneratePage() {
  return (
    <div className="flex h-full items-center justify-center">
      <div className="text-center">
        <Headphones className="mx-auto mb-4 h-10 w-10 text-zinc-700" />
        <h2 className="mb-2 text-base font-semibold text-zinc-300">Audiobook Studio</h2>
        <p className="text-sm text-zinc-500">Coming in Step 4 — Generate screen.</p>
      </div>
    </div>
  );
}
