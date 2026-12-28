# AgentHat Workstation UI Redesign & Live Execution System — Design

Date: 2026-12-28
Status: Approved direction (Approach 1 — Unified Event Core + Reference Shell)
Reference: `docs/reference/agenthat-workstation-page1.html`

## 1. Intent

Upgrade AgentHat v0.1.0 to two things at once:

1. A workstation UI that matches the supplied reference: pure black, white/gray type,
   thin borders, skewed tabs, dense rows, Rajdhani headings and Fira Mono body.
   The main page is a three-column workspace (280px / flexible / 480px).
2. Real-time observability of what the agent is doing: typed persisted events, live
   tool output, approvals, browser activity, file activity, findings and task lifecycle.

The upgrade stays inside the current stack: Tauri 2, React 19 + TypeScript + Vite,
Python 3.12 + FastAPI, SQLite, SSE transport, `python -m agenthat`. No EXE or installer.

## 2. Non-goals

- No fake or simulated activity. Every row and log line comes from the backend.
- No VPN, Tor or exit-IP status (not implemented; the UI says "not available").
- No network interception or browser automation.
- No change to policy, approval rules, auth, audit, or secret handling.
- No new Python or npm runtime dependency. Fonts are copied from the supplied file.
- Terminal raw output stays on its existing PTY stream. The event log gets session
  start/close only, plus a link to the terminal page.

## 3. Architecture

### 3.1 Persisted execution events

New table `execution_events` (migration `0002_execution_events.sql`):

| column | meaning |
| --- | --- |
| seq | INTEGER PRIMARY KEY AUTOINCREMENT — global order, the event ID used for replay |
| id | `evt_...` public id |
| project_id, task_id | nullable links |
| event_type | typed name, e.g. `tool.output` |
| status | `info \| success \| running \| waiting \| denied \| failed` |
| summary | one-line text for the log |
| payload | JSON object, sanitized and size-limited |
| source | `agent \| tool_broker \| browser \| terminal \| workspace_watcher \| evidence \| user \| system` |
| execution_id | tool run id for tool events, else null |
| created_at | UTC ISO time |

Indexes on `(task_id, seq)` and `(project_id, seq)`.

New table `task_messages` for steering messages:
`id, task_id, content, state (queued|delivered), created_at, delivered_at`.

New column `tool_runs.rationale` (why the agent ran the tool).

### 3.2 Event service (`services/execution_events.py`)

`ExecutionEventService(db)`:
- `emit(event_type, summary, *, payload=None, task_id=None, project_id=None, status="info", execution_id=None, source="agent") -> dict`
  sanitizes payload (redacts `api_key`, `token`, `authorization`, `password`, `secret`, `cookie`
  keys; strips `Bearer ...` strings), limits payload to 16 KB and summary to 1000 chars,
  inserts the row, publishes to an in-process global bus, returns the event dict.
- `list(after_seq=0, project_id=None, task_id=None, limit=500) -> list[dict]`
- `latest_seq() -> int`
- `stream(request, after_seq=0, project_id=None, task_id=None)` async generator:
  replays persisted rows with `seq > after_seq` (in batches), then live events, skips
  duplicates with `seq <= last_sent`, sends `id: <seq>`, `event: execution`, `data: <json>`,
  ping every 15 s.

Routes:
- `GET /api/events` — JSON list + `last_seq` (for tests and clients that cannot stream).
- `GET /api/events/stream?after_seq=N&project_id=&task_id=` — SSE. `Last-Event-ID`
  header is accepted as `after_seq` when the query value is 0.
- `POST /api/agent/tasks/{id}/messages {content}` — queue a steering message.
- `GET /api/agent/tasks/{id}/messages` — list messages with state.

All routes use the existing bearer token dependency.

Event types:

- `task.created`, `task.started`, `task.plan_ready`, `task.paused`, `task.resumed`,
  `task.waiting_approval`, `task.completed`, `task.failed`, `task.cancelled`, `task.progress`
- `agent.message` (role `assistant` or `user`, with `delivered` flag for user messages)
- `tool.queued`, `tool.started`, `tool.output`, `tool.completed`, `tool.failed`,
  `tool.denied`, `tool.approved`, `tool.rejected`
