# Infinity Activity Bridge (Chrome / Edge MV3 Extension)

This optional Manifest V3 extension shares only the **active website hostname** (for example `github.com` or `youtube.com`) with your local Infinity desktop application over Chrome Native Messaging.

## Privacy Guarantees

- Only uses `tabs`, `idle`, `nativeMessaging`, `storage`, and `alarms` permissions.
- Reads only `new URL(tab.url).hostname` — never full URLs, query parameters, page titles, or page content.
- Incognito is explicitly disabled (`"incognito": "not_allowed"` and `tab.incognito` guard).
- Internal pages (`chrome://`, `edge://`, `about:`, `file://`) are ignored.
- Respects Infinity's local consent and pause state in real time.

## Setup (Unpacked Extension)

1. Open `chrome://extensions` (or `edge://extensions`) and enable **Developer mode**.
2. Click **Load unpacked** and select this `browser-extension` folder.
3. Copy the generated 32-character **Extension ID**.
4. Open Infinity -> **Activity** -> **Browser Extension Setup**, paste the Extension ID, and click **Register Native Host**.
