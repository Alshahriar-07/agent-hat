# Changelog

All notable project changes should be recorded here in reverse chronological order. Follow the format below.

## [2026-12-28] — AgentHat v0.1.0 development build (M0–M6)

### Added
- Python launcher package `agenthat/launcher/` (`dev.py`, `preflight.py`, `ports.py`, `process.py`): preflight checks, free-port picker (default 8756), per-run bearer token, backend subprocess supervision with bounded restart, Tauri dev process launch, tree-kill cleanup on exit.
- FastAPI backend under `agenthat/backend/`: config, stdlib SQLite with numbered migrations (`migrations/0001_init.sql`), error envelope, auth middleware, CORS for Tauri/dev origins, `/health`, `/api/system/info`, `/api/system/shutdown`.
- Security layer: `security/auth.py`, `security/paths.py`, `security/scope.py` (normalize/evaluate/validate; deny wins; wildcard apex needs review; unconfirmed fails closed), `security/policy.py`, `security/vault.py` (OS keyring vault + memory vault for tests).
- Provider adapters (`agenthat/backend/providers/`): OpenAI-compatible (OpenAI, DeepSeek, OpenRouter, Groq, llama.cpp, custom), Anthropic, Gemini, Ollama; provider profiles, credentials in vault, connection test, model listing, model defaults and per-role assignments.
- Agent orchestrator (`agents/orchestrator.py`): JSON plan, tool loop through the policy broker, approval checkpoints, pause/resume/cancel, SSE event stream, restart recovery, audit/activity events.
- Tool registry and broker (`tools/registry.py`, `services/broker.py`): built-in tools plus external allowlist (nmap, subfinder, httpx, nuclei) with fixed templates, per-project enablement (disabled by default), per-run approval, destructive operations denied.
- Services and routers for projects (scope versions, notes, activity), observations (+import), findings (user-only “Confirmed by User”), evidence (SHA-256 ingest, verify, preview, download, derived, import), reports (Markdown + PDF via fpdf2, review before export), terminal (pywinpty ConPTY with pipe fallback), browser sessions/history, settings, audit events.
- Frontend (React 19 + TypeScript + Vite) with HashRouter and 12 workspaces: Overview, Projects + project detail (Scope/Notes/Activity/Settings), Agent, Recon, Browser, Terminal, Tools, Findings, Evidence, Reports, Providers, Settings; API client with in-memory token, SSE stream helper, toasts, modals, xterm.js terminal view, iframe browser slot.
- Tauri 2 shell in `frontend/src-tauri/`: `get_backend_config` command, window config (1440x900, min 1024x700), capabilities, opener plugin, generated icons.
- Backend test suite (`tests/`, 94 tests) and frontend Vitest suite (7 files, 14 tests).
- Documentation: `README.md`, research notes in `PLAN/RESEARCH/` (product/competitor, technical, licensing), updated `TRACE.md` and `PROJECT_BRAIN.md`.

### Changed
- `python -m agenthat` now runs preflight, starts the backend on 127.0.0.1 and opens the native Tauri window; closing the window stops backend and frontend processes.
- Preflight checks module `fpdf` (package `fpdf2`) instead of non-existent module name `fpdf2`.
- `.gitignore` now excludes Python caches, `frontend/node_modules`, `frontend/dist`, `frontend/src-tauri/target`, `frontend/src-tauri/gen`, and local SQLite files.
- Added `agenthat/backend/providers/__init__.py`; removed unused `frontend/src/pages/Placeholder.tsx`.

### Fixed
- PDF generation in `services/reports.py` (fpdf2 cursor advance `new_x="LMARGIN", new_y="NEXT"`).
- TypeScript build error: added `mode` to `TerminalSessionInfo` in `frontend/src/lib/types.ts`.
- Frontend tests: mocks now cover pages loading before project selection; ambiguous text query fixed.

### Tests
- `python -m pytest tests -q` — PASS (94 passed).
- `cd frontend && npm run build` — PASS (exit 0).
- `cd frontend && npx vitest run` — PASS (7 files, 14 tests).
- `cd frontend/src-tauri && cargo check` — PASS (exit 0).
- Manual `python -m agenthat` — PASS: native window “AgentHat” opened (agenthat.exe + WebView2), `/health` OK on 127.0.0.1:8756; closing the window gave `[agenthat] Stopped (exit code 0).`, EXIT=0, ports 1420/8756 closed, no AgentHat leftover processes; grep found no token or bearer strings in data dir or launcher log.

### Notes
- Source launch only. No EXE/installer/packaging yet; `tauri.conf.json` bundle is disabled.
- Provider tests use mocked HTTP endpoints; no live provider key was used in verification.
- Frontend pages were verified by build and unit tests, not by page-by-page visual inspection in the running window.
- External tools are restricted by allowlist, fixed templates, approval, and audit; OS-level container/VM isolation is future work.
- Browser workspace uses a sandboxed iframe slot; a native Tauri child webview and intercepting proxy are future work.
- Earlier git commits tracked `__pycache__` files; clean them from the index in a future commit.

## [Unreleased]

### Added
- Initial AgentHat project blueprint and planning documentation bundle.
- Root project memory and implementation-tracking documents.

### Changed
- Established the product direction as an AI-first, multi-provider cybersecurity research workstation for authorized bug bounty and security research.

### Fixed
- N/A

### Verification
- Documentation structure reviewed for consistency.
- No application code was available in this planning bundle; implementation tests have not been run.

---

## Required entry format for future updates

For every meaningful coding session, add a dated section at the top:

```md
## [YYYY-MM-DD] — Short change title

### Added
- ...

### Changed
- ...

### Fixed
- ...

### Tests
- `command` — PASS/FAIL (include a short result)

### Notes
- Known limitations, migration notes, or follow-up work.
```

Do not delete older entries. Do not write vague claims such as “improved everything”. Mention actual files/modules and actual verification.
