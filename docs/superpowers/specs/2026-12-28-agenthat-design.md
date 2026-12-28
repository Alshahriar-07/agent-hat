# AgentHat — Design Document

Date: 2026-12-28
Status: Draft for user approval (after builder check)

## 1. Intent and why

AgentHat is a native desktop cybersecurity research workstation for bug bounty hunters and authorized security researchers. The user creates a project with an explicit authorized scope, describes a research task in natural language, and a main AI agent plans and runs permitted steps under a policy gate, with human approval for risky actions. The user can also work manually in terminal, browser, tools, recon, findings, evidence, and reports pages.

Why: reduce repetitive research and organization work, keep every artifact tied to one authorized project, avoid AI-provider lock-in, and make agent activity observable, interruptible, and auditable.

The user chose **Tauri 2 desktop shell** with a **React + TypeScript + Vite** frontend and a **Python + FastAPI** backend, launched in development by `python -m agenthat` which must open the native desktop window (not a browser). No EXE or installer yet; the architecture must allow packaging later without restructuring.

## 2. Goals

- A real native window launched by `python -m agenthat`, with clear startup output and clean shutdown.
- Multi-page workstation UI with its own identity: eDEX-UI technical atmosphere, modern IDE organization, security-tool density. Dark graphite base, restrained cyan accent, thin borders, compact typography, no decorative clutter.
- 12 pages with distinct responsibilities: Overview, Projects, Agent, Recon, Browser, Terminal, Tools, Findings, Evidence, Reports, Providers, Settings.
- AI provider system with saved profiles for OpenAI, Anthropic, Gemini, DeepSeek, OpenRouter, Groq, Ollama, llama.cpp, and custom OpenAI-compatible endpoints. Multiple keys, default provider/model, per-agent model assignment, connection test, model discovery where supported.
- Main agent + specialist role architecture: task planning, structured tool calls, streaming events, pause/resume/cancel, error recovery, findings/evidence organization, report drafting.
- Explicit, versioned, backend-enforced project scope; policy gate before every tool action; approval for consequential actions; audit trail.
- Secrets stored in Windows Credential Manager through a credential-vault abstraction; never in the database, logs, config, or exports.
- Real working workspaces: projects, recon observations, project-bound browser, terminal tabs, tool registry/broker, findings, evidence with SHA-256 integrity, reports (Markdown + PDF).
- `python -m agenthat` remains the single development entry point.

## 3. Non-goals (for this milestone)

- EXE, MSI/NSIS installer, auto-update, release packaging.
- Intercepting proxy (Burp/ZAP style). The browser is a research browser, not a proxy.
- Stealth, evasion, persistence, credential theft, destructive actions, or out-of-scope testing.
- Hard VM/container sandbox. Documented boundaries; stronger isolation is a later milestone.
- Mobile or web-hosted deployment. Linux/macOS support beyond keeping paths portable.
- Real provider billing/usage accounting beyond simple per-task token usage notes.

## 4. Anti-goals

- A browser-based web app or a local web page opened in Chrome.
- A generic chat app with a dashboard skin.
- A single-model product or one that hardcodes any key.
- Blind execution of model-generated shell text.
- Silent weakening of safety policy from settings.
- Fake or mock data shown as if real.

## 5. Constraints and environment audit (verified on this machine, 2026-12-28)

| Item | Found | Consequence |
|---|---|---|
| OS | Windows 11, Git Bash shell | Windows-first; POSIX-safe path handling |
| Python | 3.12.10 (`python`), 3.13.17 (`py`), pip 26.3 | 3.12 is the target runtime |
| Node / npm | v26.13.1 / 12.2.3 | Fine for Vite 8 and Tauri CLI 2.13 |
| Rust | 1.100.1 in `%USERPROFILE%\.cargo\bin`, **not on PATH**, only `stable-x86_64-pc-windows-gnu` | GNU toolchain is unsupported by Tauri 2 on Windows |
| MSVC build tools / Windows SDK | **Not installed**; no Visual Studio | Tauri cannot link on Windows until installed |
| Current user rights | Not admin | Installing Build Tools needs a UAC elevation |
| WebView2 Runtime | Installed (159.x) | OK |
| winget | v1.30.320 | Can install packages |
| npm registry | Reachable: `@tauri-apps/cli` 2.13.1, `@tauri-apps/api` 2.13.0, Vite 8.4.6, React 19.3.1 | Versions confirmed |
| Git repo | None (`fatal: not a git repository`) | Do not init or commit unless asked |

