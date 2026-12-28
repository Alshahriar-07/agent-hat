# AgentHat Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the complete AgentHat native desktop cybersecurity research workstation across six milestones, launched by `python -m agenthat`.

**Architecture:** Tauri 2 Rust shell with a React + TypeScript + Vite UI; FastAPI backend as a Python child process owned by the Python launcher; SQLite + project workspace files; provider adapters over httpx; policy/scope engine outside the model.

**Tech Stack:** Python 3.12 (FastAPI, uvicorn, pydantic v2, httpx, keyring, fpdf2, pytest), React 19 + TypeScript + Vite 8 + react-router-dom + xterm.js, Tauri 2 (Rust, MSVC toolchain).

**Spec:** `docs/superpowers/specs/2026-12-28-agenthat-design.md`

## Global Constraints

- Entry command is `python -m agenthat`; it must open the native Tauri window, never a browser.
- No EXE/installer/packaging work. No release build.
- Backend binds 127.0.0.1 only and requires `Authorization: Bearer <token>` on every `/api/*` request except `/health`.
- Token: random per run, passed to backend by env (`AGENTHAT_API_TOKEN`), never in argv, never logged, never in localStorage/sessionStorage/IndexedDB.
- Secrets only in Windows Credential Manager through the vault; never in DB, logs, exports, or API responses.
- Scope engine is pure, deterministic, fail-closed; model output never executes directly; tool requests are structured objects.
- User-only transition to finding status `Confirmed by User`.
- `CHANGELOG.md`, `TRACE.md` updated after each milestone; `PROJECT_BRAIN.md` only for durable changes.
- Windows-first; paths use pathlib; no `shell=True` with model data; tree-kill child processes on Windows.
- No git repository exists; commit steps are skipped unless the user asks to init one.

## Review Focus

- Backend crashes or restarts: launcher restarts it up to 3 times (1 s, 2 s, 5 s backoff), UI shows offline/reconnect state, no orphan processes.
- Ctrl+C or window close during a task: no leftover python/node/cargo processes; task state not left `running` after restart.
- Malformed or hostile input: bad scope strings, `../` filenames, oversized evidence, XSS-like titles, provider returning garbage JSON.
- Provider edge cases: missing key, invalid key (401/403), timeout, 429, 500, empty stream, non-JSON body, models that do not support native tool calls.
- Out-of-scope or destructive tool requests from the model: must be denied/held for approval and audited, never executed.

---

## Task 1 (M0): Python package, backend core, launcher

**Files:**
- Create: `pyproject.toml`, `requirements.txt`, `agenthat/__init__.py`, `agenthat/__main__.py`, `agenthat/cli.py`
- Create: `agenthat/backend/__init__.py`, `agenthat/backend/config.py`, `agenthat/backend/db.py`, `agenthat/backend/migrations/__init__.py`, `agenthat/backend/migrations/0001_init.sql`, `agenthat/backend/security/__init__.py`, `agenthat/backend/security/auth.py`, `agenthat/backend/app.py`, `agenthat/backend/__main__.py`
- Create: `agenthat/launcher/__init__.py`, `agenthat/launcher/ports.py`, `agenthat/launcher/preflight.py`, `agenthat/launcher/process.py`, `agenthat/launcher/dev.py`
- Test: `tests/conftest.py`, `tests/test_config.py`, `tests/test_auth.py`, `tests/test_launcher.py`

**Interfaces:**
- `config.Settings(data_dir: Path, host: str, port: int, api_token: str, dev_mode: bool)`; `config.load_settings() -> Settings`; `config.get_settings()` FastAPI dependency.
- `app.create_app(settings: Settings | None = None) -> FastAPI`; `/health` returns `{"status":"ok","version":...,"name":"AgentHat"}`; `/api/system/info` returns `{"version","data_dir","dev_mode"}`; `/api/system/shutdown` sets shutdown flag.
- `auth.require_token(request, settings)` dependency using `hmac.compare_digest` on `Authorization: Bearer`.
- `ports.find_free_port(preferred: int, host="127.0.0.1") -> int`.
- `preflight.run_preflight() -> list[CheckResult]` with `CheckResult(name, ok, detail, fix)`.
- `process.CommandTree` with `start(args, cwd, env)`, `terminate()`, `wait()`, `read_output(prefix)`.
- `dev.run(port: int | None, no_launch: bool, backend_only: bool) -> int`.
- CLI: `python -m agenthat [--port N] [--backend-only] [--no-launch]`.

