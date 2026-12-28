use serde::Serialize;
use std::sync::Mutex;
use tauri::State;

#[derive(Clone, Serialize)]
#[serde(rename_all = "camelCase")]
struct BackendConfig {
    base_url: String,
    token: String,
}

struct BackendState(Mutex<BackendConfig>);

/// Return the local backend address and the per-run API token.
/// The token is injected by the Python launcher through the environment and
/// stays in Rust memory; it is only handed to the trusted AgentHat webview.
#[tauri::command]
fn get_backend_config(state: State<'_, BackendState>) -> BackendConfig {
    state
        .0
        .lock()
        .expect("backend config lock poisoned")
        .clone()
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let base_url = std::env::var("AGENTHAT_BACKEND_URL")
        .unwrap_or_else(|_| "http://127.0.0.1:8756".to_string());
    let token = std::env::var("AGENTHAT_API_TOKEN").unwrap_or_default();

    tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .manage(BackendState(Mutex::new(BackendConfig { base_url, token })))
        .invoke_handler(tauri::generate_handler![get_backend_config])
        .run(tauri::generate_context!())
        .expect("error while running AgentHat");
}
