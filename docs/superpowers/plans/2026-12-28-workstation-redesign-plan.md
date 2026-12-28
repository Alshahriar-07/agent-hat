# Workstation Redesign & Live Execution System — Implementation Plan

> **For agentic workers:** Use the executing-plans flow. Steps use checkbox (`- [ ]`) tracking.
> The user approved Approach 1 and asked for continuous execution.

**Goal:** Add a persisted, globally ordered typed event core with real emitters, then rebuild the shell and workspace UI to match the supplied reference, keeping all 12 routes and the existing security model.

**Architecture:** New `execution_events` + `task_messages` tables and `ExecutionEventService` with global SSE (`/api/events/stream`, `after_seq` / `Last-Event-ID` replay, dedupe by `seq`). Emitters in orchestrator, broker (streaming stdout/stderr), browser, terminal, evidence, findings, and a polling workspace watcher. Frontend adds `EventsContext`, a reference header shell, and a three-column resizable/collapsible Workspace page; all pages restyle through tokens + `reference.css`.

**Tech Stack:** FastAPI, SQLite, SSE, React 19 + TypeScript + Vite, Vitest, pytest. No new runtime dependencies.

**Spec:** `docs/superpowers/specs/2026-12-28-workstation-redesign-design.md`

## Global Constraints

- No fake activity in the UI. No VPN/Tor/exit-IP values (show "not available").
- No tokens or secrets in events or logs.
- Policy, approvals, auth, audit unchanged.
- Keep `python -m agenthat`, Tauri 2, SSE. No EXE/installer, no commit/push.
- Terminal raw output stays on the PTY stream.
- Events in-memory UI cap 3000; backend query cap 5000.
- External tool stream: batch ~150 ms, max 300 chunks per run, chunk <= 4 KB.

## Review Focus

- Message sent to a draft or terminal task must not claim delivery.
- Multiple browser tabs/stream reconnects must not duplicate or skip events.
- A tool that never emits output must still finish with exit code and state.
- Hiding or collapsing a panel must not stop the event stream.
- Watcher must not crash on deleted folders, nested folders, or huge folders.

---

### Task 1: Migration + event service

**Files:** Create `agenthat/backend/migrations/0002_execution_events.sql`, `agenthat/backend/services/execution_events.py`, `tests/test_execution_events.py`.

**Interfaces (Produces):**
- `ExecutionEventService(db: Database)`
- `emit(event_type: str, summary: str, *, payload: dict | None = None, task_id: str | None = None, project_id: str | None = None, status: str = "info", execution_id: str | None = None, source: str = "agent") -> dict`
- `list(after_seq: int = 0, project_id: str | None = None, task_id: str | None = None, limit: int = 500) -> list[dict]`
- `latest_seq() -> int`
- `stream(request, after_seq: int = 0, project_id=None, task_id=None) -> AsyncIterator[str]`
- `event_dict(row) -> dict` with keys `seq,id,project_id,task_id,event_type,status,summary,payload,source,execution_id,created_at`
- `reset_for_tests()` not needed; tests reuse the app fixture.

- [ ] Test: emit two events -> seq increases; list filters by task/project/after_seq; sensitive payload keys redacted; long payload truncated; stream yields replay then live and skips `seq <= after_seq`.
- [ ] Implement migration and service; bus = `EventBus` keyed `"global"`.
- [ ] Run `python -m pytest tests/test_execution_events.py -q`.

### Task 2: Events router + container wiring

**Files:** Create `agenthat/backend/routers/events.py`, `tests/test_events_api.py`; modify `routers/__init__.py`, `services/container.py`, `app.py` only if needed.

**Interfaces:**
- `Services.execution: ExecutionEventService`
- `GET /api/events?after_seq=&project_id=&task_id=&limit=` -> `{events, last_seq}`
- `GET /api/events/stream` (SSE, `id: <seq>`, `event: execution`)
- Container creates `ExecutionEventService`, passes it to broker, agent, terminal, starts workspace watcher, appends stop hook.

