use serde::{Deserialize, Serialize};
use tauri::{AppHandle, Emitter, Manager, PhysicalPosition};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct NudgeAction {
    pub id: String,
    pub label: String,
    #[serde(default)]
    pub primary: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct NudgePayload {
    pub id: String,
    pub title: String,
    pub body: String,
    pub actions: Vec<NudgeAction>,
}

pub fn show_nudge_window(app: &AppHandle, payload: NudgePayload) -> Result<(), String> {
    let window = app
        .get_webview_window("nudge")
        .ok_or_else(|| "Nudge window is not configured.".to_string())?;

    if let Ok(Some(monitor)) = window.primary_monitor() {
        let work = monitor.work_area();
        let win_size = window.outer_size().unwrap_or(tauri::PhysicalSize {
            width: 368,
            height: 152,
        });
        let margin = 16i32;
        let x = work.position.x + (work.size.width as i32) - (win_size.width as i32) - margin;
        let y = work.position.y + (work.size.height as i32) - (win_size.height as i32) - margin;
        let _ = window.set_position(PhysicalPosition::new(x.max(0), y.max(0)));
    }

    window
        .emit("nudge:update", payload)
        .map_err(|err| format!("Failed to emit nudge payload: {err}"))?;
    window
        .show()
        .map_err(|err| format!("Failed to display nudge window: {err}"))?;
    Ok(())
}

pub fn dismiss_nudge_window(app: &AppHandle) -> Result<(), String> {
    if let Some(window) = app.get_webview_window("nudge") {
        window
            .hide()
            .map_err(|err| format!("Failed to hide nudge window: {err}"))?;
    }
    Ok(())
}

pub fn forward_nudge_action(
    app: &AppHandle,
    nudge_id: String,
    action_id: String,
) -> Result<(), String> {
    dismiss_nudge_window(app)?;
    if let Some(main_win) = app.get_webview_window("main") {
        let event_payload = serde_json::json!({
            "nudgeId": nudge_id,
            "actionId": action_id,
        });
        main_win
            .emit("nudge:action", event_payload)
            .map_err(|err| format!("Failed to forward nudge action: {err}"))?;
    }
    Ok(())
}
