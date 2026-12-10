import { Bell, Bot, Cloud, Download, KeyRound, Mic, RefreshCw, Sparkles, Trash2 } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Switch } from "@/components/ui/Switch";
import { sendOsNotification, showNudge } from "@/lib/tauri";
import { useAppStore } from "@/stores/appStore";

type SettingsTab = "voice" | "ai" | "desktop" | "sync" | "diagnostics";

export function SettingsPage() {
  const {
    settings,
    status,
    devices,
    autostartEnabled,
    lastNudgeAction,
    micTestBusy,
    micTestResult,
    micTestError,
    modelsDownloading,
    syncStatus,
    syncBusy,
    aiStatus,
    aiModels,
    aiModelsBusy,
    aiBusy,
    saveSettings,
    toggleAutostart,
    refreshDevices,
    runMicTest,
    downloadModels,
    signInSync,
    signOutSync,
    triggerSyncNow,
    exportLocalBundle,
    purgeAllLocalTasks,
    purgeActivityHistory,
    refreshAiModels,
    saveAiKey,
    activateAiKey,
    removeAiKey,
    deleteAiKey,
    testAiConnection,
  } = useAppStore();

  const [tab, setTab] = useState<SettingsTab>("voice");
  const [notifFeedback, setNotifFeedback] = useState<string | null>(null);
  const [geminiKeyLabel, setGeminiKeyLabel] = useState("");
  const [geminiApiKey, setGeminiApiKey] = useState("");
  const [customModelId, setCustomModelId] = useState(settings?.ai.model ?? "");
  const [syncUrl, setSyncUrl] = useState(settings?.sync.supabase_url ?? "");
  const [syncAnonKey, setSyncAnonKey] = useState(settings?.sync.supabase_anon_key ?? "");
  const [syncInterval, setSyncInterval] = useState(String(settings?.sync.auto_sync_interval_s ?? 120));
  const [syncEmail, setSyncEmail] = useState("");
  const [syncPassword, setSyncPassword] = useState("");
  const [confirmPurge, setConfirmPurge] = useState(false);
  const [confirmPurgeActivity, setConfirmPurgeActivity] = useState(false);

  useEffect(() => {
    if (!settings) return;
    setSyncUrl(settings.sync.supabase_url);
    setSyncAnonKey(settings.sync.supabase_anon_key);
    setSyncInterval(String(settings.sync.auto_sync_interval_s));
    setCustomModelId(settings.ai.model);
  }, [settings]);

  useEffect(() => {
    if (tab === "ai" && aiStatus?.api_key_configured && aiModels.length === 0 && !aiModelsBusy) {
      void refreshAiModels();
    }
  }, [tab, aiStatus?.api_key_configured, aiModels.length, aiModelsBusy, refreshAiModels]);

  if (!settings) {
    return (
      <div className="py-12 text-center text-sm text-[var(--text-muted)]">
        Loading configuration...
      </div>
    );
  }

  const handleTestOsNotification = async () => {
    try {
      await sendOsNotification(
        "Infinity",
        "Native Windows notifications are active.",
      );
      setNotifFeedback("Sent Windows native notification.");
    } catch (err) {
      setNotifFeedback(
        err instanceof Error ? err.message : "Failed to send OS notification.",
      );
    }
  };

  const handleTestInteractiveNudge = async () => {
    try {
      await showNudge({
        id: `test-nudge-${Date.now()}`,
        title: "Balanced Focus Check-In",
        body: "Interactive action buttons verified via Infinity's lightweight nudge window.",
        actions: [
          { id: "start_focus", label: "Start Focus", primary: true },
          { id: "remind_15m", label: "Remind 15m" },
          { id: "intentional", label: "Intentional" },
        ],
      });
      setNotifFeedback("Displayed interactive nudge window (bottom-right).");
    } catch (err) {
      setNotifFeedback(
        err instanceof Error ? err.message : "Failed to open interactive nudge.",
      );
    }
  };

      const handleSaveSyncConfig = async (event: FormEvent) => {
    event.preventDefault();
    const parsedInterval = Number(syncInterval);
    await saveSettings({
      sync: {
        supabase_url: syncUrl.trim(),
        supabase_anon_key: syncAnonKey.trim(),
        auto_sync_interval_s:
          Number.isFinite(parsedInterval) && parsedInterval >= 15 ? parsedInterval : 120,
      },
    });
  };

  const handleSyncSignIn = async (event: FormEvent) => {
    event.preventDefault();
    if (!syncEmail.trim() || !syncPassword) return;
    await signInSync(syncEmail.trim(), syncPassword);
    setSyncPassword("");
  };

  const handleExportLocalData = async () => {
    const bundle = await exportLocalBundle();
    if (!bundle) return;
    const blob = new Blob([JSON.stringify(bundle, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `infinity-export-${new Date().toISOString().slice(0, 10)}.json`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  };

  const handleSaveGeminiKey = async (event: FormEvent) => {
    event.preventDefault();
    if (!geminiApiKey.trim()) return;
    await saveAiKey(geminiApiKey.trim(), geminiKeyLabel.trim());
    setGeminiApiKey("");
    setGeminiKeyLabel("");
  };

  const handleApplyCustomModel = async (event: FormEvent) => {
    event.preventDefault();
    const trimmed = customModelId.trim();
    if (trimmed.length < 3) return;
    await saveSettings({ ai: { model: trimmed } });
  };

  const fallbackModels = [
    { id: "gemini-3.6-flash", display_name: "Gemini 3.6 Flash" },
    { id: "gemini-3.5-flash-lite", display_name: "Gemini 3.5 Flash-Lite" },
    { id: "gemini-3.8-flash", display_name: "Gemini 3.8 Flash" },
  ];
  const modelOptions = aiModels.length > 0 ? aiModels : fallbackModels;
  const hasCurrentModel = modelOptions.some((m) => m.id === settings.ai.model);
  const recommendedFlash =
    aiModels.find((m) => m.id.includes("flash") && !m.id.includes("lite")) ?? aiModels[0];

  const deviceValue =
    settings.voice.input_device === null ? "" : String(settings.voice.input_device);

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-[var(--text-primary)]">
          Settings
        </h1>
        <p className="mt-0.5 text-sm text-[var(--text-secondary)]">
          Changes persist atomically to your local{" "}
          <code className="font-mono text-xs">config.toml</code>.
        </p>
      </div>

      {/* Tab selector */}
      <div className="inline-flex rounded-md border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-1">
        {(
          [
            ["voice", "Voice & Audio"],
            ["ai", "AI Assistant"],
            ["desktop", "Desktop & Notifications"],
            ["sync", "Sync & Data"],
            ["diagnostics", "Models & Diagnostics"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={`rounded px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
              tab === id
                ? "bg-[var(--accent)] text-white"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "voice" && (
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Microphone & Calibration</CardTitle>
              <Button size="sm" variant="ghost" onClick={() => void refreshDevices()}>
                <RefreshCw className="h-3.5 w-3.5" />
                Refresh devices
              </Button>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <label className="block space-y-1.5">
                  <span className="text-xs font-medium text-[var(--text-secondary)]">
                    Input Microphone
                  </span>
                  <select
                    value={deviceValue}
                    onChange={(e) => {
                      const raw = e.target.value;
                      const parsed = raw === "" ? null : /^\d+$/.test(raw) ? Number(raw) : raw;
                      void saveSettings({ voice: { input_device: parsed } });
                    }}
                    className="h-9 w-full rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                  >
                    <option value="">Windows default microphone</option>
                    {devices.map((dev) => (
                      <option key={dev.index} value={String(dev.index)}>
                        {dev.is_default ? "* " : ""}[{dev.index}] {dev.name} ({dev.host_api})
                      </option>
                    ))}
                  </select>
                </label>

                <div className="flex items-end">
                  <Button
                    variant="secondary"
                    disabled={micTestBusy}
                    onClick={() => void runMicTest(settings.voice.input_device, 3.0)}
                  >
                    <Mic className="h-3.5 w-3.5" />
                    {micTestBusy ? "Recording 3s sample..." : "Run 3s Mic & STT Test"}
                  </Button>
                </div>
              </div>

              {micTestError && (
                <div className="rounded-md border border-[var(--status-error)]/40 bg-[var(--status-error)]/10 px-3 py-2 text-xs text-[var(--status-error)]">
                  {micTestError}
                </div>
              )}

              {micTestResult && (
                <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3 text-xs space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-medium text-[var(--text-primary)]">
                      Heard: &ldquo;{micTestResult.transcript || "(no speech detected)"}&rdquo;
                    </span>
                    <Badge tone={micTestResult.is_low_confidence ? "warn" : "ok"}>
                      {micTestResult.is_low_confidence ? "Low confidence" : "Accepted"}
                    </Badge>
                  </div>
                  <div className="grid grid-cols-2 gap-2 font-mono text-[11px] text-[var(--text-secondary)] md:grid-cols-4">
                    <div>RMS: {micTestResult.rms_dbfs} dBFS</div>
                    <div>Peak: {micTestResult.peak_dbfs} dBFS</div>
                    <div>
                      VAD: {micTestResult.speech_frames}/{micTestResult.total_frames} frames
                    </div>
                    <div>
                      STT: {micTestResult.stt_model} ({micTestResult.stt_device})
                    </div>
                  </div>
                  {micTestResult.warning && (
                    <div className="text-[var(--status-warn)]">{micTestResult.warning}</div>
                  )}
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Speech Pipeline Preferences</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                <label className="block space-y-1.5">
                  <span className="text-xs font-medium text-[var(--text-secondary)]">
                    Wake Engine
                  </span>
                  <select
                    value={settings.voice.wake_word_engine}
                    onChange={(e) =>
                      void saveSettings({
                        voice: { wake_word_engine: e.target.value as "stt" | "openwakeword" },
                      })
                    }
                    className="h-9 w-full rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                  >
                    <option value="stt">STT Keyword Gate (&ldquo;Hey Infinity&rdquo;)</option>
                    <option value="openwakeword">openWakeWord ONNX (custom model)</option>
                  </select>
                </label>

                <label className="block space-y-1.5">
                  <span className="text-xs font-medium text-[var(--text-secondary)]">
                    STT Compute Device
                  </span>
                  <select
                    value={settings.voice.stt_device}
                    onChange={(e) =>
                      void saveSettings({
                        voice: { stt_device: e.target.value as "auto" | "cuda" | "cpu" },
                      })
                    }
                    className="h-9 w-full rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                  >
                    <option value="auto">Auto (CUDA GPU or CPU fallback)</option>
                    <option value="cuda">NVIDIA CUDA (large-v3-turbo)</option>
                    <option value="cpu">CPU only (base.en, low RAM)</option>
                  </select>
                </label>

                <label className="block space-y-1.5">
                  <span className="text-xs font-medium text-[var(--text-secondary)]">
                    Text-to-Speech
                  </span>
                  <select
                    value={settings.voice.tts_engine}
                    onChange={(e) =>
                      void saveSettings({
                        voice: { tts_engine: e.target.value as "piper" | "sapi" },
                      })
                    }
                    className="h-9 w-full rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                  >
                    <option value="piper">Piper Neural Voice</option>
                    <option value="sapi">Windows SAPI (fallback)</option>
                  </select>
                </label>
              </div>

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <label className="block space-y-1.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium text-[var(--text-secondary)]">
                      VAD Sensitivity Threshold
                    </span>
                    <span className="font-mono text-[var(--text-muted)]">
                      {settings.voice.vad_threshold.toFixed(2)}
                    </span>
                  </div>
                  <input
                    type="range"
                    min={0.2}
                    max={0.85}
                    step={0.05}
                    value={settings.voice.vad_threshold}
                    onChange={(e) =>
                      void saveSettings({ voice: { vad_threshold: Number(e.target.value) } })
                    }
                    className="w-full accent-[var(--accent)]"
                  />
                </label>

                <label className="block space-y-1.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium text-[var(--text-secondary)]">
                      Silence End Delay
                    </span>
                    <span className="font-mono text-[var(--text-muted)]">
                      {settings.voice.silence_end_ms} ms
                    </span>
                  </div>
                  <input
                    type="range"
                    min={400}
                    max={1600}
                    step={50}
                    value={settings.voice.silence_end_ms}
                    onChange={(e) =>
                      void saveSettings({ voice: { silence_end_ms: Number(e.target.value) } })
                    }
                    className="w-full accent-[var(--accent)]"
                  />
                </label>
              </div>

              <div className="flex items-center justify-between border-t border-[var(--border-subtle)] pt-3">
                <div>
                  <div className="text-sm font-medium text-[var(--text-primary)]">
                    Wake acknowledgement chime
                  </div>
                  <div className="text-xs text-[var(--text-secondary)]">
                    Play a short tone when wake phrase is heard without an inline command.
                  </div>
                </div>
                <Switch
                  checked={settings.voice.wake_chime_enabled}
                  onChange={(checked) => void saveSettings({ voice: { wake_chime_enabled: checked } })}
                  label="Wake acknowledgement chime"
                />
              </div>

              <div className="flex items-center justify-between border-t border-[var(--border-subtle)] pt-3">
                <div>
                  <div className="text-sm font-medium text-[var(--text-primary)]">
                    Audio gain normalization
                  </div>
                  <div className="text-xs text-[var(--text-secondary)]">
                    Gently level quiet laptop microphone recordings before transcription.
                  </div>
                </div>
                <Switch
                  checked={settings.voice.audio_normalize}
                  onChange={(checked) => void saveSettings({ voice: { audio_normalize: checked } })}
                  label="Audio gain normalization"
                />
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {tab === "ai" && (
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <Bot className="h-4 w-4 text-[var(--text-muted)]" />
                <CardTitle>Gemini AI Routing</CardTitle>
              </div>
              <Badge tone={aiStatus?.available ? "ok" : "neutral"}>
                {aiStatus?.available
                  ? "Ready"
                  : settings.ai.enabled
                    ? "Key required"
                    : "Disabled"}
              </Badge>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3 text-xs leading-relaxed text-[var(--text-secondary)]">
                <div className="font-medium text-[var(--text-primary)]">
                  Privacy &amp; Free-Tier Notice
                </div>
                <p className="mt-1">
                  Offline commands run locally without sending requests to Gemini. When Gemini is
                  enabled for multi-step or natural-language queries, only your prompt and minimal
                  catalog metadata (app/workflow/bookmark names and active task titles) are sent.
                  Google&rsquo;s Gemini API free tier may use submitted prompts to improve Google
                  products. Raw activity logs and credentials are never sent.
                </p>
                <label className="mt-2.5 flex items-center gap-2 text-xs text-[var(--text-primary)] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={settings.ai.privacy_notice_acknowledged}
                    onChange={(e) =>
                      void saveSettings({
                        ai: {
                          privacy_notice_acknowledged: e.target.checked,
                          ...(e.target.checked ? {} : { enabled: false }),
                        },
                      })
                    }
                    className="h-3.5 w-3.5 accent-[var(--accent)]"
                  />
                  <span>I understand how Gemini handles prompts and want to configure AI routing.</span>
                </label>
              </div>

              <div className="flex items-center justify-between border-t border-[var(--border-subtle)] pt-3">
                <div>
                  <div className="text-sm font-medium text-[var(--text-primary)]">
                    Enable Gemini AI fallback
                  </div>
                  <div className="text-xs text-[var(--text-secondary)]">
                    Use Gemini when local rules cannot match a natural-language or multi-step command.
                  </div>
                </div>
                <Switch
                  checked={settings.ai.enabled}
                  disabled={!settings.ai.privacy_notice_acknowledged}
                  onChange={(checked) => void saveSettings({ ai: { enabled: checked } })}
                  label="Enable Gemini AI fallback"
                />
              </div>

              <div className="grid grid-cols-1 gap-4 border-t border-[var(--border-subtle)] pt-3 md:grid-cols-2">
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-medium text-[var(--text-secondary)]">
                      Gemini Model
                    </span>
                    <button
                      type="button"
                      disabled={aiModelsBusy || !aiStatus?.api_key_configured}
                      onClick={() => void refreshAiModels()}
                      className="text-[11px] font-medium text-[var(--accent)] hover:underline disabled:opacity-50 cursor-pointer"
                    >
                      {aiModelsBusy ? "Refreshing..." : "Refresh models"}
                    </button>
                  </div>
                  <select
                    aria-label="Gemini Model"
                    value={settings.ai.model}
                    onChange={(e) => void saveSettings({ ai: { model: e.target.value } })}
                    className="h-9 w-full rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                  >
                    {!hasCurrentModel && (
                      <option value={settings.ai.model}>{settings.ai.model} (Current)</option>
                    )}
                    {modelOptions.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.id}
                        {item.display_name && item.display_name !== item.id
                          ? ` (${item.display_name})`
                          : ""}
                      </option>
                    ))}
                  </select>
                  {aiModels.length > 0 && !aiModels.some((m) => m.id === settings.ai.model) && (
                    <div className="flex flex-wrap items-center justify-between gap-2 rounded border border-[var(--status-warn)]/40 bg-[var(--status-warn)]/10 px-2.5 py-1.5 text-[11px] text-[var(--text-primary)]">
                      <span>Model &ldquo;{settings.ai.model}&rdquo; is not in your key&rsquo;s live list.</span>
                      {recommendedFlash && (
                        <button
                          type="button"
                          onClick={() => void saveSettings({ ai: { model: recommendedFlash.id } })}
                          className="font-medium text-[var(--accent)] hover:underline cursor-pointer"
                        >
                          Use {recommendedFlash.id}
                        </button>
                      )}
                    </div>
                  )}
                </div>

                <label className="block space-y-1.5">
                  <span className="text-xs font-medium text-[var(--text-secondary)]">
                    Confirmation Policy
                  </span>
                  <select
                    value={settings.ai.confirmation_mode}
                    onChange={(e) =>
                      void saveSettings({
                        ai: { confirmation_mode: e.target.value as "destructive" | "all" },
                      })
                    }
                    className="h-9 w-full rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                  >
                    <option value="destructive">Confirm destructive actions (Recommended)</option>
                    <option value="all">Confirm every AI tool call</option>
                  </select>
                </label>
              </div>

              <form onSubmit={(e) => void handleApplyCustomModel(e)} className="flex flex-wrap items-center gap-2">
                <input
                  type="text"
                  value={customModelId}
                  onChange={(e) => setCustomModelId(e.target.value)}
                  placeholder="Or enter a custom Gemini model ID..."
                  aria-label="Custom Gemini model ID"
                  className="h-8 min-w-[220px] flex-1 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 font-mono text-xs text-[var(--text-primary)]"
                />
                <Button type="submit" variant="secondary" size="sm">
                  Set Model ID
                </Button>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <KeyRound className="h-4 w-4 text-[var(--text-muted)]" />
                <CardTitle>Gemini API Key Pool</CardTitle>
              </div>
              <Badge tone={aiStatus?.api_key_configured ? "ok" : "warn"}>
                {aiStatus?.api_key_configured
                  ? `${aiStatus.keys?.length ?? 1} key(s) in Credential Manager`
                  : "Not configured"}
              </Badge>
            </CardHeader>
            <CardContent className="space-y-3">
              <form onSubmit={(e) => void handleSaveGeminiKey(e)} className="flex flex-wrap gap-2">
                <input
                  type="text"
                  value={geminiKeyLabel}
                  onChange={(e) => setGeminiKeyLabel(e.target.value)}
                  placeholder="Label (e.g. Project 2)"
                  aria-label="Gemini API key label"
                  className="h-9 w-40 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                />
                <input
                  type="password"
                  value={geminiApiKey}
                  onChange={(e) => setGeminiApiKey(e.target.value)}
                  placeholder="Enter Gemini API key (AIza...)"
                  aria-label="Gemini API key"
                  className="h-9 min-w-[200px] flex-1 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                />
                <Button type="submit" variant="primary" size="sm" disabled={aiBusy}>
                  Add &amp; Use Key
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  disabled={aiBusy || !aiStatus?.api_key_configured}
                  onClick={() => void testAiConnection()}
                >
                  Test Connection
                </Button>
                {aiStatus?.api_key_configured && (
                  <Button
                    type="button"
                    variant="danger"
                    size="sm"
                    disabled={aiBusy}
                    onClick={() => void deleteAiKey()}
                  >
                    Clear All
                  </Button>
                )}
              </form>

              {(aiStatus?.keys?.length ?? 0) > 0 && (
                <ul className="divide-y divide-[var(--border-subtle)] rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)]">
                  {aiStatus?.keys?.map((k) => (
                    <li key={k.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-xs">
                      <div className="flex items-center gap-2 min-w-0">
                        <span className="font-medium text-[var(--text-primary)]">{k.label}</span>
                        <span className="font-mono text-[11px] text-[var(--text-muted)]">
                          {k.masked_key}
                        </span>
                        {k.active && <Badge tone="ok">Active</Badge>}
                        {k.in_cooldown && <Badge tone="warn">Cooldown</Badge>}
                      </div>
                      <div className="flex items-center gap-1.5">
                        {!k.active && k.id !== "env" && (
                          <Button
                            type="button"
                            size="sm"
                            variant="secondary"
                            disabled={aiBusy}
                            onClick={() => void activateAiKey(k.id)}
                          >
                            Use
                          </Button>
                        )}
                        {k.id !== "env" && (
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            disabled={aiBusy}
                            onClick={() => void removeAiKey(k.id)}
                          >
                            Remove
                          </Button>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              )}

              <p className="text-xs text-[var(--text-muted)]">
                Keys are stored exclusively in Windows Credential Manager and never written to{" "}
                <code className="font-mono">config.toml</code>, SQLite, or JSON exports. On a 429
                quota limit, Infinity pins the next available key automatically with zero retry delay
                on subsequent requests.
              </p>
              {aiStatus?.last_error && (
                <div className="rounded-md border border-[var(--status-warn)]/40 bg-[var(--status-warn)]/10 px-3 py-2 text-xs text-[var(--text-primary)]">
                  {aiStatus.last_error}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {tab === "desktop" && (
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Appearance & Startup Behavior</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <div className="text-sm font-medium text-[var(--text-primary)]">Theme</div>
                  <div className="text-xs text-[var(--text-secondary)]">
                    Choose solid dark, solid light, or follow Windows theme.
                  </div>
                </div>
                <select
                  value={settings.desktop.theme}
                  onChange={(e) =>
                    void saveSettings({
                      desktop: { theme: e.target.value as "dark" | "light" | "system" },
                    })
                  }
                  className="h-9 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 text-xs text-[var(--text-primary)]"
                >
                  <option value="dark">Dark (Default)</option>
                  <option value="light">Light</option>
                  <option value="system">System</option>
                </select>
              </div>

              <div className="flex items-center justify-between border-t border-[var(--border-subtle)] pt-3">
                <div>
                  <div className="text-sm font-medium text-[var(--text-primary)]">
                    Auto-start voice on launch
                  </div>
                  <div className="text-xs text-[var(--text-secondary)]">
                    Off by default (Standby) so desktop startup remains fast and low-memory.
                  </div>
                </div>
                <Switch
                  checked={settings.desktop.auto_start_voice}
                  onChange={(checked) =>
                    void saveSettings({ desktop: { auto_start_voice: checked } })
                  }
                  label="Auto-start voice on launch"
                />
              </div>

              <div className="flex items-center justify-between border-t border-[var(--border-subtle)] pt-3">
                <div>
                  <div className="text-sm font-medium text-[var(--text-primary)]">
                    Minimize to system tray on close
                  </div>
                  <div className="text-xs text-[var(--text-secondary)]">
                    Keep Infinity running quietly in the Windows tray when closing the window.
                  </div>
                </div>
                <Switch
                  checked={settings.desktop.minimize_to_tray}
                  onChange={(checked) =>
                    void saveSettings({ desktop: { minimize_to_tray: checked } })
                  }
                  label="Minimize to system tray on close"
                />
              </div>

              <div className="flex items-center justify-between border-t border-[var(--border-subtle)] pt-3">
                <div>
                  <div className="text-sm font-medium text-[var(--text-primary)]">
                    Start Infinity with Windows
                  </div>
                  <div className="text-xs text-[var(--text-secondary)]">
                    Register Infinity in your Windows user startup entries.
                  </div>
                </div>
                <Switch
                  checked={autostartEnabled}
                  onChange={(checked) => void toggleAutostart(checked)}
                  label="Start Infinity with Windows"
                />
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Activity Monitoring Preferences</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <div className="text-sm font-medium text-[var(--text-primary)]">
                    Idle threshold (minutes)
                  </div>
                  <div className="text-xs text-[var(--text-secondary)]">
                    Stop counting active app/website time after inactivity via GetLastInputInfo.
                  </div>
                </div>
                <select
                  value={Math.round(settings.monitoring.idle_threshold_s / 60)}
                  onChange={(e) =>
                    void saveSettings({
                      monitoring: { idle_threshold_s: Number(e.target.value) * 60 },
                    })
                  }
                  aria-label="Idle threshold minutes"
                  className="h-9 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 text-xs text-[var(--text-primary)]"
                >
                  <option value={1}>1 min</option>
                  <option value={3}>3 min</option>
                  <option value={5}>5 min</option>
                  <option value={10}>10 min</option>
                  <option value={15}>15 min</option>
                </select>
              </div>

              <div className="flex items-center justify-between border-t border-[var(--border-subtle)] pt-3">
                <div>
                  <div className="text-sm font-medium text-[var(--text-primary)]">
                    Record local window titles
                  </div>
                  <div className="text-xs text-[var(--text-secondary)]">
                    Off by default for privacy. Stores only local app titles in SQLite when enabled.
                  </div>
                </div>
                <Switch
                  checked={settings.monitoring.track_window_titles}
                  onChange={(checked) =>
                    void saveSettings({ monitoring: { track_window_titles: checked } })
                  }
                  label="Record local window titles"
                />
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Windows Notifications & Interactive Nudge Verification</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <p className="text-xs text-[var(--text-secondary)]">
                Standard alerts use native Windows notifications. Interactive focus nudges with
                action buttons use Infinity&rsquo;s lightweight always-on-top nudge window.
              </p>
              <div className="flex flex-wrap gap-2">
                <Button variant="secondary" onClick={() => void handleTestOsNotification()}>
                  <Bell className="h-3.5 w-3.5" />
                  Test OS Notification
                </Button>
                <Button variant="primary" onClick={() => void handleTestInteractiveNudge()}>
                  <Sparkles className="h-3.5 w-3.5" />
                  Test Interactive Nudge
                </Button>
              </div>
              {notifFeedback && (
                <div className="text-xs text-[var(--text-secondary)]">{notifFeedback}</div>
              )}
              {lastNudgeAction && (
                <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-2 text-xs">
                  Last nudge action received:{" "}
                  <span className="font-mono font-medium">{lastNudgeAction.actionId}</span>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {tab === "sync" && (
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <Cloud className="h-4 w-4 text-[var(--text-muted)]" />
                <CardTitle>Cloud Sync (Supabase)</CardTitle>
              </div>
              <Badge
                tone={
                  syncStatus?.state === "idle"
                    ? "ok"
                    : syncStatus?.state === "offline" || syncStatus?.state === "error"
                      ? "warn"
                      : "neutral"
                }
              >
                {syncStatus?.state ?? (settings.sync.enabled ? "signed_out" : "disabled")}
              </Badge>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <div className="text-sm font-medium text-[var(--text-primary)]">
                    Enable optional cloud sync
                  </div>
                  <div className="text-xs text-[var(--text-secondary)]">
                    Local SQLite stays primary. Pending edits queue offline and sync when signed in.
                  </div>
                </div>
                <Switch
                  checked={settings.sync.enabled}
                  onChange={(checked) => void saveSettings({ sync: { enabled: checked } })}
                  label="Enable optional cloud sync"
                />
              </div>

              <form
                onSubmit={(e) => void handleSaveSyncConfig(e)}
                className="space-y-3 border-t border-[var(--border-subtle)] pt-3"
              >
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs text-[var(--text-secondary)]">
                      Supabase Project URL
                    </label>
                    <input
                      type="url"
                      value={syncUrl}
                      onChange={(e) => setSyncUrl(e.target.value)}
                      placeholder="https://your-project.supabase.co"
                      aria-label="Supabase Project URL"
                      className="h-9 w-full rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs text-[var(--text-secondary)]">
                      Auto-Sync Interval (seconds)
                    </label>
                    <input
                      type="number"
                      min={15}
                      max={3600}
                      value={syncInterval}
                      onChange={(e) => setSyncInterval(e.target.value)}
                      aria-label="Auto-Sync Interval"
                      className="h-9 w-full rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                    />
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-xs text-[var(--text-secondary)]">
                    Supabase Anon Key
                  </label>
                  <input
                    type="password"
                    value={syncAnonKey}
                    onChange={(e) => setSyncAnonKey(e.target.value)}
                    placeholder="eyJhbGciOi..."
                    aria-label="Supabase Anon Key"
                    className="h-9 w-full rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                  />
                </div>

                <Button type="submit" variant="secondary" size="sm">
                  Save Sync Configuration
                </Button>
              </form>

              <div className="border-t border-[var(--border-subtle)] pt-3">
                {syncStatus?.authenticated ? (
                  <div className="space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <span className="text-[var(--text-secondary)]">
                        Signed in as{" "}
                        <span className="font-medium text-[var(--text-primary)]">
                          {syncStatus.user_email ?? "Supabase user"}
                        </span>
                      </span>
                      <span className="text-[var(--text-muted)]">
                        Outbox pending: {syncStatus.pending_outbox}
                        {syncStatus.last_sync_at
                          ? ` · Last sync ${new Date(syncStatus.last_sync_at).toLocaleString()}`
                          : ""}
                      </span>
                    </div>
                    {syncStatus.last_error && (
                      <div className="rounded border border-[var(--status-warn)]/40 bg-[var(--status-warn)]/10 px-3 py-2 text-xs text-[var(--text-primary)]">
                        {syncStatus.last_error}
                      </div>
                    )}
                    <div className="flex flex-wrap gap-2">
                      <Button
                        variant="primary"
                        size="sm"
                        disabled={syncBusy}
                        onClick={() => void triggerSyncNow()}
                      >
                        <RefreshCw className="h-3.5 w-3.5" />
                        {syncBusy ? "Syncing..." : "Sync Now"}
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        disabled={syncBusy}
                        onClick={() => void signOutSync()}
                      >
                        Sign Out
                      </Button>
                    </div>
                  </div>
                ) : (
                  <form onSubmit={(e) => void handleSyncSignIn(e)} className="space-y-2.5">
                    <div className="text-xs text-[var(--text-secondary)]">
                      Sign in with your Supabase Auth credentials. Tokens are stored in Windows
                      Credential Manager rather than plain-text config files.
                    </div>
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                      <input
                        type="email"
                        value={syncEmail}
                        onChange={(e) => setSyncEmail(e.target.value)}
                        placeholder="Email"
                        aria-label="Sync email"
                        className="h-9 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                      />
                      <input
                        type="password"
                        value={syncPassword}
                        onChange={(e) => setSyncPassword(e.target.value)}
                        placeholder="Password"
                        aria-label="Sync password"
                        className="h-9 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                      />
                    </div>
                    <Button type="submit" variant="primary" size="sm" disabled={syncBusy}>
                      {syncBusy ? "Signing in..." : "Sign In & Sync"}
                    </Button>
                  </form>
                )}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Local Data Controls</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                <Button variant="secondary" size="sm" onClick={() => void handleExportLocalData()}>
                  <Download className="h-3.5 w-3.5" />
                  Export Local Data (JSON)
                </Button>

                {!confirmPurge ? (
                  <Button variant="danger" size="sm" onClick={() => setConfirmPurge(true)}>
                    <Trash2 className="h-3.5 w-3.5" />
                    Delete All Local Tasks
                  </Button>
                ) : (
                  <div className="flex items-center gap-2">
                    <Button
                      variant="danger"
                      size="sm"
                      onClick={() => {
                        setConfirmPurge(false);
                        void purgeAllLocalTasks();
                      }}
                    >
                      Confirm Delete All Tasks
                    </Button>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => setConfirmPurge(false)}
                    >
                      Cancel
                    </Button>
                  </div>
                )}

                {!confirmPurgeActivity ? (
                  <Button
                    variant="danger"
                    size="sm"
                    onClick={() => setConfirmPurgeActivity(true)}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Clear Activity History
                  </Button>
                ) : (
                  <div className="flex items-center gap-2">
                    <Button
                      variant="danger"
                      size="sm"
                      onClick={() => {
                        setConfirmPurgeActivity(false);
                        void purgeActivityHistory();
                      }}
                    >
                      Confirm Clear Activity
                    </Button>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => setConfirmPurgeActivity(false)}
                    >
                      Cancel
                    </Button>
                  </div>
                )}
              </div>
              <p className="text-xs text-[var(--text-muted)]">
                Exports include local tasks and non-secret configuration only. Deleting local tasks
                clears SQLite tasks and pending sync entries on this machine.
              </p>
            </CardContent>
          </Card>
        </div>
      )}

      {tab === "diagnostics" && (
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Local Voice Models</CardTitle>
              <Button
                size="sm"
                variant="primary"
                disabled={modelsDownloading}
                onClick={() => void downloadModels()}
              >
                <Download className="h-3.5 w-3.5" />
                {modelsDownloading ? "Downloading..." : "Download Missing Models"}
              </Button>
            </CardHeader>
            <CardContent className="divide-y divide-[var(--border-subtle)] p-0">
              {Object.entries(status?.models ?? {}).map(([name, ready]) => (
                <div key={name} className="flex items-center justify-between px-4 py-2.5 text-xs">
                  <span className="font-mono text-[var(--text-primary)]">{name}</span>
                  <Badge tone={ready ? "ok" : "warn"}>{ready ? "Installed" : "Missing"}</Badge>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Runtime & Paths</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-[var(--text-secondary)]">Log level</span>
                <select
                  value={settings.log_level}
                  onChange={(e) =>
                    void saveSettings({
                      log_level: e.target.value as "DEBUG" | "INFO" | "WARNING" | "ERROR",
                    })
                  }
                  className="h-8 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 text-xs text-[var(--text-primary)]"
                >
                  <option value="DEBUG">DEBUG</option>
                  <option value="INFO">INFO</option>
                  <option value="WARNING">WARNING</option>
                  <option value="ERROR">ERROR</option>
                </select>
              </div>
              {[
                ["Config file", status?.config_file],
                ["Apps registry", status?.apps_file],
                ["Data directory", status?.data_dir],
                ["Logs directory", status?.log_dir],
                ["Models directory", status?.model_dir],
              ].map(([label, path]) => (
                <div
                  key={label}
                  className="flex flex-col gap-0.5 border-t border-[var(--border-subtle)] pt-2"
                >
                  <span className="text-[var(--text-secondary)]">{label}</span>
                  <span className="break-all font-mono text-[11px] text-[var(--text-muted)]">
                    {path ?? "—"}
                  </span>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