**Required toolchain setup (needs user approval and admin for Build Tools):**

1. Install Visual Studio 2022 Build Tools with the C++ workload (admin UAC):
   `winget install Microsoft.VisualStudio.2022.BuildTools --override "--wait --passive --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"`
2. Install the MSVC Rust toolchain and make it default (no admin):
   `rustup toolchain install stable-x86_64-pc-windows-msvc` then `rustup default stable-x86_64-pc-windows-msvc`
3. Make `%USERPROFILE%\.cargo\bin` available. The launcher adds it to the child PATH itself, so the user's PATH does not have to change.
4. Disk: allow several GB for Build Tools and `src-tauri/target`. Place the repo outside OneDrive.

The launcher preflight reports each missing item with an exact fix command and exits non-zero. It never installs anything on its own.

## 6. Launch and lifecycle design (core research question)

### Approaches considered

**A. Python-managed Tauri dev process (chosen).** `python -m agenthat` starts the backend as a child process, then runs `npm run tauri dev`, which runs Vite via `beforeDevCommand` and opens the native Tauri window. The Python launcher owns both processes for the whole session.

**B. Rust owns the Python sidecar (typical for packaged apps).** The Tauri Rust `setup` hook spawns Python, waits for `/health`, and kills it on exit. Rejected for development because the user requires the Python launcher to manage the backend and coordinate launch. Also duplicates process ownership during dev. It remains the target pattern for the eventual release build; the Rust↔frontend interface below is designed so that switch does not touch the UI.

**C. Pure Python web app in a browser window.** Rejected by the user: must be a native desktop app.

### Chosen launch flow

```
python -m agenthat
  │
  ├─ 1. Preflight: Python deps, Node/npm, cargo+rustc, MSVC linker, WebView2,
  │       node_modules, src-tauri present. Fail with clear fix instructions.
  ├─ 2. Pick a free 127.0.0.1 port (default 8756, next free if busy).
  ├─ 3. Generate a random 256-bit bearer token for this run (never logged).
  ├─ 4. Start backend subprocess:
  │       python -m agenthat.backend --host 127.0.0.1 --port <port> --token <token>
  │       (token is passed via environment variable AGENTHAT_API_TOKEN, not argv)
  ├─ 5. Poll GET /health until 200 (timeout ~20 s); print readiness.
  ├─ 6. Start `npm run tauri dev` in frontend/ with env:
  │       AGENTHAT_BACKEND_URL=http://127.0.0.1:<port>
  │       AGENTHAT_API_TOKEN=<token>
  │       (inherited by tauri CLI → Vite and → Rust shell)
  ├─ 7. Stream prefixed logs. On Tauri dev exit: stop backend, exit with its code.
  └─ 8. On Ctrl+C: terminate Tauri process tree, then backend, then exit 0.
```

