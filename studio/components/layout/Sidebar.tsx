"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BookOpen,
  FileText,
  Headphones,
  Mic,
  Download,
  Wrench,
  BookHeadphones,
} from "lucide-react";
import { cn } from "@/lib/utils";

const stages = [
  {
    href: "/ingest",
    label: "Ingest & Cleanup",
    icon: FileText,
    step: 1,
  },
  {
    href: "/editor",
    label: "Script Editor",
    icon: BookOpen,
    step: 2,
  },
  {
    href: "/generate",
    label: "Audiobook Studio",
    icon: Headphones,
    step: 3,
  },
  {
    href: "/repair",
    label: "Repair Studio",
    icon: Wrench,
    step: 4,
  },
];

const extras = [
  { href: "/voices", label: "Voice Library", icon: Mic },
  { href: "/export", label: "Export", icon: Download },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="flex h-screen w-60 shrink-0 flex-col border-r border-white/[0.06] bg-[#0f0f11]">
      {/* Brand */}
      <div className="flex h-14 items-center gap-2.5 border-b border-white/[0.06] px-4">
        <BookHeadphones className="h-5 w-5 text-indigo-400" />
        <span className="text-sm font-semibold tracking-tight text-white">
          Chatterbox Studio
        </span>
      </div>

      {/* Pipeline stages */}
      <nav className="flex flex-col gap-0.5 p-3">
        <p className="mb-1 px-2 text-[10px] font-semibold uppercase tracking-widest text-zinc-600">
          Pipeline
        </p>
        {stages.map(({ href, label, icon: Icon, step }) => {
          const active = pathname === href || pathname.startsWith(href + "/");
          return (
            <Link
              key={href}
              href={href}
              className={cn(
                "group flex items-center gap-3 rounded-md px-2.5 py-2 text-sm transition-colors",
                active
                  ? "bg-indigo-500/15 text-indigo-300"
                  : "text-zinc-400 hover:bg-white/[0.04] hover:text-zinc-200"
              )}
            >
              <span
                className={cn(
                  "flex h-5 w-5 shrink-0 items-center justify-center rounded text-[10px] font-bold",
                  active
                    ? "bg-indigo-500 text-white"
                    : "bg-zinc-800 text-zinc-500 group-hover:bg-zinc-700"
                )}
              >
                {step}
              </span>
              <Icon className="h-4 w-4 shrink-0" />
              <span className="truncate">{label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="mx-3 border-t border-white/[0.06]" />

      {/* Extras */}
      <nav className="flex flex-col gap-0.5 p-3">
        <p className="mb-1 px-2 text-[10px] font-semibold uppercase tracking-widest text-zinc-600">
          Library
        </p>
        {extras.map(({ href, label, icon: Icon }) => {
          const active = pathname === href || pathname.startsWith(href + "/");
          return (
            <Link
              key={href}
              href={href}
              className={cn(
                "flex items-center gap-3 rounded-md px-2.5 py-2 text-sm transition-colors",
                active
                  ? "bg-indigo-500/15 text-indigo-300"
                  : "text-zinc-400 hover:bg-white/[0.04] hover:text-zinc-200"
              )}
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span className="truncate">{label}</span>
            </Link>
          );
        })}
      </nav>

      {/* Bottom status */}
      <div className="mt-auto border-t border-white/[0.06] p-3">
        <div className="flex items-center gap-2 rounded-md bg-white/[0.03] px-3 py-2">
          <span className="h-2 w-2 rounded-full bg-emerald-400 shadow-[0_0_6px_rgba(52,211,153,0.6)]" />
          <span className="text-xs text-zinc-500">API ready · :8765</span>
        </div>
      </div>
    </aside>
  );
}