**Steps:**
- [ ] Write failing tests: `test_load_settings_defaults_to_localappdata`, `test_token_required_on_api_not_health`, `test_wrong_token_is_401`, `test_find_free_port_skips_busy`, `test_preflight_reports_missing_node`.
- [ ] Implement config/db (WAL, migrations), auth, app factory, launcher modules, CLI.
- [ ] Verify: `pytest tests/test_config.py tests/test_auth.py tests/test_launcher.py -q` and `python -m agenthat --backend-only --port 8757` then `curl` `/health` with and without token.

## Task 2 (M0): Frontend shell + Tauri 2 project

**Files:**
- Create: `frontend/package.json`, `vite.config.ts` (port 1420, strictPort, proxy none), `tsconfig.json`, `index.html`, `src/main.tsx`, `src/App.tsx`, `src/router.tsx`
- Create: `src/lib/bridge.ts`, `src/lib/api.ts`, `src/state/BackendContext.tsx`, `src/styles/tokens.css`, `src/styles/base.css`, `src/components/AppShell.tsx`, `Sidebar.tsx`, `TopBar.tsx`, `StatusBadge.tsx`
- Create: `frontend/src-tauri/Cargo.toml`, `build.rs`, `tauri.conf.json`, `capabilities/default.json`, `src/main.rs`, `src/lib.rs`, `icons/*` (generated from `assets/`)
- Test: `frontend/src/lib/api.test.ts`

**Interfaces:**
- Rust command `get_backend_config() -> { baseUrl: string, token: string }` reading env `AGENTHAT_BACKEND_URL`, `AGENTHAT_API_TOKEN`.
- `bridge.getBackendConfig()`; `api.request<T>(path, init?)`, `api.ApiError`, `api.openEventStream(path, onEvent, signal)`; token held in module variable only.
- `AppShell` renders sidebar + top bar + `<Outlet/>`; `/` → `/overview`.

**Steps:**
- [ ] Create Vite React TS app manually; install deps (`react`, `react-dom`, `react-router-dom`, `@tauri-apps/api`, dev `vite`, `@vitejs/plugin-react`, `typescript`, `@tauri-apps/cli`, `vitest`, `@testing-library/react`, `jsdom`).
- [ ] Generate Tauri icons from `assets/icon.png` with `npx tauri icon`.
- [ ] Implement bridge/api/context/shell + placeholder pages for all 12 routes.
- [ ] Verify: `npm run build` in `frontend/`; `cd frontend/src-tauri && cargo check`; then `python -m agenthat` opens the native window and shows backend ready.

## Task 3 (M1): Database, projects, notes, scope engine, audit, settings

**Files:**
- Create: `agenthat/backend/security/scope.py`, `paths.py`, `agenthat/backend/services/repo.py` (shared DB helpers), `projects.py`, `audit.py`
- Create: `agenthat/backend/routers/projects.py`, `audit.py`, `settings.py`
- Create: `notifications`/error envelope in `app.py` (exception handler)
- Test: `tests/test_scope.py`, `tests/test_projects_api.py`, `tests/test_audit.py`

**Interfaces:**
- `scope.normalize_target(raw) -> NormalizedTarget | None`; `scope.evaluate(scope: ScopeRules, target) -> ScopeDecision(decision, code, reason)`; `ScopeRules(allow: list[str], deny: list[str], constraints: dict)`.
- `paths.safe_join(base, *parts) -> Path` raises `PathTraversalError`; `paths.safe_filename(name) -> str`.
- API: `GET/POST /api/projects`, `GET/PATCH/DELETE /api/projects/{id}`, `POST /api/projects/{id}/archive`, `GET/POST /api/projects/{id}/notes`, `PATCH/DELETE /api/notes/{id}`, `GET/POST /api/projects/{id}/scope/versions`, `POST /api/projects/{id}/scope/versions/{vid}/confirm`, `GET /api/audit/events?project_id=`, `GET/PUT /api/settings`.

