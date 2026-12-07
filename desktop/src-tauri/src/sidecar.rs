use rand::rngs::OsRng;
use rand::RngCore;
use serde::{Deserialize, Serialize};
use std::io::{BufRead, BufReader, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::{mpsc, Mutex};
use std::time::{Duration, Instant};

const READY_PREFIX: &str = "INFINITY_READY ";
const STARTUP_TIMEOUT: Duration = Duration::from_secs(20);

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BackendConnection {
    pub base_url: String,
    pub ws_url: String,
    pub token: String,
    pub port: u16,
}

#[derive(Debug, Deserialize)]
struct ReadyPayload {
    host: String,
    port: u16,
}

#[cfg(windows)]
struct JobObject {
    handle: windows_sys::Win32::Foundation::HANDLE,
}

#[cfg(windows)]
unsafe impl Send for JobObject {}

#[cfg(windows)]
impl JobObject {
    fn create_kill_on_close() -> Option<Self> {
        use std::mem::{size_of, zeroed};
        use windows_sys::Win32::Foundation::CloseHandle;
        use windows_sys::Win32::System::JobObjects::{
            CreateJobObjectW, JobObjectExtendedLimitInformation, SetInformationJobObject,
            JOBOBJECT_EXTENDED_LIMIT_INFORMATION, JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE,
        };

        unsafe {
            let handle = CreateJobObjectW(std::ptr::null(), std::ptr::null());
            if handle.is_null() {
                return None;
            }
            let mut info: JOBOBJECT_EXTENDED_LIMIT_INFORMATION = zeroed();
            info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
            let ok = SetInformationJobObject(
                handle,
                JobObjectExtendedLimitInformation,
                (&info as *const JOBOBJECT_EXTENDED_LIMIT_INFORMATION).cast(),
                size_of::<JOBOBJECT_EXTENDED_LIMIT_INFORMATION>() as u32,
            );
            if ok == 0 {
                CloseHandle(handle);
                return None;
            }
            Some(Self { handle })
        }
    }

    fn assign_child(&self, child: &Child) {
        use std::os::windows::io::AsRawHandle;
        use windows_sys::Win32::System::JobObjects::AssignProcessToJobObject;
        unsafe {
            let _ = AssignProcessToJobObject(self.handle, child.as_raw_handle());
        }
    }
}

#[cfg(windows)]
impl Drop for JobObject {
    fn drop(&mut self) {
        use windows_sys::Win32::Foundation::CloseHandle;
        unsafe {
            CloseHandle(self.handle);
        }
    }
}

struct RunningSidecar {
    child: Child,
    connection: BackendConnection,
    #[cfg(windows)]
    _job: Option<JobObject>,
}

pub struct SidecarManager {
    inner: Mutex<Option<RunningSidecar>>,
}

impl Default for SidecarManager {
    fn default() -> Self {
        Self::new()
    }
}

impl SidecarManager {
    pub fn new() -> Self {
        Self {
            inner: Mutex::new(None),
        }
    }

    pub fn connection(&self) -> Result<BackendConnection, String> {
        let guard = self.inner.lock().map_err(|_| "Sidecar lock poisoned".to_string())?;
        guard
            .as_ref()
            .map(|running| running.connection.clone())
            .ok_or_else(|| "Infinity backend sidecar is not running.".to_string())
    }

    pub fn start(&self, resource_dir: Option<PathBuf>) -> Result<BackendConnection, String> {
        let mut guard = self.inner.lock().map_err(|_| "Sidecar lock poisoned".to_string())?;
        if let Some(running) = guard.as_ref() {
            return Ok(running.connection.clone());
        }

        let token = generate_token();
        let (program, args, work_dir) = resolve_sidecar_command(resource_dir.as_deref())?;

        let mut cmd = Command::new(&program);
        cmd.args(&args)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit());

        if let Some(dir) = work_dir {
            cmd.current_dir(dir);
        }

        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            const CREATE_NO_WINDOW: u32 = 0x0800_0000;
            cmd.creation_flags(CREATE_NO_WINDOW);
        }

        let mut child = cmd
            .spawn()
            .map_err(|err| format!("Failed to spawn Infinity backend ({program:?}): {err}"))?;

        #[cfg(windows)]
        let job = {
            let job_obj = JobObject::create_kill_on_close();
            if let Some(ref j) = job_obj {
                j.assign_child(&child);
            }
            job_obj
        };

        if let Some(mut stdin) = child.stdin.take() {
            writeln!(stdin, "{token}")
                .map_err(|err| format!("Failed to send bearer token to sidecar: {err}"))?;
            stdin
                .flush()
                .map_err(|err| format!("Failed to flush sidecar stdin: {err}"))?;
        }

        let stdout = child
            .stdout
            .take()
            .ok_or_else(|| "Failed to capture sidecar stdout.".to_string())?;

        let (tx, rx) = mpsc::channel::<Result<ReadyPayload, String>>();
        std::thread::spawn(move || {
            let reader = BufReader::new(stdout);
            for line_res in reader.lines() {
                match line_res {
                    Ok(line) => {
                        if let Some(payload) = parse_ready_line(&line) {
                            let _ = tx.send(Ok(payload));
                            return;
                        }
                    }
                    Err(err) => {
                        let _ = tx.send(Err(format!("Error reading sidecar stdout: {err}")));
                        return;
                    }
                }
            }
            let _ = tx.send(Err(
                "Backend sidecar exited before reporting INFINITY_READY.".to_string(),
            ));
        });

        let ready = match rx.recv_timeout(STARTUP_TIMEOUT) {
            Ok(Ok(payload)) => payload,
            Ok(Err(err)) => {
                let _ = child.kill();
                return Err(err);
            }
            Err(_) => {
                let _ = child.kill();
                return Err("Timed out waiting for Infinity backend to start.".to_string());
            }
        };

        let connection = BackendConnection {
            base_url: format!("http://{}:{}", ready.host, ready.port),
            ws_url: format!("ws://{}:{}/api/v1/events", ready.host, ready.port),
            token,
            port: ready.port,
        };

        verify_health(&connection).inspect_err(|_| {
            let _ = child.kill();
        })?;

        *guard = Some(RunningSidecar {
            child,
            connection: connection.clone(),
            #[cfg(windows)]
            _job: job,
        });

        Ok(connection)
    }

    pub fn post_action(&self, path: &str) -> Result<serde_json::Value, String> {
        let conn = self.connection()?;
        let url = format!("{}{}", conn.base_url, path);
        let resp = ureq::post(&url)
            .set("Authorization", &format!("Bearer {}", conn.token))
            .timeout(Duration::from_secs(5))
            .call()
            .map_err(|err| format!("Backend action {path} failed: {err}"))?;
        resp.into_json::<serde_json::Value>()
            .map_err(|err| format!("Invalid JSON from {path}: {err}"))
    }

    pub fn get_json(&self, path: &str) -> Result<serde_json::Value, String> {
        let conn = self.connection()?;
        let url = format!("{}{}", conn.base_url, path);
        let resp = ureq::get(&url)
            .set("Authorization", &format!("Bearer {}", conn.token))
            .timeout(Duration::from_secs(5))
            .call()
            .map_err(|err| format!("Backend GET {path} failed: {err}"))?;
        resp.into_json::<serde_json::Value>()
            .map_err(|err| format!("Invalid JSON from {path}: {err}"))
    }

    pub fn shutdown(&self) {
        let running = match self.inner.lock() {
            Ok(mut guard) => guard.take(),
            Err(_) => None,
        };

        let Some(mut running) = running else {
            return;
        };

        let shutdown_url = format!("{}/api/v1/shutdown", running.connection.base_url);
        let _ = ureq::post(&shutdown_url)
            .set("Authorization", &format!("Bearer {}", running.connection.token))
            .timeout(Duration::from_secs(2))
            .call();

        let deadline = Instant::now() + Duration::from_secs(3);
        while Instant::now() < deadline {
            if let Ok(Some(_)) = running.child.try_wait() {
                return;
            }
            std::thread::sleep(Duration::from_millis(50));
        }

        let _ = running.child.kill();
        let _ = running.child.wait();
    }
}

