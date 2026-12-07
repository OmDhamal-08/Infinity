mod nudge;
mod sidecar;
mod tray;

use nudge::{dismiss_nudge_window, forward_nudge_action, show_nudge_window, NudgePayload};
use sidecar::{BackendConnection, SidecarManager};
use std::sync::atomic::{AtomicBool, Ordering};
use tauri::{AppHandle, Manager, RunEvent, State, WindowEvent};
use tauri_plugin_autostart::{MacosLauncher, ManagerExt as AutostartExt};
use tauri_plugin_notification::NotificationExt;

pub struct AppState {
    pub sidecar: SidecarManager,
    pub minimize_to_tray: AtomicBool,
}

#[tauri::command]
fn get_backend_connection(state: State<'_, AppState>) -> Result<BackendConnection, String> {
    state.sidecar.connection()
}

#[tauri::command]
fn set_minimize_to_tray(state: State<'_, AppState>, enabled: bool) {
    state.minimize_to_tray.store(enabled, Ordering::Relaxed);
}

#[tauri::command]
fn show_nudge(app: AppHandle, payload: NudgePayload) -> Result<(), String> {
    show_nudge_window(&app, payload)
}

#[tauri::command]
fn dismiss_nudge(app: AppHandle) -> Result<(), String> {
    dismiss_nudge_window(&app)
}

#[tauri::command]
fn emit_nudge_action(app: AppHandle, nudge_id: String, action_id: String) -> Result<(), String> {
    forward_nudge_action(&app, nudge_id, action_id)
}

#[tauri::command]
fn send_os_notification(app: AppHandle, title: String, body: String) -> Result<(), String> {
    app.notification()
        .builder()
        .title(title)
        .body(body)
        .show()
        .map_err(|err| format!("OS notification failed: {err}"))
}

#[tauri::command]
fn get_autostart_enabled(app: AppHandle) -> Result<bool, String> {
    app.autolaunch()
        .is_enabled()
        .map_err(|err| format!("Autostart check failed: {err}"))
}

#[tauri::command]
fn set_autostart_enabled(app: AppHandle, enabled: bool) -> Result<bool, String> {
    if enabled {
        app.autolaunch()
            .enable()
            .map_err(|err| format!("Failed to enable autostart: {err}"))?;
    } else {
        app.autolaunch()
            .disable()
            .map_err(|err| format!("Failed to disable autostart: {err}"))?;
    }
    app.autolaunch()
        .is_enabled()
        .map_err(|err| format!("Autostart verification failed: {err}"))
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            tray::show_main_window(app);
        }))
        .plugin(tauri_plugin_autostart::init(
            MacosLauncher::LaunchAgent,
            None,
        ))
        .plugin(tauri_plugin_notification::init())
        .manage(AppState {
            sidecar: SidecarManager::new(),
            minimize_to_tray: AtomicBool::new(true),
        })
        .setup(|app| {
            tray::setup_tray(app.handle())?;

            let resource_dir = app.path().resource_dir().ok();
            let state = app.state::<AppState>();
            if let Err(err) = state.sidecar.start(resource_dir) {
                eprintln!("Failed to start Infinity Python sidecar: {err}");
            }
            Ok(())
        })
        .on_window_event(|window, event| {
            if window.label() == "main" {
                if let WindowEvent::CloseRequested { api, .. } = event {
                    let state = window.state::<AppState>();
                    if state.minimize_to_tray.load(Ordering::Relaxed) {
                        api.prevent_close();
                        let _ = window.hide();
                    }
                }
            }
        })
        .invoke_handler(tauri::generate_handler![
            get_backend_connection,
            set_minimize_to_tray,
            show_nudge,
            dismiss_nudge,
            emit_nudge_action,
            send_os_notification,
            get_autostart_enabled,
            set_autostart_enabled,
        ])
        .build(tauri::generate_context!())
        .expect("error while building Infinity desktop shell");

    app.run(|app_handle, event| {
        if let RunEvent::Exit = event {
            let state = app_handle.state::<AppState>();
            state.sidecar.shutdown();
        }
    });
}