- **Backend subprocess, not an in-process thread.** The backend entry point (`agenthat.backend`) is the same ASGI app that a future packaged sidecar will run. It can crash and restart without closing the window. The launcher restarts a crashed backend up to 3 times with backoff (1 s, 2 s, 5 s) and logs each event; after that the UI shows an offline state via health polling.
- **Token passed by environment, not command line,** so it is not visible in the process list. The backend binds only `127.0.0.1`. Every `/api/*` request needs `Authorization: Bearer <token>`; `/health` is open but returns no data. This blocks other local processes and web pages.
- **Frontend gets runtime config from the Tauri shell, not from build-time env.** The Rust shell reads `AGENTHAT_BACKEND_URL` and `AGENTHAT_API_TOKEN` in `setup`, stores them in managed state, and exposes a Tauri command `get_backend_config` returning `{baseUrl}` only. The frontend calls `invoke("get_backend_config")` once at startup. The token stays in Rust and is attached to requests through a Tauri HTTP path or is also returned to the trusted webview over the invoke channel. Decision: return `{baseUrl, token}` to the webview (the webview is the trusted UI; remote content is never loaded in it). This avoids CORS issues and keeps the API client identical in dev and release.
- **CORS:** allow only the dev origin `http://localhost:1420` and `tauri://localhost`; no wildcard. Requests still need the bearer token.
- **Events:** agent activity streams over Server-Sent Events to the webview using `fetch` with the bearer header and a `ReadableStream` reader (not `EventSource`, which cannot send headers).
- **Vite** runs on fixed port 1420 with `strictPort: true`; the launcher checks port 1420 first and reports a clear error if it is busy.
- **Tauri dev:** `build.devUrl = "http://localhost:1420"`, `build.beforeDevCommand = "npm run dev"` (Vite). `npm run tauri dev` is run from `frontend/`. Tauri CLI kills the Vite child when it exits (documented behavior of its dev runner).
- **Shutdown on Windows:** `npm run tauri dev` spawns cargo, the app, and Vite. The launcher stops the tree with `taskkill /PID <pid> /T /F` after a graceful terminate wait, then asks the backend to shut down via `POST /api/system/shutdown` (token-protected) and terminates it if it does not exit in 5 s.
- **Packaging path later:** swap the Rust shell to spawn `agenthat-backend.exe` itself and stop requiring the launcher. The `get_backend_config` command and the frontend stay the same. No restructuring.
- **Dev ergonomics:** Vite hot-reloads frontend edits. Backend edits need a launcher restart (`python -m agenthat`), which restarts both backend and window. For backend-only work, `python -m agenthat --backend-only --port 8756` runs the API alone with a fixed dev token from `AGENTHAT_API_TOKEN`; tests run the ASGI app directly. The launcher never installs Python or Node dependencies by itself; preflight tells the user the exact command to run.

## 7. Repository layout

```
agenthat/                      Python package (backend + dev launcher)
  __init__.py                  version
  __main__.py                  `python -m agenthat` → cli.main()
  cli.py                       argument parsing, `--no-launch`, `--port`, `--backend-only`
  launcher/
    preflight.py               environment checks + fix messages
    process.py                 child process start/stop/monitor (tree kill, logging)
    ports.py                   free port search
    dev.py                     `python -m agenthat` orchestration
  backend/
    __main__.py                uvicorn entry for subprocess
    app.py                     FastAPI app factory, middleware, error envelope
    config.py                  paths (%LOCALAPPDATA%/AgentHat or AGENTHAT_DATA_DIR), settings
    db.py                      sqlite3 helpers, WAL, migrations table
    migrations/                numbered SQL migrations
    security/
      vault.py                 CredentialVault interface + Windows keyring backend
      auth.py                  bearer-token dependency, CORS rules
      scope.py                 scope normalizer + evaluator (fail closed)
      policy.py                tool policy + approval classes
      paths.py                 safe project path resolution (no traversal)
    schemas.py                 Pydantic request/response models
    routers/                   projects, scope, providers, models, agent, tools,
                               observations, findings, evidence, reports, audit,
                               settings, system, terminal, browser
    services/                  project, provider, agent, tool_broker, audit,
                               observation, finding, evidence, report, terminal
    providers/
      base.py                  ProviderAdapter interface, normalized types/errors
      openai_compat.py         OpenAI, DeepSeek, OpenRouter, Groq, llama.cpp, custom
      anthropic.py
      gemini.py
      ollama.py
      registry.py              provider type metadata, factory
    agents/
      orchestrator.py          task state machine, plan, pause/resume/cancel
      roles.py                 role → provider/model assignment resolution
      context.py               bounded project context builder
      tools_schema.py          structured tool definitions exposed to models
    tools/
      registry.py              built-in + detected external tool metadata
      detection.py             PATH/version probing (read-only)
  frontend/
    package.json, vite.config.ts, tsconfig.json, index.html
    src/
      main.tsx, App.tsx, router.tsx
      lib/                     api client, tauri bridge, sse, format
      state/                   project context, backend status
      styles/                  tokens.css, base.css, layout.css
      components/              AppShell, Sidebar, TopBar, ProjectSwitcher, CommandPalette,
                               StatusBadge, SeverityBadge, EmptyState, ErrorState,
                               Skeleton, DataTable, FilterBar, ActivityTimeline,
                               TaskPlan, ApprovalCard, TerminalTabs, ProviderCard, ...
      pages/                   Overview, Projects, Agent, Recon, Browser, Terminal,
                               Tools, Findings, Evidence, Reports, Providers, Settings
    src-tauri/
      Cargo.toml, build.rs, tauri.conf.json
      capabilities/default.json
      src/main.rs, src/lib.rs   window setup, backend config command, shutdown hook
      icons/                   generated from assets/icon.png and assets/appicon.ico
tests/                         pytest backend + security + integration tests
pyproject.toml                 package metadata + dependencies
requirements.txt               pinned direct deps for quick install
docs/superpowers/specs/        design docs
PLAN/RESEARCH/                 product/competitor research notes
assets/                        existing icons/banner
CHANGELOG.md, PROJECT_BRAIN.md, TRACE.md
```

