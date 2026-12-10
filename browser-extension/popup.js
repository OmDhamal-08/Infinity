async function renderStatus() {
  const data = await chrome.storage.local.get([
    "connected",
    "consent_granted",
    "monitoring_active",
    "current_domain",
    "last_error",
  ]);

  const connEl = document.getElementById("conn");
  const monEl = document.getElementById("mon");
  const domEl = document.getElementById("dom");
  const errEl = document.getElementById("err");

  if (data.connected) {
    connEl.textContent = "Connected";
    connEl.className = "value ok";
  } else {
    connEl.textContent = "Offline";
    connEl.className = "value warn";
  }

  if (!data.connected) {
    monEl.textContent = "Waiting for Infinity";
  } else if (!data.consent_granted) {
    monEl.textContent = "Consent required";
  } else if (data.monitoring_active) {
    monEl.textContent = "Active";
    monEl.className = "value ok";
  } else {
    monEl.textContent = "Paused";
    monEl.className = "value warn";
  }

  domEl.textContent = data.current_domain || "None";
  errEl.textContent = data.last_error && !data.connected ? String(data.last_error) : "";
}

void renderStatus();
