use crate::AppState;
use tauri::menu::{Menu, MenuItem, PredefinedMenuItem};
use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};
use tauri::{AppHandle, Manager};

pub fn toggle_main_window(app: &AppHandle) {
    if let Some(window) = app.get_webview_window("main") {
        if window.is_visible().unwrap_or(false) {
            let _ = window.hide();
        } else {
            let _ = window.show();
            let _ = window.unminimize();
            let _ = window.set_focus();
        }
    }
}

pub fn show_main_window(app: &AppHandle) {
    if let Some(window) = app.get_webview_window("main") {
        let _ = window.show();
        let _ = window.unminimize();
        let _ = window.set_focus();
    }
}

pub fn setup_tray(app: &AppHandle) -> tauri::Result<()> {
    let show_item = MenuItem::with_id(app, "show_hide", "Show / Hide Infinity", true, None::<&str>)?;
    let toggle_voice =
        MenuItem::with_id(app, "toggle_voice", "Pause / Resume Voice", true, None::<&str>)?;
    let toggle_monitoring = MenuItem::with_id(
        app,
        "toggle_monitoring",
        "Pause / Resume Monitoring",
        true,
        None::<&str>,
    )?;
    let ptt_item = MenuItem::with_id(app, "ptt", "Push-to-Talk", true, None::<&str>)?;
    let separator = PredefinedMenuItem::separator(app)?;
    let quit_item = MenuItem::with_id(app, "quit", "Quit Infinity", true, None::<&str>)?;

    let menu = Menu::with_items(
        app,
        &[
            &show_item,
            &toggle_voice,
            &toggle_monitoring,
            &ptt_item,
            &separator,
            &quit_item,
        ],
    )?;

    let mut builder = TrayIconBuilder::with_id("infinity-tray")
        .menu(&menu)
        .tooltip("Infinity")
        .show_menu_on_left_click(false)
        .on_menu_event(|app, event| match event.id.as_ref() {
            "show_hide" => toggle_main_window(app),
            "toggle_voice" => {
                let handle = app.clone();
                std::thread::spawn(move || {
                    let state = handle.state::<AppState>();
                    let voice_state = state
                        .sidecar
                        .get_json("/api/v1/voice/state")
                        .ok()
                        .and_then(|v| v.get("state").and_then(|s| s.as_str()).map(String::from))
                        .unwrap_or_else(|| "standby".to_string());

                    let endpoint = match voice_state.as_str() {
                        "standby" | "stopped" | "error" => "/api/v1/voice/start",
                        "paused" => "/api/v1/voice/resume",
                        _ => "/api/v1/voice/pause",
                    };
                    let _ = state.sidecar.post_action(endpoint);
                });
            }
            "toggle_monitoring" => {
                let handle = app.clone();
                std::thread::spawn(move || {
                    let state = handle.state::<AppState>();
                    let status = state.sidecar.get_json("/api/v1/monitoring/status").ok();
                    let consent_granted = status
                        .as_ref()
                        .and_then(|v| v.get("consent_granted").and_then(|b| b.as_bool()))
                        .unwrap_or(false);
                    if !consent_granted {
                        return;
                    }
                    let paused = status
                        .as_ref()
                        .and_then(|v| v.get("paused").and_then(|b| b.as_bool()))
                        .unwrap_or(false);
                    let endpoint = if paused {
                        "/api/v1/monitoring/resume"
                    } else {
                        "/api/v1/monitoring/pause"
                    };
                    let _ = state.sidecar.post_action(endpoint);
                });
            }
            "ptt" => {
                let handle = app.clone();
                std::thread::spawn(move || {
                    let state = handle.state::<AppState>();
                    let _ = state.sidecar.post_action("/api/v1/voice/ptt");
                });
            }
            "quit" => {
                let state = app.state::<AppState>();
                state.sidecar.shutdown();
                app.exit(0);
            }
            _ => {}
        })
        .on_tray_icon_event(|tray, event| {
            if let TrayIconEvent::Click {
                button: MouseButton::Left,
                button_state: MouseButtonState::Up,
                ..
            } = event
            {
                show_main_window(tray.app_handle());
            }
        });

    if let Some(icon) = app.default_window_icon() {
        builder = builder.icon(icon.clone());
    }

    builder.build(app)?;
    Ok(())
}
