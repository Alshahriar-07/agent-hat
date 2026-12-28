# AgentHat Workstation and Live Execution Design

## Intent

Recreate the supplied AgentHat workstation as the application's Agent page while preserving the existing Tauri 2, React, FastAPI, SQLite, broker, approval, terminal, browser, and provider architecture. The workstation must show real persisted execution events and must not represent mock or simulated activity as live.

## Goals

- Replace the Agent page with a dense three-column workstation while keeping all existing application pages and routes.
- Present project/task/task-history state, the live execution timeline, tool output, approvals, browser state, file activity, findings, and selected-event metadata.
- Use the existing persisted `execution_events` table and `/api/events/stream` SSE transport for real-time delivery.
- Preserve policy and approval checks; approval controls must call the existing backend task approval/rejection routes.
- Preserve task history across application restarts and prevent duplicate events in the UI.
- Add reconnect and connection-state handling without breaking the existing legacy task SSE stream.

## Non-goals

- No rewrite of the backend architecture or replacement of Tauri.
- No fabricated demo events or decorative live logs in production.
- No claims of network interception, native browser automation, host-wide file monitoring, or terminal streaming that is not implemented.
- No packaging or installer work.
- No weakening of scope enforcement or approval policy.

## Approaches

1. Replace the full application shell with the reference layout.
   - Rejected: it would remove the existing dedicated navigation and other working pages.
2. Add a separate mock workstation route.
   - Rejected: it could confuse demonstration data with real execution and duplicates the event architecture.
3. Evolve the existing Agent route into the workstation while preserving the shared shell, routes, and backend services.
   - Selected: it reuses the existing navigation and all working functionality while concentrating real activity in the primary workspace.

## Architecture

The Agent page becomes a resizable/collapsible three-panel workspace using existing React state and CSS. The existing global execution-event SSE API is the primary event source for all project/task activity. The task-specific stream remains a compatibility source or is retained only until the global stream's event contract is complete.

The backend continues to emit typed events through `ExecutionEventService`; events are sanitized and persisted before broadcast. Existing broker, orchestrator, terminal, browser, file, finding, evidence, and observation emitters provide real sources. Any unimplemented source is rendered as "unavailable" or "not recorded" rather than populated with synthetic data.

The frontend keeps a per-stream `last_seq` cursor, deduplicates events by event ID, filters by project/task, and reconnects with the persisted cursor. The connection indicator derives only from stream lifecycle and HTTP errors.

## Visual system

- Near-black/black base, white and muted gray text, thin low-contrast borders.
- Rajdhani for headings and compact technical labels; Fira Mono or existing equivalent for technical text.
- Three-column Agent layout sized for the current 1440x900 Tauri window.
- Left: project/task navigation, task status, stage, tool summary.
- Center: task prompt, chronological execution timeline, live log, approval controls, and task controls.
- Right: browser state, file activity, workspace changes, and selected-event details.
- Preserve the existing top bar/sidebar for navigation to dedicated pages.

## Builder decisions

- Event type and payload contracts remain those already represented by `ExecutionEventService`.
- Frontend event types use `execution_id`, `timestamp`, `source`, `status`, `summary`, and `payload`.
- A selected event is a detail view; it never sends approval or executes any operation by itself.
- Panel collapse/resizing preferences may use existing local storage only if no sensitive state is stored.