impl Drop for SidecarManager {
    fn drop(&mut self) {
        self.shutdown();
    }
}

pub fn generate_token() -> String {
    let mut bytes = [0u8; 32];
    OsRng.fill_bytes(&mut bytes);
    let mut hex = String::with_capacity(64);
    for byte in bytes {
        hex.push_str(&format!("{byte:02x}"));
    }
    hex
}

fn parse_ready_line(line: &str) -> Option<ReadyPayload> {
    let json_part = line.trim().strip_prefix(READY_PREFIX)?;
    serde_json::from_str::<ReadyPayload>(json_part).ok()
}

fn verify_health(conn: &BackendConnection) -> Result<(), String> {
    let url = format!("{}/api/v1/health", conn.base_url);
    let resp = ureq::get(&url)
        .set("Authorization", &format!("Bearer {}", conn.token))
        .timeout(Duration::from_secs(5))
        .call()
        .map_err(|err| format!("Backend health check failed: {err}"))?;
    if resp.status() != 200 {
        return Err(format!("Backend health returned status {}", resp.status()));
    }
    Ok(())
}

fn resolve_sidecar_command(
    resource_dir: Option<&Path>,
) -> Result<(PathBuf, Vec<String>, Option<PathBuf>), String> {
    let serve_args = vec![
        "serve".to_string(),
        "--host".to_string(),
        "127.0.0.1".to_string(),
        "--port".to_string(),
        "0".to_string(),
        "--token-stdin".to_string(),
        "--no-console-log".to_string(),
    ];

    if let Ok(dev_python) = std::env::var("INFINITY_DEV_PYTHON") {
        let py_path = PathBuf::from(dev_python);
        if py_path.exists() {
            let mut args = vec!["-m".to_string(), "infinity".to_string()];
            args.extend(serve_args);
            return Ok((py_path, args, None));
        }
    }

    if let Some(res_dir) = resource_dir {
        let bundled_exe = res_dir.join("backend").join("infinity-backend.exe");
        if bundled_exe.exists() {
            let dir = bundled_exe.parent().map(Path::to_path_buf);
            return Ok((bundled_exe, serve_args, dir));
        }
    }

    // Development fallback: locate backend/.venv/Scripts/python.exe from repo layout.
    let manifest_dir = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    if let Some(repo_root) = manifest_dir.parent().and_then(Path::parent) {
        let dev_venv = repo_root
            .join("backend")
            .join(".venv")
            .join("Scripts")
            .join("python.exe");
        if dev_venv.exists() {
            let mut args = vec!["-m".to_string(), "infinity".to_string()];
            args.extend(serve_args);
            return Ok((dev_venv, args, Some(repo_root.join("backend"))));
        }
    }

    Err(
        "Unable to locate Infinity Python sidecar (expected bundled resources/backend/infinity-backend.exe or backend/.venv/Scripts/python.exe)."
            .to_string(),
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn token_is_64_hex_chars_and_unique() {
        let first = generate_token();
        let second = generate_token();
        assert_eq!(first.len(), 64);
        assert!(first.chars().all(|c| c.is_ascii_hexdigit()));
        assert_ne!(first, second);
    }

    #[test]
    fn parses_ready_handshake_line() {
        let parsed = parse_ready_line(r#"INFINITY_READY {"host": "127.0.0.1", "port": 51234}"#)
            .expect("should parse valid ready line");
        assert_eq!(parsed.host, "127.0.0.1");
        assert_eq!(parsed.port, 51234);
        assert!(parse_ready_line("INFO random log line").is_none());
        assert!(parse_ready_line("INFINITY_READY {broken}").is_none());
    }
}
