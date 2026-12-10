const HOST_NAME = "com.infinity.activity";
const HEARTBEAT_ALARM = "infinity-domain-heartbeat";

let nativePort = null;
let lastDomain = null;

function detectBrowserName() {
  return navigator.userAgent.includes("Edg/") ? "edge" : "chrome";
}

function extractSafeHostname(rawUrl, isIncognito) {
  if (isIncognito || !rawUrl) return null;
  try {
    const parsed = new URL(rawUrl);
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
      return null;
    }
    return parsed.hostname ? parsed.hostname.toLowerCase() : null;
  } catch {
    return null;
  }
}

async function saveState(patch) {
  await chrome.storage.local.set({
    ...patch,
    updated_at: new Date().toISOString(),
  });
}

function ensurePort() {
  if (nativePort) return nativePort;
  try {
    const port = chrome.runtime.connectNative(HOST_NAME);
    port.onMessage.addListener((reply) => {
      void saveState({
        connected: Boolean(reply && reply.reason !== "infinity_not_running"),
        consent_granted: Boolean(reply?.consent_granted),
        monitoring_active: Boolean(reply?.monitoring_active),
        last_error: reply?.reason || reply?.error || null,
      });
    });
    port.onDisconnect.addListener(() => {
      const err = chrome.runtime.lastError?.message || "Disconnected from Infinity";
      nativePort = null;
      void saveState({
        connected: false,
        monitoring_active: false,
        last_error: err,
      });
    });
    nativePort = port;
    return port;
  } catch (err) {
    nativePort = null;
    void saveState({
      connected: false,
      monitoring_active: false,
      last_error: String(err),
    });
    return null;
  }
}

function sendEvent(payload) {
  const port = ensurePort();
  if (!port) return;
  try {
    port.postMessage(payload);
  } catch (err) {
    nativePort = null;
    void saveState({
      connected: false,
      monitoring_active: false,
      last_error: String(err),
    });
  }
}

async function syncActiveTab() {
  try {
    const win = await chrome.windows.getLastFocused({ populate: false });
    if (!win || !win.focused) {
      if (lastDomain !== null) {
        lastDomain = null;
        sendEvent({ type: "domain_inactive", browser: detectBrowserName() });
        await saveState({ current_domain: null });
      }
      return;
    }

    const tabs = await chrome.tabs.query({ active: true, windowId: win.id });
    const tab = tabs[0];
    const domain = tab ? extractSafeHostname(tab.url, tab.incognito) : null;

    if (!domain) {
      if (lastDomain !== null) {
        lastDomain = null;
        sendEvent({ type: "domain_inactive", browser: detectBrowserName() });
        await saveState({ current_domain: null });
      }
      return;
    }

    lastDomain = domain;
    sendEvent({
      type: "domain_heartbeat",
      domain,
      browser: detectBrowserName(),
    });
    await saveState({ current_domain: domain });
  } catch {
    // Ignore transient tab query errors while windows close.
  }
}

chrome.runtime.onInstalled.addListener(() => {
  chrome.idle.setDetectionInterval(60);
  chrome.alarms.create(HEARTBEAT_ALARM, { periodInMinutes: 0.5 });
  void syncActiveTab();
});

chrome.runtime.onStartup.addListener(() => {
  chrome.idle.setDetectionInterval(60);
  chrome.alarms.create(HEARTBEAT_ALARM, { periodInMinutes: 0.5 });
  void syncActiveTab();
});

chrome.tabs.onActivated.addListener(() => {
  void syncActiveTab();
});

chrome.tabs.onUpdated.addListener((_tabId, changeInfo, tab) => {
  if (tab.active && changeInfo.url) {
    void syncActiveTab();
  }
});

chrome.windows.onFocusChanged.addListener((windowId) => {
  if (windowId === chrome.windows.WINDOW_ID_NONE) {
    lastDomain = null;
    sendEvent({ type: "domain_inactive", browser: detectBrowserName() });
    void saveState({ current_domain: null });
    return;
  }
  void syncActiveTab();
});

chrome.idle.onStateChanged.addListener((state) => {
  if (state === "active") {
    void syncActiveTab();
  } else {
    lastDomain = null;
    sendEvent({ type: "domain_inactive", browser: detectBrowserName() });
    void saveState({ current_domain: null });
  }
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === HEARTBEAT_ALARM) {
    void syncActiveTab();
  }
});
