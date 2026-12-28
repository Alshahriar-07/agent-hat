CREATE TABLE IF NOT EXISTS execution_events (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  id TEXT NOT NULL UNIQUE,
  project_id TEXT,
  task_id TEXT,
  execution_id TEXT,
  event_type TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'info',
  summary TEXT NOT NULL DEFAULT '',
  payload TEXT NOT NULL DEFAULT '{}',
  source TEXT NOT NULL DEFAULT 'agent',
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_exec_events_task ON execution_events(task_id, seq);
CREATE INDEX IF NOT EXISTS idx_exec_events_project ON execution_events(project_id, seq);
CREATE INDEX IF NOT EXISTS idx_exec_events_type ON execution_events(event_type, seq);

CREATE TABLE IF NOT EXISTS task_messages (
  id TEXT PRIMARY KEY,
  task_id TEXT NOT NULL REFERENCES agent_tasks(id) ON DELETE CASCADE,
  content TEXT NOT NULL,
  state TEXT NOT NULL DEFAULT 'queued',
  created_at TEXT NOT NULL,
  delivered_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_task_messages_task ON task_messages(task_id, created_at);

ALTER TABLE tool_runs ADD COLUMN rationale TEXT;
