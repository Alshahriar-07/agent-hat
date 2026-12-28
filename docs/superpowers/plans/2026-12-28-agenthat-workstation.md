# AgentHat Workstation and Live Execution Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Convert the existing Agent page into a real, three-column AgentHat workstation backed by persisted live execution events.

**Architecture:** Reuse the existing Tauri shell, React pages, FastAPI services, SQLite event store, broker, approval routes, terminal, browser, file watcher, and findings. Add a resilient frontend execution-event subscription and replace the Agent page presentation with a dense workstation without changing backend authorization boundaries.

**Tech Stack:** Tauri 2, React 19, TypeScript, Vite, FastAPI, SQLite, Server-Sent Events, Python 3.12.

**Spec:** `docs/superpowers/specs/2026-12-28-agenthat-workstation-design.md`

## Global Constraints

- Work continuously through implementation stages without rebuilding or discarding working functionality.
- Never present fabricated or demo execution activity as real.
- Never expose API keys, bearer tokens, cookies, authorization values, or unrelated workspace files in events or UI.
- Preserve approved scope/policy checks and route approval buttons through backend endpoints.
- Preserve `python -m agenthat` as the source launch workflow.
- Use existing dependencies; do not add unnecessary packages.
- Update `CHANGELOG.md`, `TRACE.md`, and `PROJECT_BRAIN.md` after implementation.

## Review Focus

- Stream reconnects after disconnection: preserve `last_seq`, replay only missing persisted events, and show a real connection state. Tests: frontend reconnect/dedup case.
- A task switch must not leak events from another task or project: filter by active IDs and clear or replace UI state. Tests: frontend task-filter case.
- Duplicate SSE delivery must not duplicate timeline rows or counters: deduplicate by event ID and merge event updates. Tests: frontend duplicate-event case.
- Approval remains backend-authorized: UI controls call existing approve/reject routes only and never execute tools directly. Tests: existing approval tests plus workstation action test.
- Unimplemented live sources stay unavailable: no browser/file/terminal sample rows unless their real backend event exists. Tests: empty-state rendering.

---

### Task 1: Add typed frontend execution event support

**Files:**
- Modify: `frontend/src/lib/types.ts`
- Modify: `frontend/src/lib/api.ts`
- Test: `frontend/src/test/`

**Interfaces:**
- Consumes: `GET /api/events`, `GET /api/events/stream`.
- Produces: `ExecutionEvent`, `ExecutionStreamState`, `openExecutionEventStream(...)`.

- [ ] **Step 1: Add failing frontend tests for event deduplication and task/project filtering.**

Add tests in an existing Vitest test module proving an event list with duplicate IDs retains one row and events from another project/task are excluded.

- [ ] **Step 2: Run `cd frontend && npx vitest run` and verify the new tests fail.**

- [ ] **Step 3: Add `ExecutionEvent` and `ExecutionStreamState` types to `frontend/src/lib/types.ts`.**

- [ ] **Step 4: Extend `frontend/src/lib/api.ts` with a reconnecting global execution stream helper that accepts `afterSeq`, project/task filters, abort signal, and event/cursor/status callbacks.**

- [ ] **Step 5: Run the targeted frontend test and `cd frontend && npx vitest run`; both must pass.**

### Task 2: Convert the Agent page into the three-column workstation

**Files:**
- Modify: `frontend/src/pages/AgentPage.tsx`
- Modify: `frontend/src/styles/app.css`
- Create: `frontend/src/components/workstation/WorkstationLeft.tsx`
- Create: `frontend/src/components/workstation/WorkstationCenter.tsx`
- Create: `frontend/src/components/workstation/WorkstationRight.tsx`

**Interfaces:**
- Consumes: `AgentTask[]`, active task, `ExecutionEvent[]`, stream state.
- Produces: existing task create/start/pause/resume/cancel/approve/reject actions.

- [ ] **Step 1: Add failing tests for workstation empty, live, waiting-approval, and task-switch states.**

- [ ] **Step 2: Run `cd frontend && npx vitest run` and confirm the new tests fail.**

- [ ] **Step 3: Implement the left panel with project selector context, task history, status, current step, tool counts, and processing state.**

- [ ] **Step 4: Implement the center panel with task prompt, chronological timeline, live log, selected event detail, approval controls, and task controls.**

- [ ] **Step 5: Implement the right panel with real browser/session state, file event list, workspace changes, and selected execution metadata.**

- [ ] **Step 6: Add compact workstation CSS matching near-black borders and Rajdhani/Fira Mono technical typography.**

- [ ] **Step 7: Run targeted and full Vitest suites; confirm pass.**

### Task 3: Make event subscription authoritative and persistent

**Files:**
- Modify: `frontend/src/pages/AgentPage.tsx`
- Modify: `frontend/src/lib/api.ts`
- Test: `tests/test_execution_events.py`

**Interfaces:**
- Consumes: `/api/events/stream`, `/api/events`.
- Produces: deduplicated event state, connection status, selected task events.

