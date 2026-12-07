# Infinity — Future Scope & Improvement Backlog

> **Canonical Future Improvements & Suggestions Document**
> Last updated: 2026-12-07
>
> This document tracks **deferred upgrades, suggested enhancements, and experimental post-v1 ideas** that are intentionally not implemented yet. Core phased milestones remain tracked in [docs/implementation-roadmap.md](docs/implementation-roadmap.md). When an item here is implemented, update its status to **Completed** with the corresponding `CHANGE-XXX` ID rather than deleting history.

---

## Status Legend

- **Deferred (Approved):** Agreed improvement intentionally postponed until a later phase or time window.
- **Suggested:** Engineering or UX improvement proposed for future consideration.
- **Experimental:** Post-v1 / exploratory idea requiring further validation.
- **Completed:** Implemented and recorded in `CHANGELOG.md`.

---

## 1. Voice & Audio Pipeline

### `FS-001` — Train Custom `"Hey Infinity"` (`hey_infinity.onnx`) Wake-Word Model for `openWakeWord`
- **Status:** Deferred (Approved)
- **Target Phase:** Post-Phase 1 / Optional Upgrade
- **Current Interim Solution:** Silero VAD + `faster-whisper` (`large-v3-turbo`) keyword-gated wake mode (`"Infinity"` / `"Hey Infinity"`), chosen for immediate accuracy and zero extra storage/training.
- **Why Deferred / Why Valuable Later:**
  - `openWakeWord` does not ship a pretrained `"Hey Infinity"` model out of the box.
  - Training a custom `hey_infinity.onnx` (~200 KB) via `openWakeWord`'s Google Colab notebook (synthetic Piper voices + ~20–50 personal voice clips + negative background samples) provides ultra-low idle CPU (~2–4%) with zero GPU wakeups even in noisy rooms where people are talking continuously.
- **Implementation Notes:**
  - Drop the trained `hey_infinity.onnx` into `%LOCALAPPDATA%\Infinity\models\openwakeword\`.
  - Set `wake_word_engine = "openwakeword"` and `wake_word_model = "hey_infinity"` in `config.toml`.
  - Update `ModelManager.ensure_wake_word()` to skip remote download attempts for custom local `.onnx` wake models when the file is already present.

### `FS-002` — Acoustic Echo Cancellation (AEC) & Barge-In Support
- **Status:** Suggested
- **Target Phase:** Post-Phase 2
- **Description:** Allow interrupting Infinity while it is speaking (barge-in) and suppress speaker playback bleed into laptop microphones using lightweight local AEC (e.g., WebRTC APM or Windows WASAPI loopback reference).
- **Benefit:** Eliminates the need for post-TTS mic queue flushing and allows speaking over long AI replies.

### `FS-003` — Interactive Microphone & Wake-Word Calibration Wizard in Desktop UI
- **Status:** Completed (`CHANGE-005`)
- **Target Phase:** Phase 2 (Desktop UI)
- **Description:** Surfaced microphone device selection (`GET /api/v1/audio/devices`), interactive 3-second microphone/VAD/STT test (`POST /api/v1/audio/mic-test`), wake-word engine toggle (`stt` vs. `openwakeword`), VAD sensitivity and silence-end sliders, and compute/TTS selectors inside the Tauri Settings screen.

---

## 2. Automation & Desktop Integration

### `FS-004` — Automatic Discovery of Installed Windows Applications
- **Status:** Completed (`CHANGE-006`)
- **Target Phase:** Phase 3 (Extended Automation)
- **Description:** Implemented on-demand Windows Start Menu `.lnk` shortcut scanning (via `pywin32` `WScript.Shell`) and Microsoft Store AUMID discovery (`Get-StartApps`) in `backend/infinity/automation/app_discovery.py`, exposed via `GET /api/v1/apps/discover` and one-click import inside the Desktop Automation -> App Registry tab.

### `FS-005` — Teach-by-Demonstration Workflow Recording
- **Status:** Experimental
- **Target Phase:** Phase 9 (Advanced Agentic Capabilities)
- **Description:** Record a user's sequence of app launches, browser profiles, and folder openings into a reviewable, declarative workflow definition with explicit verification steps.

---

## 3. Productivity, Focus & Wellness

### `FS-006` — Optional Strict Application / Website Blocking Mode
- **Status:** Experimental
- **Target Phase:** Post-Phase 7
- **Description:** Complement the default non-punitive **Balanced Focus Mode** with an explicit opt-in "Strict Focus" mode during timed focus blocks (with clear override/emergency exit controls).

### `FS-007` — Adaptive Daily Schedule Optimization
- **Status:** Experimental
- **Target Phase:** Phase 9
- **Description:** Analyze local historical productivity, focus session completion, and manually logged sleep consistency to recommend optimal deep-work windows and break timing.

---

## 4. Packaging & Performance

### `FS-008` — Optional Quantized `int8_float16` CUDA Preset for Low-VRAM GPUs
- **Status:** Suggested
- **Target Phase:** Phase 10 (Release Packaging)
- **Description:** Expose a one-click memory preset (`large-v3-turbo` with `int8_float16` ~0.9 GB VRAM vs. `float16` ~1.6 GB VRAM vs. CPU `base.en` `int8`) for users with 4 GB VRAM laptops or tight RAM budgets.