- `approval.requested`
- `browser.session_opened`, `browser.navigated`, `browser.closed`
- `observation.created`
- `file.created`, `file.modified`, `file.deleted`
- `finding.created`, `finding.updated`
- `terminal.session_started`, `terminal.session_closed`
- `system.warning` (for example watcher skipped a huge folder)

Legacy `activity_events` keep working: the per-task `/api/agent/tasks/{id}/events`
stream and project activity feed are unchanged. The orchestrator writes both.

### 3.3 Emitters

- Orchestrator: every `_emit` also writes a typed execution event (mapping old type and
  status). It adds `agent.message` for assistant text before tool calls, `task.progress`
  after each tool result, `approval.requested` before waiting, rationale (last assistant
  text, 500 chars) passed to the broker, and a `system.warning` / `task.failed` event
  on restart recovery.
- Tool broker: optional `ExecutionEventService`. Emits `tool.started` (tool, args, reason,
  run id), streams `tool.output` while an external tool runs (batched ~150 ms, max 300
  chunks per run, each chunk <= 4 KB, marker event when truncated), emits `tool.completed`
  or `tool.failed` with exit code, duration, error and small output preview, plus
  `finding.created` / `observation.created` when those tools succeed.
- External tool runner: reads stdout and stderr line by line with async readers, keeps
  the 120 s timeout and kill-tree path. Stored `tool_runs.output` is unchanged (100 KB limit).
- Approvals: `approval.requested` (with `step_id`, `tool_name`, `args`, `reason`,
  `risk_class`, `execution_id`), then `tool.approved` or `tool.rejected`.
- Steering messages: `_checkpoint` calls `_drain_messages(task_id)` — queued user messages
  become `user` chat turns before the next model call. A message can be queued for a
  draft task (delivered when it starts). Terminal tasks reject it with 409.
- Browser service: `create_session`, `add_history`, `close_session`, `save_observation`
  accept an optional execution service and emit browser/observation events.
- Terminal service: `create` and `close` emit terminal events (no raw bytes).
- Evidence: `ingest` emits `file.created` (path relative to project folder, source `evidence`).
- Findings: `create_finding` / `update_finding` accept optional execution service and emit
  `finding.created` / `finding.updated`.
- Workspace watcher (`services/files.py`): polling every 2 s over
  `<projects_dir>/<project_id>/workspace`; snapshot of relative path -> (size, mtime);
  diff -> `file.created|modified|deleted`. Ignores hidden files and the evidence folder,
  caps 5000 entries (emits one `system.warning`). Runs as an asyncio task started in the
  service container and stopped on shutdown. `scan_once()` is testable without the loop.

### 3.4 Frontend real-time store

- `src/state/EventsContext.tsx` lives inside `BackendProvider` (App). It opens
  `/api/events/stream?after_seq=<lastSeq>` via `openExecutionStream` (fetch + bearer).
  It tracks status `connecting | live | reconnecting | offline`, reconnects with backoff
  1s..10s, keeps the last seen `seq`, ignores `seq <= lastSeq`, caps the in-memory list at
  3000 events, and reloads from `/api/events?after_seq=` after reconnect to fill gaps.
- `src/lib/events.ts` holds pure helpers: `applyEvent(state, event)` (dedupe + cap),
  `eventCategory(type)`, `describeExecutionEvent(event)` and `formatClock`.
- `AgentPage.test`-style mocking still works: tests mock `../lib/api`.

### 3.5 Workspace page (new `AgentPage` at `/workspace`, `/agent` redirects)

Header inside the page: project + task title, state, controls (New task, Start, Pause,
Resume, Cancel) and connection state.

Three columns in a CSS grid, drag handles between columns, each side column collapsible,
sizes saved in `localStorage` key `agenthat.workspace.layout`.

Left column:
- Tasks list (status marks, created time, click to select).
- Agent status: state, current step/operation or "idle", provider readiness.
- Tool calls summary for the selected task, from live events (queued/running/done/failed/
  denied counts per tool).
- Processing: step X, target, HTTP requests sent, approval mode, enabled tools.
- Network route: VPN/Tor/Exit IP/Requests — the first three say "not available".

Center column:
- New task composer (visible when no task or "New task" clicked).
- Task summary: title, prompt, error banner, approval card when waiting, with
  "Approve once" / "Reject" buttons that call the real endpoints.
- Execution timeline: plan steps with states plus last event time per step; click a
  step to filter the log by its tool.
