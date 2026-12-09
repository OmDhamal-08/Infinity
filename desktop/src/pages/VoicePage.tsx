import { Mic, MicOff, Pause, Play, Radio, Square } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { PendingConfirmationsBanner } from "@/components/ui/PendingConfirmationsBanner";
import { useAppStore } from "@/stores/appStore";

export function VoicePage() {
  const {
    voice,
    liveTranscripts,
    activity,
    startVoice,
    stopVoice,
    pauseVoice,
    resumeVoice,
    triggerPtt,
  } = useAppStore();
  const prefersReducedMotion = useReducedMotion();

  const state = voice?.state ?? "standby";
  const isActive = state === "capturing" || state === "transcribing" || state === "speaking";
  const isRunning = voice?.running ?? false;

  const voiceHistory = activity.filter((item) => item.source === "voice");

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-[var(--text-primary)]">
          Voice Assistant
        </h1>
        <p className="mt-0.5 text-sm text-[var(--text-secondary)]">
          Say &ldquo;Hey Infinity&rdquo; or &ldquo;Infinity&rdquo; followed by a command, or use
          Push-to-Talk.
        </p>
      </div>

      <PendingConfirmationsBanner />

      <Card>
        <CardContent className="flex flex-col items-center py-8 text-center">
          <motion.div
            animate={
              isActive && !prefersReducedMotion
                ? { scale: [1, 1.05, 1] }
                : { scale: 1 }
            }
            transition={{
              duration: 1.4,
              repeat: isActive && !prefersReducedMotion ? Infinity : 0,
              ease: "easeInOut",
            }}
            className="flex h-20 w-20 items-center justify-center rounded-full border-2"
            style={{
              borderColor:
                state === "error"
                  ? "var(--status-error)"
                  : isActive
                    ? "var(--accent)"
                    : isRunning
                      ? "var(--status-ok)"
                      : "var(--border-strong)",
              backgroundColor: "var(--bg-elevated)",
            }}
          >
            {isRunning ? (
              <Mic className="h-8 w-8 text-[var(--text-primary)]" />
            ) : (
              <MicOff className="h-8 w-8 text-[var(--text-muted)]" />
            )}
          </motion.div>

          <div className="mt-4 text-base font-semibold capitalize text-[var(--text-primary)]">
            {state === "standby"
              ? "Standby (microphone inactive)"
              : state === "loading"
                ? "Loading local speech models..."
                : state === "idle"
                  ? "Listening for wake phrase"
                  : state}
          </div>

          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            STT: {voice?.stt_model ?? "auto"} on {voice?.stt_device ?? "auto"} · TTS:{" "}
            {voice?.tts_engine ?? "piper"}
          </p>

          {voice?.error && (
            <div className="mt-3 max-w-lg rounded-md border border-[var(--status-error)]/40 bg-[var(--status-error)]/10 px-3 py-2 text-xs text-[var(--status-error)]">
              {voice.error}
            </div>
          )}

          <div className="mt-5 flex flex-wrap items-center justify-center gap-2">
            {!isRunning ? (
              <Button variant="primary" onClick={() => void startVoice()}>
                <Play className="h-4 w-4" />
                Start Listening
              </Button>
            ) : (
              <>
                {state === "paused" ? (
                  <Button variant="primary" onClick={() => void resumeVoice()}>
                    <Play className="h-4 w-4" />
                    Resume
                  </Button>
                ) : (
                  <Button variant="secondary" onClick={() => void pauseVoice()}>
                    <Pause className="h-4 w-4" />
                    Pause
                  </Button>
                )}

                <Button
                  variant="primary"
                  disabled={state !== "idle"}
                  onClick={() => void triggerPtt()}
                >
                  <Radio className="h-4 w-4" />
                  Push-to-Talk
                </Button>

                <Button variant="danger" onClick={() => void stopVoice()}>
                  <Square className="h-3.5 w-3.5" />
                  Stop
                </Button>
              </>
            )}
          </div>
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Live Transcriptions</CardTitle>
            <span className="text-xs text-[var(--text-muted)]">In-memory only</span>
          </CardHeader>
          <CardContent className="p-0">
            {liveTranscripts.length === 0 ? (
              <div className="px-4 py-8 text-center text-xs text-[var(--text-muted)]">
                Spoken utterances will appear here while voice listening is active.
              </div>
            ) : (
              <ul className="divide-y divide-[var(--border-subtle)]">
                {liveTranscripts.slice(0, 10).map((entry, idx) => (
                  <li key={`${entry.timestamp}-${idx}`} className="px-4 py-2.5 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-[var(--text-primary)]">
                        &ldquo;{entry.text || "(silence)"}&rdquo;
                      </span>
                      <Badge tone={entry.is_low_confidence ? "warn" : "ok"}>
                        {entry.is_low_confidence ? "Low conf." : "Accepted"}
                      </Badge>
                    </div>
                    <div className="mt-1 font-mono text-[11px] text-[var(--text-muted)]">
                      logprob={entry.avg_logprob.toFixed(2)} · no_speech=
                      {entry.no_speech_prob.toFixed(2)}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Voice Command Replies</CardTitle>
            <span className="text-xs text-[var(--text-muted)]">{voiceHistory.length}</span>
          </CardHeader>
          <CardContent className="p-0">
            {voiceHistory.length === 0 ? (
              <div className="px-4 py-8 text-center text-xs text-[var(--text-muted)]">
                Executed voice commands and spoken replies will appear here.
              </div>
            ) : (
              <ul className="divide-y divide-[var(--border-subtle)]">
                {voiceHistory.slice(0, 10).map((item) => (
                  <li key={item.id} className="px-4 py-2.5 text-xs">
                    <div className="font-medium text-[var(--text-primary)]">
                      {item.input_text ?? "Voice input"}
                    </div>
                    <div className="mt-0.5 text-[var(--text-secondary)]">{item.response_text}</div>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
