import { ShieldAlert } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { useAppStore } from "@/stores/appStore";

export function PendingConfirmationsBanner() {
  const { pendingConfirmations, aiBusy, approveAiConfirmation, rejectAiConfirmation } =
    useAppStore();

  if (pendingConfirmations.length === 0) {
    return null;
  }

  return (
    <div className="space-y-2.5">
      {pendingConfirmations.map((item) => {
        const currentStep = item.steps[0];
        return (
          <Card
            key={item.id}
            className="border-[var(--status-warn)]/50 bg-[var(--bg-surface)]"
          >
            <CardContent className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="min-w-0 space-y-1">
                <div className="flex items-center gap-2 text-xs font-semibold text-[var(--text-primary)]">
                  <ShieldAlert className="h-4 w-4 shrink-0 text-[var(--status-warn)]" />
                  <span>Confirmation Required</span>
                </div>
                <p className="text-xs text-[var(--text-secondary)]">
                  Request: &ldquo;{item.original_prompt}&rdquo;
                </p>
                <div className="rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 py-1.5 font-mono text-[11px] text-[var(--text-primary)]">
                  {currentStep
                    ? `${currentStep.tool_name}(${JSON.stringify(currentStep.arguments)})`
                    : item.summary}
                </div>
              </div>

              <div className="flex shrink-0 items-center gap-2">
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={aiBusy}
                  onClick={() => void rejectAiConfirmation(item.id)}
                >
                  Cancel
                </Button>
                <Button
                  size="sm"
                  variant="primary"
                  disabled={aiBusy}
                  onClick={() => void approveAiConfirmation(item.id)}
                >
                  Approve
                </Button>
              </div>
            </CardContent>
          </Card>
        );
      })}
    </div>
  );
}