- Live activity log: typed event rows `[tag] summary` with clock time; category filter
  chips and text filter; auto-scroll while at bottom; click a tool row to select the tool
  run for the right panel; click any row to expand its sanitized payload.
- Findings on this task: live list from `finding.created` events and the task's project
  findings API, with severity, status label and a link to Findings.
- Agent chat: messages (assistant text, user steering, task prompt), input labelled
  "Message the agent", Send. Delivery rules shown as helper text:
  - draft: "Queued. It is sent when the task starts."
  - planning/running/waiting_approval/paused: "Queued. It is sent at the next step."
  - terminal: input disabled, "Task finished. Create a new task to continue."
  A queued message is marked "queued" until an `agent.message` user event with
  `delivered: true` arrives.

Right column:
- Agent browser: project browser sessions from `/api/browser/sessions`; address bar +
  Go (adds history, updates session), Open externally (real Tauri opener/browser), the
  sandboxed iframe view, status text and session title. Some sites refuse embedding;
  the UI says so instead of pretending.
- Selected tool: shown when a tool run is selected — execution id, tool, status, start
  and finish, rationale, sanitized args, exit code, streamed output (stdout/stderr),
  error. Says "No tool run selected" otherwise.
- Files: recent `file.*` events for the project, plus label of what is watched
  (project workspace folder).

### 3.6 Reference shell and remaining pages

- `AppShell` becomes the reference header: logo mark, "AgentHat", skewed primary tabs
  (Workspace, Recon, Findings, Tools, Providers, Reports, Settings), a skewed "MORE" tab
  with a menu (Overview, Projects, Evidence, Browser, Terminal), project select,
  backend status and connection status, and a Stop button that cancels the running task
  when one exists (disabled otherwise). Height 40px, 2px bottom border.
- `tokens.css` rewritten to reference values. Fonts: `fira-mono-latin.woff2` and
  `rajdhani-700-latin.woff2` copied from the supplied HTML, served from `/fonts`, with
  OFL notices in `frontend/public/fonts/LICENSE.txt`. Logo mark copied from the supplied
  HTML to `frontend/public/agenthat-mark.png`.
- `styles/reference.css` overrides the old component classes globally: black background,
  sharp corners, 1px #55575d borders, 2px #c9cbd0 top border on panels, Rajdhani 700
  headings, Fira Mono 12px body, table rows with #1d1e21 dividers, compact 30-32px
  controls, skewed active tabs where used, no gradients. Existing pages keep their markup
  and functions and inherit the new identity.
- Sidebar and old TopBar are removed from the shell.
- Hotkeys in the shell: Alt+1..7 primary tabs, Alt+M toggles the MORE menu.

## 4. Security

- `/api/events` and message routes use `require_api_token`.
- Tokens never enter events: the sanitizer redacts sensitive keys and bearer strings.
- Existing policy, approval and audit calls are untouched. New events are additive.
- Browser iframe keeps its sandbox and referrer policy.
- No new network endpoints or third-party scripts are added at runtime.

## 5. Tests

Backend (pytest):
- execution event service: order, persistence, filters, redaction, truncation, stream
  replay and live delivery, Last-Event-ID.
- events router: auth required, JSON list, steering messages validation.
- broker: external tool emits `tool.output` while running and `tool.completed` with exit
  code; failed tool emits `tool.failed`; finding/observation events.
- orchestrator: typed events for a scripted run (assistant message, approval requested,
  approved, output, completed), steering message delivered at checkpoint.
- browser, terminal, evidence, findings, file watcher events.

Frontend (vitest):
- events helpers: dedupe, cap, categories.
- EventsContext: connects, reconnects with `after_seq`, ignores duplicates.
- Workspace page: approval actions, task creation, steering send and state rules,
  live event log rendering, tool selection detail, panel collapse, chat disabled rules.
- Existing page tests keep passing against the new CSS/markup.

## 6. Limitations (shown in the UI where relevant)

- File watch is polling (about 2 s latency) and covers only the project workspace.
- Browser embeds are iframes: many sites refuse embedding, and page title comes only when
  supplied to the backend; no DOM or network capture.
- Terminal raw bytes are not copied into the event log.
- VPN/Tor/exit IP and network interception are not implemented.
- Events are stored without automatic retention limit in this version; the UI keeps the
  newest 3000 in memory.