Conventions: Python type hints, Pydantic at boundaries, small modules by responsibility, no giant files. Frontend strict TypeScript, no `any` unless isolated. No new dependency without a stated need.

## 8. Backend design

### Dependencies (deliberately small)
`fastapi`, `uvicorn[standard]` (or plain uvicorn), `pydantic` v2, `httpx` (provider HTTP + streaming), `keyring` (Windows Credential Manager), `fpdf2` (PDF export). Dev: `pytest`, `pytest-asyncio`, and `pywinpty` only when terminal workspace is implemented. SQLite via stdlib `sqlite3` with a thin repository layer and numbered migrations; no ORM. Provider integration uses `httpx` directly for all vendors; no vendor SDKs, so adapters stay uniform and testable with `httpx.MockTransport`.

### Data location
Default `%LOCALAPPDATA%/AgentHat/` (override with `AGENTHAT_DATA_DIR` for tests):
```
app.db
projects/<project-id>/notes/, observations/, evidence/originals/, evidence/derived/, reports/, exports/
logs/ (no secrets)
```
Secrets never go here. `.env`/keys never stored in the repo.

### Database tables (initial)
`projects`, `scope_versions`, `provider_profiles` (stores `credential_ref`, never the key), `agent_model_assignments`, `agent_tasks`, `task_steps`, `activity_events`, `tool_definitions`, `tool_runs`, `observations`, `findings`, `evidence`, `reports`, `audit_events`, `settings`, `schema_migrations`. Evidence files live on disk; the DB stores relative refs, SHA-256, size, MIME, source, timestamps.

### API shape
- `/health` — open, minimal.
- `/api/system/*` — info, shutdown.
- `/api/projects`, `/api/projects/{id}`, `/api/projects/{id}/scope` (new version, confirm, list versions), `/api/projects/{id}/notes`, `/api/projects/{id}/activity`.
- `/api/providers` CRUD, `/api/providers/{id}/test`, `/api/providers/{id}/models`, `/api/providers/{id}/credential` (set/delete; never read back).
- `/api/model-assignments` (role: main/specialist roles → profile + model + params), `/api/models/defaults`.
- `/api/agent/tasks` (create → plan), `/{id}` (get), `/{id}/start|pause|resume|cancel|approve|reject`, `/{id}/events` (SSE), `/{id}/messages` (follow-up).
- `/api/tools`, `/api/tools/{id}/health`, `/api/projects/{id}/tools` (enablement).
- `/api/observations`, `/api/findings` (+ status transitions, user-confirm only), `/api/evidence` (+ upload/import, preview, hash verify), `/api/reports` (+ generate, export md/pdf, review flag).
- `/api/audit/events`.
- `/api/terminal/sessions` create/list/input/resize/stream/close; `/api/browser/sessions` create/list/close.

Uniform error envelope: `{"error": {"code", "message", "details"}}`. All errors validated.

### Scope engine
Normalize targets: hostnames (lowercase, punycode, strip trailing dot), wildcards (`*.example.com`), IPs, CIDRs, URLs (scheme, host, port). Evaluate allow rules, deny rules (deny wins), constraints, and confirmed status. Decisions: `allow`, `deny`, `needs_review` with reason codes. Empty/unconfirmed scope denies. The engine is pure, deterministic, and unit-tested for malformed input.