- [ ] Test: 401 without token; JSON list after emit; stream content type with `after_seq` replay; `Last-Event-ID` honored.
- [ ] Implement and wire.
- [ ] Run `python -m pytest tests/test_events_api.py -q`.

### Task 3: Broker streaming + tool events

**Files:** Modify `agenthat/backend/services/broker.py`; create `tests/test_tool_events.py`.

**Interfaces:**
- `ToolBroker(db, settings, transport=None, execution: ExecutionEventService | None = None)`
- `execute(..., rationale: str | None = None)`; stores rationale on `tool_runs`; emits:
  - denied: `tool.denied`; running: `tool.started` (payload tool,args,rationale,run_id,risk_class,source "tool_broker"); success: `tool.completed` (exit_code, duration_ms, output preview); failure: `tool.failed` (error, duration_ms).
  - `create_finding_draft` success -> `finding.created`; `save_observation` -> `observation.created`.
- `_run_external_tool(project_id, args, on_output=None)` where `on_output(stream: str, text: str)` gets line batches; flush loop reads stdout/stderr concurrently; timeout 120 s unchanged.
- Batcher emits `tool.output` `{execution_id, run_id, task_id, stream, text, seq_in_run}` with max 300 chunks; then one `system.warning` style note inside `tool.output` payload `truncated: true`.

- [ ] Test: monkeypatch `detect_tool`, `external_command` to `[sys.executable, "-u", "-c", "import time;print('one');time.sleep(0.2);print('two');..."]`; assert `tool.output` events exist and first has `seq` lower than `tool.completed`; assert `tool.completed` payload `exit_code == 0`.
- [ ] Test failing command -> `tool.failed` with error and no `tool.completed`.
- [ ] Test finding draft tool emits `finding.created`.
- [ ] Implement; run `python -m pytest tests/test_tool_events.py tests/test_tool_broker.py -q`.

### Task 4: Orchestrator typed events + steering messages

**Files:** Modify `agenthat/backend/agents/orchestrator.py`, `routers/agent.py`, `schemas.py`; create `tests/test_steering_and_events.py`.

**Interfaces:**
- `AgentService(..., execution: ExecutionEventService | None = None)`; `self.execution`.
- `_emit` writes `activity_events` (unchanged) and one typed `execution_events` row (mapping: `task.plan_ready` same; `task.waiting_approval` -> `approval.requested` with status `waiting`; `tool.approved`/`tool.rejected` same; `step.started` -> skipped (tool.queued comes from `_handle_tool_call`); `tool.completed` -> skipped (broker emits `tool.completed`/`tool.failed`; orchestrator emits `task.progress`); `step.completed` skipped; terminal events same).
- `_handle_tool_call`: emit `tool.queued` `{step_id, tool_name, args, execution_id: run_id?}` before broker call; pass `rationale` = last assistant text; when broker returns result emit `task.progress`.
- Assistant text before tool calls: emit `agent.message` role `assistant`, payload `{role, content, delivered: true, step_context}`.
- Recovery: typed `task.failed` event per recovered task.
- `TaskMessageCreate {content: str (1..4000)}`; `AgentService.post_message(conn, task_id, content)` -> stores queued, emits `agent.message` role user `delivered: false`; raises 409 `task_finished` for terminal tasks (draft allowed).
- `AgentService.list_messages(conn, task_id)` -> `{messages: [...]}`.
- `_checkpoint` (and before first provider call after planning, and after pause resume) calls `_drain_messages(task_id)`: append `ChatMessage(role="user", content=...)`, set state delivered, emit `agent.message` role user `delivered: true`.
- Routes: `POST /api/agent/tasks/{id}/messages`, `GET /api/agent/tasks/{id}/messages`.