- [ ] **Step 1: Add failing tests for stream replay after cursor and task/project filtering.**

- [ ] **Step 2: Run `python -m pytest tests/test_execution_events.py tests/test_events_api.py -q`; verify failures if the missing behavior is not yet covered.**

- [ ] **Step 3: Wire the Agent page to the global execution stream, preserving `last_seq` and deduplicating events by ID.**

- [ ] **Step 4: Remove demo/fake data paths and ensure stream fallback only refreshes task state, never inventing events.**

- [ ] **Step 5: Add reconnection scheduling with bounded backoff and connection status values: connecting, connected, reconnecting, disconnected.**

- [ ] **Step 6: Run targeted backend and frontend tests; confirm pass.**

### Task 4: Complete tool lifecycle and approval observability

**Files:**
- Modify: `agenthat/backend/services/broker.py`
- Modify: `agenthat/backend/agents/orchestrator.py`
- Modify: `frontend/src/components/workstation/WorkstationCenter.tsx`
- Test: `tests/test_agent_events.py`
- Test: `tests/test_agent_approval.py`
- Test: `tests/test_tool_broker.py`

**Interfaces:**
- Consumes: broker approval/tool lifecycle and orchestrator task events.
- Produces: `tool.queued`, `tool.started`, `tool.output`, `tool.completed`, `tool.failed`, approval event payloads.

- [ ] **Step 1: Write failing tests for queued/running/completed/failed event ordering and approval payload fields.**

- [ ] **Step 2: Run targeted tests and verify they fail before implementation.**

- [ ] **Step 3: Extend existing broker/orchestrator emit calls to include execution ID, rationale, bounded input summary, output summary, exit code, timestamps, and redacted error information where currently absent.**

- [ ] **Step 4: Render tool cards/rows from real events with expandable input/output and preserve approval buttons on the backend route.**

- [ ] **Step 5: Run targeted tests and full backend suite; confirm pass.**

### Task 5: Integrate real browser and file activity context

**Files:**
- Modify: `agenthat/backend/services/browser.py`
- Modify: `agenthat/backend/services/files.py`
- Modify: `frontend/src/components/workstation/WorkstationRight.tsx`
- Test: `tests/test_browser_api.py`
- Test: `tests/test_events_api.py`

**Interfaces:**
- Consumes: browser session/history events and workspace file-watcher events.
- Produces: browser navigation/page state and project-relative file operation rows.

- [ ] **Step 1: Add failing tests for browser navigation/listening and file created/modified/deleted event association.**

- [ ] **Step 2: Run targeted tests and verify failures for missing payload fields.**

- [ ] **Step 3: Correct browser/file event payloads to include project/task where available and workspace-relative paths.**

- [ ] **Step 4: Render browser URL/title/loading/error state and file operations only from real events or backend session state.**

- [ ] **Step 5: Run targeted tests; confirm pass.**

### Task 6: Integrate terminal and findings context

**Files:**
- Modify: `agenthat/backend/services/terminal.py`
- Modify: `frontend/src/components/workstation/WorkstationCenter.tsx`
- Modify: `frontend/src/components/workstation/WorkstationRight.tsx`
- Test: `tests/test_terminal_api.py`
- Test: `tests/test_findings.py`

**Interfaces:**
- Consumes: terminal session events/output and findings API.
- Produces: terminal lifecycle/output details and confirmed/potential/unverified finding labels.

- [ ] **Step 1: Add failing tests for terminal stdout/stderr/exit-code event payload and finding review-status rendering.**

- [ ] **Step 2: Run targeted tests and verify failures.**

- [ ] **Step 3: Ensure terminal events contain session ID, shell, state, bounded output, and exit code while retaining redaction.**

- [ ] **Step 4: Add right/center rendering for real finding drafts and terminal/tool context with explicit unsupported states where no native stream exists.**

- [ ] **Step 5: Run targeted tests; confirm pass.**

### Task 7: Responsive visual verification and documentation

**Files:**
- Modify: `frontend/src/styles/app.css`
- Modify: `CHANGELOG.md`
- Modify: `TRACE.md`
- Modify: `PROJECT_BRAIN.md`
- Modify: relevant `PLAN/` documents if architecture changes

- [ ] **Step 1: Add or update Vitest coverage for workstation layout and connection/empty states.**

- [ ] **Step 2: Run `python -m pytest tests -q`, `cd frontend && npm run build`, `cd frontend && npx vitest run`, and `cd frontend/src-tauri && cargo check`.**

- [ ] **Step 3: Launch `python -m agenthat` and inspect the Agent workstation in the native window at 1440×900 and minimum supported window size.**

- [ ] **Step 4: Verify major pages remain navigable and do not regress, then stop the app and confirm no backend/process leftovers.**

- [ ] **Step 5: Update changelog, trace, project brain, and relevant plan documents with implemented event architecture, limitations, and remaining work.**

- [ ] **Step 6: Run final verification commands and record exact pass/fail results.**