### Policy and approvals
Every tool request is a structured object (`tool_id`, `action`, `target`, `params`). Order: schema validation → project/tool permission → scope check on normalized target → risk class → approval requirement → resource limits → execution. Risk classes: routine read-only in scope; elevated/external consequence (needs approval); destructive/privileged/scope-change (deny by default or separate explicit user action). Denials are audited and never reach execution. Model output is never passed to a shell.

### Credential vault
`CredentialVault` interface: `set(ref, secret)`, `get(ref)`, `delete(ref)`. Default backend: `keyring` on Windows Credential Manager, service name `AgentHat`, ref = `provider:<profile-id>`. Fallback when the vault is unavailable: refuse to save and report clearly; do not write plaintext. API responses expose only `has_credential: bool` and `last_test_status`.

### AI provider layer
`ProviderAdapter` interface: `test_connection()`, `list_models()`, `chat_stream(messages, model, params)` yielding normalized events (`text_delta`, `tool_call_delta`, `usage`, `done`, `error`), with cancellation and timeouts. Normalized errors: `missing_credential`, `invalid_credential`, `rate_limited`, `timeout`, `model_not_found`, `provider_unavailable`, `malformed_response`. Provider type metadata declares base URL, auth style, whether model discovery is supported, and local vs remote. OpenAI-compatible adapter covers OpenAI, DeepSeek, OpenRouter, Groq, llama.cpp server, and custom endpoints; Anthropic and Gemini have their own message formats; Ollama has its own discovery endpoint. Streaming uses SSE from the provider and is relayed to the UI as AgentHat SSE events. Tests use `httpx.MockTransport` for success, missing key, invalid key, timeout, outage, and malformed responses.

### Agent system
- Task state machine: `draft → planning → waiting_approval → running → paused → completed | failed | cancelled`. Retry of a failed step is allowed where safe.
- The orchestrator builds bounded context (project details, confirmed scope, notes summary, recent observations, tool catalogue, role instructions), asks the assigned main model for a structured plan (JSON schema), saves steps, then executes steps one at a time. For each step the model returns either a structured tool call or a final finding/observation/report draft.
- Pause: after the current awaited operation, the loop suspends before the next step. Cancel: cancels the in-flight provider request and any worker, marks state, emits event. Resume: continues from saved step states.
- Pause/resume/cancel/across restarts: state is in SQLite; a task left `running` after a backend crash is marked `interrupted` on startup and can be resumed safely (tool runs are idempotent or marked failed, never assumed succeeded).
- Events: `task.created`, `task.plan_ready`, `task.waiting_approval`, `task.started`, `step.started`, `step.completed`, `tool.denied`, `tool.started`, `tool.completed`, `observation.created`, `finding.drafted`, `task.paused`, `task.resumed`, `task.cancelled`, `task.failed`, `task.completed`. Payloads are concise, user-facing; no hidden chain-of-thought.
- Specialist roles: `researcher`, `analyst`, `reporter` roles exist as role assignments with their own model selection. The main agent may delegate bounded subtasks to a specialist through an internal structured call; no free-running multi-agent swarm. If unassigned, a role falls back to the default provider/model.
- Tool execution (MVP): built-in tools only at first: `http_request` (scope-checked, read-only GET/HEAD by default), `dns_lookup`, `save_observation`, `save_evidence`, `create_finding_draft`, `update_note`, `run_external_tool` (broker-gated). External tools (nmap, subfinder, httpx, etc.) are detected read-only in the registry; running them goes through the broker with explicit approval and a timeout. Worker: subprocess in the project workspace with sanitized environment, timeout, tree kill, captured output treated as untrusted. Clearly documented as process-level limits, not a security sandbox.