- [ ] Test: scripted task with external tool approval: events include `tool.queued`, `approval.requested` (execution_id = run id), `tool.approved`, `tool.completed`, `task.completed`, `agent.message` assistant. Existing approval tests still pass.
- [ ] Test: draft task message queued; started task delivers it before next model call (FakeAdapter requests contain user message); terminal task gives 409.
- [ ] Run `python -m pytest tests/test_steering_and_events.py tests/test_agent*.py -q`.

### Task 5: Browser, terminal, evidence, findings, file watcher

**Files:** Modify `services/browser.py`, `routers/browser.py`, `services/terminal.py`, `services/evidence.py`, `routers/evidence.py`, `services/findings.py`, `routers/findings.py`; create `services/files.py`, `tests/test_activity_events.py`.

**Interfaces:**
- browser functions take optional `execution: ExecutionEventService | None = None`: create -> `browser.session_opened`; add_history -> `browser.navigated` payload `{session_id,url,title,status:"loading"|"loaded"}`; close -> `browser.closed`; save_observation -> `observation.created` (source browser; observations service itself gets optional `execution` so all sources emit).
- `TerminalService(settings, execution=None)`: create -> `terminal.session_started` `{session_id,shell,mode}`; close/close_all -> `terminal.session_closed`.
- `evidence.ingest(..., execution=None)` -> after commit emit `file.created` payload `{path: rel_path, size, filename, kind, source: "evidence"}`, source `evidence`.
- `findings.create_finding/update_finding(..., execution=None)` -> `finding.created` / `finding.updated` payload `{finding_id,title,severity,status,actor}`. Routers pass `request.app.state.services.execution`.
- `ProjectFileWatcher(settings, execution, interval=2.0)`: `scan_once() -> list[dict]` emits for one pass; `start()`, `stop()`. Workspace path `<projects_dir>/<project_id>/workspace`; skip names starting with `.`; skip `evidence` dir at project root (not under workspace); cap 5000 files -> one `system.warning`; missing folder = empty snapshot.

- [ ] Tests: browser navigate/close events; terminal create/close events; evidence ingest file.created; finding create/update events; watcher scan detects create/modify/delete and ignores hidden files.
- [ ] Run the new tests and existing related ones.

### Task 6: Frontend event helpers + context

**Files:** Create `frontend/src/lib/events.ts`, `frontend/src/state/EventsContext.tsx`, `frontend/src/lib/events.test.ts`; modify `frontend/src/lib/api.ts` (add `parseSseBlock` / `openSseStream` with `id` support while keeping `openEventStream`), `frontend/src/lib/types.ts` (ExecutionEvent type), `frontend/src/App.tsx`, `frontend/src/test/utils.tsx`.

**Interfaces:**
- `ExecutionEvent` type in `types.ts`.
- `events.ts`: `applyExecutionEvent(ids: Set<number>, list: ExecutionEvent[], event, cap=3000)`, `eventTag(type)`, `eventCategory(type): "task"|"agent"|"tool"|"approval"|"browser"|"file"|"finding"|"system"`, `toneForEvent`, `formatClock(iso)`, `isToolEvent`.
- `api.ts`: `openEventStream` keeps signature and now also passes `id` in `SseEvent`; add `openResilientEventStream(pathBuilder: (afterSeq: number) => string, onEvent, onStatus, signal)` with backoff handled by caller? Keep reconnect logic in EventsContext: loop `openEventStream` with `after_seq`, backoff 1s→10s, status callbacks.
- `EventsContext`: `{events, status, lastSeq, connectionEpoch}`; on reconnect fetch `/api/events?after_seq=<lastSeq>` and merge; clears nothing silently.
- App wraps `EventsProvider` under `BackendProvider`; test utils too (mocked api has no openEventStream -> context must catch and stay "offline" without crashing).

- [ ] Tests for helpers (dedupe, cap, tags/categories).
- [ ] Test EventsContext with mocked `openEventStream`: connects with `after_seq=0`, appends, ignores duplicate `seq`, reconnects with `after_seq=<max>`.
- [ ] Run `npx vitest run src/lib/events.test.ts`.