**Steps:**
- [ ] Tests for scope: allow exact host, deny wins, wildcard subdomain, apex not matched by wildcard, IP/CIDR, URL normalization, malformed → deny, no confirmed scope → deny, needs_review for ambiguous.
- [ ] Tests for projects API: create → list → get → patch → archive → delete with `confirm=true`, notes CRUD, scope version confirm creates audit event.
- [ ] Implement + verify `pytest tests/test_scope.py tests/test_projects_api.py tests/test_audit.py -q`.

## Task 4 (M1): Projects page + Overview page wiring

**Files:**
- Create: `frontend/src/pages/ProjectsPage.tsx`, `ProjectDetail.tsx`, `OverviewPage.tsx`, `src/components/EmptyState.tsx`, `ErrorState.tsx`, `Skeleton.tsx`, `Modal.tsx`, `Toast.tsx`, `ScopeEditor.tsx`
- Test: `frontend/src/pages/ProjectsPage.test.tsx`

**Steps:**
- [ ] Projects list/create dialog, detail tabs (Overview, Scope, Notes, Activity, Settings), scope editor with confirm.
- [ ] Overview: current project summary, recent activity, provider readiness, recent findings, Open Agent button.
- [ ] Verify: `npm run build` + `npx vitest run`.

## Task 5 (M2): Credential vault + providers

**Files:**
- Create: `agenthat/backend/security/vault.py`, `agenthat/backend/providers/base.py`, `openai_compat.py`, `anthropic.py`, `gemini.py`, `ollama.py`, `registry.py`, `agenthat/backend/services/providers.py`, `agenthat/backend/routers/providers.py`
- Test: `tests/test_vault.py`, `tests/test_providers.py`, `tests/test_providers_api.py`, `tests/test_model_assignments.py`

**Interfaces:**
- `vault.CredentialVault` protocol (`set/get/delete`); `KeyringVault(service="AgentHat")`; `MemoryVault` for tests; `vault.get_vault()`.
- `base.ProviderAdapter` with `async test_connection() -> ConnectionResult`, `async list_models() -> list[ModelInfo]`, `chat_stream(messages, model, params, tools=None) -> AsyncIterator[StreamEvent]`; `ProviderError(code, message, retryable)`.
- `registry.PROVIDER_TYPES` metadata + `create_adapter(provider_type, endpoint, api_key, metadata)`.
- API: `GET/POST /api/providers`, `GET/PATCH/DELETE /api/providers/{id}`, `PUT/DELETE /api/providers/{id}/credential`, `POST /api/providers/{id}/test`, `GET /api/providers/{id}/models`, `GET/PUT /api/model-assignments`, `GET/PUT /api/model-defaults`.

**Steps:**
- [ ] Tests with `httpx.MockTransport`: openai-compatible success stream, 401 invalid key, timeout, 500 outage, malformed body, missing key; anthropic stream; gemini stream; ollama tags; list models; credential never returned by API; delete profile removes vault entry.
- [ ] Implement adapters + service + API; verify `pytest tests/test_vault.py tests/test_providers.py tests/test_providers_api.py tests/test_model_assignments.py -q`.

## Task 6 (M2): Providers page

**Files:**
- Create: `frontend/src/pages/ProvidersPage.tsx`, `src/components/ProviderCard.tsx`, `ModelSelector.tsx`, `ConnectionStatus.tsx`, `src/lib/providers.ts`
- Test: `frontend/src/pages/ProvidersPage.test.tsx`

**Steps:**
- [ ] Profile list, add/edit dialog (type, endpoint, name, masked key input never re-shown), test connection button with status, default provider/model controls, per-agent role assignments.
- [ ] Verify: `npm run build` + `npx vitest run`.

## Task 7 (M3): Tool registry, policy gate, broker, built-in tools

**Files:**
- Create: `agenthat/backend/security/policy.py`, `agenthat/backend/tools/registry.py`, `detection.py`, `agenthat/backend/services/broker.py`, `agenthat/backend/routers/tools.py`
- Test: `tests/test_policy.py`, `tests/test_tool_broker.py`

**Interfaces:**
- `registry.BUILTIN_TOOLS`: `http_request`, `dns_lookup`, `save_observation`, `create_finding_draft`, `update_note`, `run_external_tool`; metadata `ToolSpec(name, description, risk_class, params_schema, requires_target, capabilities)`.
- `policy.evaluate(request: ToolRequest, spec: ToolSpec, scope: ScopeRules, enabled: set[str]) -> PolicyDecision(allowed, approval_required, code, reason)`.
- `broker.ToolBroker.execute(request, project_id, task_id, step_id) -> ToolResult`; records `tool_runs` + audit; raises `PolicyDenied`.
- `detection.detect_external_tools() -> list[ToolInfo]` for allowlist `[nmap, subfinder, httpx, nuclei, whoami]` (name, path, version).