### Workspaces (backend)
- **Projects:** CRUD, archive, delete-with-confirmation, notes, activity, scope versions.
- **Recon:** observations/assets with source, timestamp, scope/exclusion label; discovered-but-not-authorized assets stay labeled outside scope.
- **Browser:** backend stores per-project browser session metadata (URLs visited, notes, saved observations). The page itself renders in the Tauri webview.
- **Terminal:** backend session manager with PowerShell/CMD on Windows (and Linux shell when available through WSL, later). ConPTY via `pywinpty` for interactive input; fallback pipe mode if ConPTY is unavailable. Host-level session is user-initiated and clearly labeled; the agent never gets host terminal access.
- **Tools:** registry with name, purpose, version from `--version`, path, capabilities, risk class, supported OS, health status; per-project enablement.
- **Findings:** CRUD; statuses `Draft, Needs Review, Confirmed by User, Report Ready, Submitted, Resolved, Duplicate, Not Applicable`; only a user request can move to `Confirmed by User`; fields for severity, confidence, asset, observation vs inference, impact, remediation, references.
- **Evidence:** ingest upload/import/file copy into project workspace; SHA-256 at ingest; original immutable; derived redacted copy separate and linked; verify on read reports missing/modified; safe preview for text/image/JSON only; path traversal blocked; size limits.
- **Reports:** draft built from selected findings + evidence refs; validation panel lists missing fields; Markdown export and PDF export (fpdf2); export requires the report to be marked reviewed by the user.

## 9. Frontend design

- **Stack:** React 19, TypeScript (strict), Vite 8, `react-router-dom` for the 12 routes, `@tauri-apps/api` for `invoke`. State via small typed contexts and hooks; no Redux. Plain CSS with design tokens; no UI framework. `xterm.js` + fit addon for the terminal page when implemented. SSE via fetch stream helper.
- **Shell:** fixed left sidebar (icon + label), top bar with project switcher, page title, backend status dot, provider health, settings link. Command palette (Ctrl/Cmd+K) for navigation and common actions. Collapsible right inspector on pages that need it. Keyboard shortcuts avoid conflicting with terminal input.
- **Design tokens:** near-black base `#07090b`, graphite panels `#0e1216` / `#141a20`, hairline borders `#1f2831`, text `#d7dee5` and muted `#7c8894`, cyan accent `#35d0e0` used sparingly, green `#4cc38a`, amber `#e0a33a`, red `#e5484d`. Radius 4–8 px. Sans UI font (Inter/Segoe UI stack), monospace data font (Cascadia Mono/Consolas stack).
- **Pages:** exactly the 12 responsibilities from `PLAN/01_UI_UX_SPEC.md`. Overview stays light (current project, recent activity, provider readiness, recent findings, one "Open Agent" action). Dense work lives on its own page.
- **States:** every data view has loading skeleton, empty, error, and (where relevant) offline/permission-denied states. Buttons are wired to real API calls; no dead buttons.
- **API client:** one module; base URL and bearer token come from `invoke("get_backend_config")`; typed request helpers, error envelope parsing, SSE helper with reconnect and cancellation.
- **Agent page:** composer, compact provider/model indicator, plan list with states, activity timeline, approval cards, observation/finding inspector, pause/resume/cancel controls visible while active.
- **Terminal page:** tab strip, session type, workspace path, xterm.js view, connection status, close/stop controls.
- **Browser page:** tab strip, URL bar, embedded browser (Tauri child webview or sandboxed iframe — final mechanism chosen in implementation, verified on Windows), "save observation", "add to evidence", clear visual separation of untrusted content from AgentHat controls, external-open fallback.
- **Responsive:** desktop-first; below ~1100 px collapse sidebar to icons; tables get horizontal scroll or card rows, never unreadable squeeze.

## 10. Testing and verification

- **Backend unit:** scope normalize/evaluate (allowed, excluded, wildcard, IP/CIDR, malformed, unconfirmed), policy decision matrix (deny never executes), path safety, finding transitions (AI cannot confirm), evidence hash/verify/missing/modified, vault abstraction with fake backend.
- **Backend integration:** FastAPI TestClient with temp data dir: project + scope lifecycle; provider profile + credential ref; task lifecycle with a fake provider adapter; SSE events; approval flow; report export (md/pdf); audit records.
- **Provider tests:** `httpx.MockTransport` per adapter for success, missing key, invalid key, timeout, outage, malformed body, streaming deltas.
- **Frontend tests:** `vitest` + Testing Library for API client, key components, navigation, error/empty states.
- **Launcher tests:** unit tests for preflight messages, port picking, token not in argv/logs; manual verification that `python -m agenthat` opens the native window and Ctrl+C/close shuts everything down with no leftover python/node/cargo processes.
- **Manual validation at the end:** all 12 routes load, providers can be added and tested, keys never appear in logs/DB/exports, agent task plan/pause/cancel works against a local mock provider (Ollama or a scripted fake), data persists across restart, no major UI errors.
- Checks run per milestone with one command that prints each exit status.

