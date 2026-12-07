import type { HTMLAttributes } from "react";
import { cn } from "@/lib/utils";

type BadgeTone = "neutral" | "accent" | "ok" | "warn" | "error";

const toneClasses: Record<BadgeTone, string> = {
  neutral: "bg-[var(--bg-elevated)] text-[var(--text-secondary)] border-[var(--border-subtle)]",
  accent: "bg-[var(--accent)]/15 text-[var(--accent)] border-[var(--accent)]/30",
  ok: "bg-[var(--status-ok)]/15 text-[var(--status-ok)] border-[var(--status-ok)]/30",
  warn: "bg-[var(--status-warn)]/15 text-[var(--status-warn)] border-[var(--status-warn)]/30",
  error: "bg-[var(--status-error)]/15 text-[var(--status-error)] border-[var(--status-error)]/30",
};

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: BadgeTone;
}

export function Badge({ tone = "neutral", className, ...props }: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-xs font-medium",
        toneClasses[tone],
        className,
      )}
      {...props}
    />
  );
}