**Steps:**
- [ ] Tests: out-of-scope target denied before execution; disabled tool denied; `run_external_tool` requires approval; denied actions never call executor (spy); http_request rejects non-GET/HEAD by default; dns_lookup on in-scope host works with mock; save_observation creates row; timeout kills tree.
- [ ] Implement + verify `pytest tests/test_policy.py tests/test_tool_broker.py -q`.

## Task 8 (M3): Agent orchestrator, events, approvals, pause/resume/cancel

**Files:**
- Create: `agenthat/backend/agents/orchestrator.py`, `roles.py`, `context.py`, `prompts.py`, `events.py` (in-memory pub/sub + persistence), `agenthat/backend/routers/agent.py`
- Test: `tests/test_agent_lifecycle.py`, `tests/test_agent_approval.py`, `tests/test_agent_events.py`

**Interfaces:**
- `AgentService(app_state)` methods: `create_task(project_id, prompt) -> Task`, `start(task_id)`, `pause(task_id)`, `resume(task_id)`, `cancel(task_id)`, `approve(task_id, step_id)`, `reject(task_id, step_id)`, `events(task_id) -> AsyncIterator[dict]`.
- States: `draft→planning→waiting_approval→running→paused→completed|failed|cancelled`.
- Events persisted in `activity_events` and fanned out to subscribers; SSE endpoint `/api/agent/tasks/{id}/events`.
- Task loop: build context → plan (JSON steps) → for each turn call model with tool schemas → execute tool via broker with policy/approval → append result → finish with summary + drafts. Fallback JSON-in-text protocol for models without native tool calls.
- Startup recovery: `planning/running/waiting_approval` → `failed` with error `Interrupted by restart`; `tool_runs` `running`/`pending` → `failed`.

**Steps:**
- [ ] Tests with `FakeAdapter` (scripted stream events): full task completes and emits ordered events; approval required → `waiting_approval` → approve continues, reject sends denial and completes; cancel stops in-flight and marks cancelled; pause/resume; provider error marks failed without corrupting state; recovery marks interrupted tasks failed.
- [ ] Verify `pytest tests/test_agent_*.py -q`.

## Task 9 (M3): Agent page

**Files:**
- Create: `frontend/src/pages/AgentPage.tsx`, `src/components/TaskPlan.tsx`, `ActivityTimeline.tsx`, `ApprovalCard.tsx`, `src/lib/agent.ts`
- Test: `frontend/src/pages/AgentPage.test.tsx`

**Steps:**
- [ ] Composer, task list, plan steps, live SSE timeline, approval cards (Approve/Reject), pause/resume/cancel buttons, provider/model indicator, observation/finding inspector, error and empty states.
- [ ] Verify: `npm run build` + `npx vitest run`.

## Task 10 (M4): Recon, findings, evidence, reports backend

**Files:**
- Create: `agenthat/backend/services/observations.py`, `findings.py`, `evidence.py`, `reports.py`, `agenthat/backend/routers/observations.py`, `findings.py`, `evidence.py`, `reports.py`
- Test: `tests/test_findings.py`, `tests/test_evidence.py`, `tests/test_reports.py`, `tests/test_observations_api.py`

**Interfaces:**
- Findings: `/api/findings` CRUD; `PATCH` status; transition rules reject AI actor (`actor != "user"`) to `confirmed`; audit each change.
- Evidence: `POST /api/evidence` multipart upload (size limit 50 MB), `POST /api/evidence/import` from project file, `GET /api/evidence`, `GET /api/evidence/{id}`, `GET /api/evidence/{id}/verify`, `GET /api/evidence/{id}/preview`, `POST /api/evidence/{id}/derived`; files stored `projects/<id>/evidence/originals/<id>__<safe_name>` with SHA-256.
- Reports: `POST /api/reports/generate` from finding ids; `GET/PATCH /api/reports/{id}`; `POST /api/reports/{id}/review`; `POST /api/reports/{id}/export?format=md|pdf` fails with `not_reviewed` until user marks reviewed; PDF with fpdf2.

