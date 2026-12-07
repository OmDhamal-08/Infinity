import { Mic, MicOff, Pause, Play, Radio } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { useAppStore } from "@/stores/appStore";
import type { VoiceLifecycleStatus } from "@/types/api";

const VOICE_LABELS: Record<VoiceLifecycleStatus, string> = {
  standby: "Standby",
  loading: "Loading STT...",
  idle: "Listening",
  capturing: "Hearing command",
  transcribing: "Transcribing",
  processing: "Running",
  speaking: "Speaking",
  paused: "Paused",
  stopped: "Stopped",
  error: "Voice error",
};

function voiceTone(state: VoiceLifecycleStatus): "neutral" | "accent" | "ok" | "warn" | "error" {
  switch (state) {
    case "idle":
    case "capturing":
      return "ok";
    case "loading":
    case "transcribing":
    case "processing":
    case "speaking":
      return "warn";
    case "paused":
      return "accent";
    case "error":
      return "error";
    default:
      return "neutral";
  }
}

export function StatusBar() {
  const {
    connectionStatus,
    wsConnected,
    voice,
    startVoice,
    pauseVoice,
    resumeVoice,
    triggerPtt,
  } = useAppStore();

  const currentVoiceState: VoiceLifecycleStatus = voice?.state ?? "standby";
  const isListening =
    currentVoiceState === "idle" ||
    currentVoiceState === "capturing" ||
    currentVoiceState === "transcribing" ||
    currentVoiceState === "processing" ||
    currentVoiceState === "speaking";

  return (
    <header className="flex h-12 shrink-0 items-center justify-between border-b border-[var(--border-subtle)] bg-[var(--bg-surface)] px-5">
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
          <span
            className="h-2 w-2 rounded-full"
            style={{
              backgroundColor:
                connectionStatus === "connected" && wsConnected
                  ? "var(--status-ok)"
                  : connectionStatus === "error"
                    ? "var(--status-error)"
                    : "var(--status-warn)",
            }}
          />
          <span>
            {connectionStatus === "connected"
              ? wsConnected
                ? "Sidecar connected"
                : "Reconnecting events..."
              : connectionStatus === "error"
                ? "Backend offline"
                : "Connecting..."}
          </span>
        </div>

        <span className="h-3.5 w-px bg-[var(--border-subtle)]" />

        <Badge tone={voiceTone(currentVoiceState)}>
          {isListening ? <Mic className="h-3 w-3" /> : <MicOff className="h-3 w-3" />}
          {VOICE_LABELS[currentVoiceState]}
        </Badge>
      </div>

      <div className="flex items-center gap-2">
        {currentVoiceState === "standby" ||
        currentVoiceState === "stopped" ||
        currentVoiceState === "error" ? (
          <Button size="sm" variant="primary" onClick={() => void startVoice()}>
            <Play className="h-3.5 w-3.5" />
            Start voice
          </Button>
        ) : currentVoiceState === "paused" ? (
          <Button size="sm" variant="primary" onClick={() => void resumeVoice()}>
            <Play className="h-3.5 w-3.5" />
            Resume
          </Button>
        ) : (
          <>
            <Button
              size="sm"
              variant="secondary"
              disabled={currentVoiceState !== "idle"}
              onClick={() => void triggerPtt()}
            >
              <Radio className="h-3.5 w-3.5" />
              Push-to-Talk
            </Button>
            <Button size="sm" variant="secondary" onClick={() => void pauseVoice()}>
              <Pause className="h-3.5 w-3.5" />
              Pause
            </Button>
          </>
        )}
      </div>
    </header>
  );
}
