import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { ChapterStatus } from "@/lib/types";

const statusConfig: Record<
  ChapterStatus,
  { label: string; className: string }
> = {
  pending: {
    label: "Pending",
    className: "bg-zinc-800 text-zinc-400 border-zinc-700",
  },
  approved: {
    label: "Approved",
    className: "bg-blue-500/10 text-blue-400 border-blue-500/30",
  },
  generating: {
    label: "Generating",
    className: "bg-indigo-500/10 text-indigo-300 border-indigo-500/30 animate-pulse",
  },
  done: {
    label: "Done",
    className: "bg-emerald-500/10 text-emerald-400 border-emerald-500/30",
  },
  failed: {
    label: "Failed",
    className: "bg-red-500/10 text-red-400 border-red-500/30",
  },
};

interface StatusBadgeProps {
  status: ChapterStatus;
  className?: string;
}

export function StatusBadge({ status, className }: StatusBadgeProps) {
  const cfg = statusConfig[status];
  return (
    <Badge
      variant="outline"
      className={cn("text-xs font-medium", cfg.className, className)}
    >
      {status === "generating" && (
        <span className="mr-1.5 inline-block h-1.5 w-1.5 rounded-full bg-indigo-400" />
      )}
      {cfg.label}
    </Badge>
  );
}