**Steps:**
- [ ] Tests: finding can't self-confirm; invalid severity/status rejected; evidence hash round-trip, tampered file detected, missing file reported, traversal filename sanitized, oversized rejected; report validation lists missing remediation; export md + pdf bytes start with `%PDF`; export before review fails.
- [ ] Implement + verify `pytest tests/test_findings.py tests/test_evidence.py tests/test_reports.py tests/test_observations_api.py -q`.

## Task 11 (M4): Recon, Findings, Evidence, Reports pages

**Files:**
- Create: `frontend/src/pages/ReconPage.tsx`, `FindingsPage.tsx`, `EvidencePage.tsx`, `ReportsPage.tsx`, components `SeverityBadge.tsx`, `DataTable.tsx`, `FilterBar.tsx`, `EvidenceReference.tsx`, `ReportPreview.tsx`
- Test: `frontend/src/pages/FindingsPage.test.tsx`, `frontend/src/pages/EvidencePage.test.tsx`

**Steps:**
- [ ] Each page wired to real endpoints with filters, detail drawer/panel, create/edit forms, empty/error/loading states; findings user-confirm button; evidence preview/verify/derived; report draft editor + validation panel + review + export download.
- [ ] Verify: `npm run build` + `npx vitest run`.

## Task 12 (M5): Tools page, Terminal, Browser, Settings, final Overview

**Files:**
- Create: `agenthat/backend/services/terminal.py`, `browser.py`, `routers/terminal.py`, `browser.py`
- Create: `frontend/src/pages/TerminalPage.tsx`, `BrowserPage.tsx`, `ToolsPage.tsx`, `SettingsPage.tsx`, `src/components/TerminalView.tsx`, `BrowserView.tsx` (pluggable: `iframe` now, future child-webview), `src/lib/terminal.ts`, `browser.ts`
- Test: `tests/test_terminal_api.py`, `tests/test_browser_api.py`, `frontend/src/pages/TerminalPage.test.tsx`

**Interfaces:**
- Terminal: `POST /api/terminal/sessions {project_id, shell}` → `{id}`; `POST /api/terminal/sessions/{id}/input {data}`; `GET /api/terminal/sessions/{id}/stream` (SSE base64 chunks); `POST /api/terminal/sessions/{id}/resize`; `DELETE /api/terminal/sessions/{id}`; ConPTY via pywinpty with pipe fallback.
- Browser: `POST /api/browser/sessions {project_id}`; `PATCH /api/browser/sessions/{id} {url,title}`; `POST /api/browser/sessions/{id}/history {url,title}`; `POST /api/browser/sessions/{id}/save-observation`; `POST /api/browser/sessions/{id}/close`; `GET /api/browser/sessions?project_id=`.
- Tools: `GET /api/tools` (builtin + detected), `GET /api/tools/{name}/health`, `GET/PUT /api/projects/{id}/tools`.
- Settings: `/api/settings` keys for general/workspace/privacy; approval-policy keys are read-only (no weakening).

**Steps:**
- [ ] Tests: terminal session create/input/output/close with a safe echo command; browser session + history + save observation creates observation; tool health check; per-project enablement.
- [ ] Terminal page with tabs, shell selector, xterm.js, status; Browser page with tabs, URL bar, iframe view, open-external, save observation; Tools page; Settings page; Overview final wiring.
- [ ] Verify: `pytest tests/test_terminal_api.py tests/test_browser_api.py -q`, `npm run build`, `npx vitest run`.

## Task 13 (M6): Full verification, docs, research notes

**Files:**
- Create: `PLAN/RESEARCH/README.md` (+ product/competitor/tech notes), update `CHANGELOG.md`, `TRACE.md`, `PROJECT_BRAIN.md`, `README.md`
- Test: full `pytest`, `npm run build`, `npx vitest run`, `cargo check`, manual `python -m agenthat` launch + shutdown check.

**Steps:**
- [ ] Run all backend tests, frontend tests/build, cargo check; fix failures.
- [ ] Launch `python -m agenthat`; verify native window, backend health, pages load, closing window stops backend with no leftover processes.
- [ ] Write research notes (eDEX-UI, Burp, ZAP, Cursor, OpenCode, OpenHands, Open Interpreter, Tauri/Python sidecar patterns, licensing), update living docs, final report.