### Task 7: Reference shell + assets + CSS

**Files:** Create `frontend/scripts/extract_reference_assets.py` (one-time developer script, not run at runtime), `frontend/public/fonts/*.woff2`, `frontend/public/fonts/LICENSE.txt`, `frontend/public/agenthat-mark.png`, `frontend/src/styles/reference.css`; rewrite `frontend/src/styles/tokens.css`; modify `AppShell.tsx`, `nav.ts`, `main.tsx`; remove Sidebar/TopBar usage.

- Extract assets from `docs/reference/agenthat-workstation-page1.html` manifest (uuids `32a20514...` Fira Mono latin, `fec263a0...` Rajdhani 700 latin, `22bc...` logo png).
- Shell markup: `<header class="ws-header">` logo, name, nav `<button class="ws-tab">` skewed, MORE dropdown, spacer, project select, connection pill, Stop button.
- `reference.css`: tokens mapping for all old classes (panels, buttons, inputs, tables, badges, modals, toasts, page headers, split/grid), compact density, sharp corners, black bg, fonts.
- [ ] Run `npm run build` after Task 7 and fix errors.

### Task 8: Workspace page

**Files:** Rewrite `frontend/src/pages/AgentPage.tsx`; create `frontend/src/components/workspace/*` (LogStream, ChatPanel, ApprovalCard reuse, ToolDetail, BrowserMini, FileList, ColumnSplitter helpers) or keep in fewer files; create `frontend/src/pages/AgentPage.test.tsx` replacing old tests; add `messages` to `lib/agent.ts`.

- Layout grid columns from state `{left, right, leftCollapsed, rightCollapsed}` persisted to localStorage; drag handle via pointer events (min 220, max 420 left; 320..640 right; center keeps >= 360).
- Data: projects context current project; tasks `/api/agent/tasks?project_id=`; selected task; refresh task on relevant events (debounced 150 ms) and poll every 2 s while non-terminal (fallback only).
- Events for selected task from `useEvents()`, optional filter "This task / This project / All". Default: selected task's events; if none, project events.
- Chat: from events (`agent.message`) + `/api/agent/tasks/{id}/messages`; send posts; refresh messages; helper text per state; disabled when terminal or empty.
- ApprovalCard: reuse, add `execution_id` and risk fields optionally.
- Keyboard/aria: buttons labelled, log rows are buttons, panels have aria-labels, collapse toggles labelled "Hide tasks panel"/"Show tasks panel" etc.
- [ ] Tests: approval approve/reject POSTs; create+start task; steering send with running task -> POST message, shows queued; terminal task -> input disabled and message; log row shows `[tool.started]`; click tool row shows Tool detail; collapse toggles.
- [ ] Run `npx vitest run src/pages/AgentPage.test.tsx`.

### Task 9: Restyle check of other pages + routes

- Add `/workspace` route, redirect `/` and `/agent` to `/workspace`; MORE menu links to Overview, Projects, Evidence, Browser, Terminal.
- Update `nav.ts` entries to the new tab model.
- Check each page for hard-coded dark colors not covered by overrides (grep `#0|#1|rgba(31` in pages) and replace only where needed.
- [ ] Run `npm run build` and full `npx vitest run`.

### Task 10: Verification and docs

- [ ] `python -m pytest tests -q` (all pass).
- [ ] `cd frontend && npm run build` and `npx vitest run`.
- [ ] `cd frontend/src-tauri && cargo check`.
- [ ] Launch `python -m agenthat`, capture desktop screenshots to confirm the native window and three-column layout; exercise tabs and workspace if input automation works; otherwise report what was not seen.
- [ ] Update `CHANGELOG.md`, `TRACE.md`, `PROJECT_BRAIN.md`, `.gitignore`.