## 11. Implementation milestones

1. **M0 — Toolchain + skeleton:** install Build Tools + MSVC Rust toolchain (user approved); scaffold Python package, FastAPI `/health`, React/Vite app, Tauri 2 shell; `python -m agenthat` opens the native window with backend health shown. Verify launch/shutdown.
2. **M1 — Core backend:** config, SQLite migrations, projects, scope versions + engine, audit, settings, API error envelope.
3. **M2 — Providers:** vault, provider profiles, adapters, connection tests, model discovery, default + per-agent model assignment; Providers page wired.
4. **M3 — Agent:** orchestrator, task/step state, SSE, pause/resume/cancel, tool broker + policy/approvals, built-in tools, findings/observations drafts; Agent page wired.
5. **M4 — Workspaces:** Projects, Recon, Findings, Evidence, Reports pages + backend; Markdown/PDF export; audit page data.
6. **M5 — Terminal, Browser, Tools, Settings, Overview:** session managers, xterm terminal, embedded browser, tool registry/detection/health, settings, overview.
7. **M6 — Hardening:** tests green, fix regressions, docs (`CHANGELOG.md`, `TRACE.md`, `PROJECT_BRAIN.md`, `PLAN/RESEARCH/`), final validation report.

Each milestone ends with the app launched through `python -m agenthat` and the narrowest relevant checks.

## 12. Risks and mitigations

| Risk | Mitigation |
|---|---|
| MSVC Build Tools absent (blocker) | Preflight check + exact install command; ask user to approve install before M0 build |
| Tauri dev process tree leaks on Windows | Tree kill via `taskkill /T /F`; backend shutdown endpoint; verify no leftover processes after close and after Ctrl+C |
| WebView2 blocks iframes on many sites | Choose child webview if reliable; else sandboxed iframe + external-open fallback; documented limitation |
| Provider APIs differ | Normalized adapter interface + mock-transport tests; no vendor SDKs |
| Agent prompt-injection from tool/browser content | External content passed as data with explicit boundaries; policy engine outside the model; structured tool calls only |
| Secret leakage | Vault-only storage; masked UI; log redaction filter; tests that scan logs and exports for the secret |
| Scope errors | Pure deterministic engine, fail-closed, re-checked at execution time, audited |
| Large scope slows delivery | Vertical slices per milestone; working app after M0 and after every milestone |

## 13. Calls made in this design (for the user to check)

1. Backend runs as a child Python process managed by the launcher (in dev), not in-process and not spawned by Rust.
2. Rust shell holds the backend URL/token and gives them to the webview through one Tauri command; the frontend has one API client for dev and release.
3. SQLite through stdlib `sqlite3` + numbered migrations, no ORM.
4. All providers use `httpx` directly, no vendor SDKs.
5. Secrets through `keyring` (Windows Credential Manager), no plaintext fallback.
6. Built-in tools + policy broker first; external security tools are detected and run only through the broker with approval.
7. Terminal uses ConPTY (`pywinpty`) with xterm.js; fallback pipe mode.
8. Reports export to Markdown and PDF using `fpdf2`.
9. Plain CSS design tokens, React Router, no UI framework, no state library.
10. Browser page: embedded webview/iframe, no intercepting proxy.

## 14. What the builder still decides

- Exact Tauri child-webview vs iframe mechanism for the Browser page (verify on Windows).
- Vite/Tauri window size defaults and final icon export from `assets/`.
- How provider tool-calling support is normalized for models that lack native tool calls (JSON plan fallback).
- ConPTY fallback behavior details if `pywinpty` fails to install.
