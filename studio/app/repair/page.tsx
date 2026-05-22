"use client";

import { Wrench } from "lucide-react";

// Full Repair screen is built in Step 5.
export default function RepairPage() {
  return (
    <div className="flex h-full items-center justify-center">
      <div className="text-center">
        <Wrench className="mx-auto mb-4 h-10 w-10 text-zinc-700" />
        <h2 className="mb-2 text-base font-semibold text-zinc-300">Repair Studio</h2>
        <p className="text-sm text-zinc-500">Coming in Step 5 — Repair &amp; Export.</p>
      </div>
    </div>
  );
}
