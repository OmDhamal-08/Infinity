import { X } from "lucide-react";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { dismissNudge, emitNudgeAction, listenToEvent } from "@/lib/tauri";
import type { NudgePayload } from "@/types/api";

const DEFAULT_NUDGE: NudgePayload = {
  id: "preview",
  title: "Infinity",
  body: "Ready to help you stay on track.",
  actions: [{ id: "dismiss", label: "Dismiss", primary: true }],
};

export function NudgePage() {
  const [payload, setPayload] = useState<NudgePayload>(DEFAULT_NUDGE);

  useEffect(() => {
    let cleanup: (() => void) | undefined;
    void listenToEvent<NudgePayload>("nudge:update", (next) => {
      setPayload(next);
    }).then((unlisten) => {
      cleanup = unlisten;
    });
    return () => {
      cleanup?.();
    };
  }, []);

  return (
    <div className="flex h-full w-full flex-col justify-between border border-[var(--border-strong)] bg-[var(--bg-surface)] p-3.5 text-[var(--text-primary)]">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="text-sm font-semibold leading-tight">{payload.title}</div>
          <p className="mt-1 text-xs leading-relaxed text-[var(--text-secondary)]">
            {payload.body}
          </p>
        </div>
        <button
          type="button"
          aria-label="Dismiss nudge"
          onClick={() => void dismissNudge()}
          className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-elevated)] hover:text-[var(--text-primary)] cursor-pointer"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      </div>

      <div className="flex flex-wrap items-center justify-end gap-1.5 pt-2">
        {payload.actions.map((action) => (
          <Button
            key={action.id}
            size="sm"
            variant={action.primary ? "primary" : "secondary"}
            onClick={() => void emitNudgeAction(payload.id, action.id)}
          >
            {action.label}
          </Button>
        ))}
      </div>
    </div>
  );
}
