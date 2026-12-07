import type { BackendConnection, NudgePayload } from "@/types/api";

export function isTauriRuntime(): boolean {
  return typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
}

async function invokeCommand<T>(cmd: string, args?: Record<string, unknown>): Promise<T> {
  const { invoke } = await import("@tauri-apps/api/core");
  return invoke<T>(cmd, args);
}

export async function getBackendConnection(): Promise<BackendConnection> {
  if (isTauriRuntime()) {
    return invokeCommand<BackendConnection>("get_backend_connection");
  }

  // Browser-only Vite preview fallback (when testing UI outside Tauri shell).
  const baseUrl = import.meta.env.VITE_DEV_API_URL as string | undefined;
  const token = import.meta.env.VITE_DEV_API_TOKEN as string | undefined;
  if (baseUrl && token) {
    const parsed = new URL(baseUrl);
    return {
      base_url: baseUrl.replace(/\/$/, ""),
      ws_url: `ws://${parsed.host}/api/v1/events`,
      token,
      port: Number(parsed.port || 80),
    };
  }
  throw new Error(
    "Desktop shell connection unavailable. Launch Infinity via Tauri or provide VITE_DEV_API_URL and VITE_DEV_API_TOKEN.",
  );
}

export async function setMinimizeToTray(enabled: boolean): Promise<void> {
  if (!isTauriRuntime()) return;
  await invokeCommand<void>("set_minimize_to_tray", { enabled });
}

export async function sendOsNotification(title: string, body: string): Promise<void> {
  if (!isTauriRuntime()) {
    if ("Notification" in window && Notification.permission === "granted") {
      new Notification(title, { body });
    }
    return;
  }
  await invokeCommand<void>("send_os_notification", { title, body });
}

export async function showNudge(payload: NudgePayload): Promise<void> {
  if (!isTauriRuntime()) return;
  await invokeCommand<void>("show_nudge", { payload });
}

export async function dismissNudge(): Promise<void> {
  if (!isTauriRuntime()) return;
  await invokeCommand<void>("dismiss_nudge");
}

export async function emitNudgeAction(nudgeId: string, actionId: string): Promise<void> {
  if (!isTauriRuntime()) return;
  await invokeCommand<void>("emit_nudge_action", { nudgeId, actionId });
}

export async function getAutostartEnabled(): Promise<boolean> {
  if (!isTauriRuntime()) return false;
  return invokeCommand<boolean>("get_autostart_enabled");
}

export async function setAutostartEnabled(enabled: boolean): Promise<boolean> {
  if (!isTauriRuntime()) return enabled;
  return invokeCommand<boolean>("set_autostart_enabled", { enabled });
}

export async function listenToEvent<T>(
  eventName: string,
  handler: (payload: T) => void,
): Promise<() => void> {
  if (!isTauriRuntime()) {
    return () => {};
  }
  const { listen } = await import("@tauri-apps/api/event");
  return listen<T>(eventName, (event) => handler(event.payload));
}
