export interface ScopeVersion {
  id: string;
  project_id: string;
  version: number;
  allow_rules: string[];
  deny_rules: string[];
  constraints: Record<string, unknown>;
  confirmed: boolean;
  confirmed_at: string | null;
  created_at: string;
}

export interface ProjectCounts {
  findings: number;
  evidence: number;
  observations: number;
  tasks: number;
  notes: number;
}

export interface Project {
  id: string;
  name: string;
  program: string;
  description: string;
  status: "active" | "archived";
  created_at: string;
  updated_at: string;
  scope: ScopeVersion | null;
  counts?: ProjectCounts;
}

export interface Note {
  id: string;
  project_id: string;
  title: string;
  content: string;
  created_at: string;
  updated_at: string;
}

export interface AuditEvent {
  id: string;
  actor: string;
  action: string;
  resource_type: string;
  resource_id: string;
  decision: string;
  metadata: Record<string, unknown>;
  project_id: string | null;
  created_at: string;
}

export interface ActivityEvent {
  id: string;
  project_id: string | null;
  task_id: string | null;
  event_type: string;
  status: string | null;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface ProviderProfile {
  id: string;
  provider_type: string;
  display_name: string;
  endpoint: string;
  has_credential: boolean;
  last_test_status: string | null;
  metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface ProviderTypeInfo {
  id: string;
  label: string;
  default_base_url: string;
  auth: "api_key" | "none" | "optional";
  supports_model_list: boolean;
  local: boolean;
  hint: string;
}

export interface ModelInfo {
  id: string;
  label?: string;
}

export interface ConnectionTestResult {
  ok: boolean;
  code: string;
  message: string;
  models_count?: number | null;
  latency_ms?: number | null;
}

export interface RoleAssignment {
  role: string;
  provider_profile_id: string | null;
  model_id: string;
  settings: Record<string, unknown>;
  label?: string;
  description?: string;
}

export interface ToolInfo {
  name: string;
  description: string;
  risk_class: "routine" | "elevated" | "destructive";
  capabilities: string[];
  is_builtin: boolean;
  installed?: boolean;
  path?: string | null;
  version?: string | null;
  requires_approval?: boolean;
}

export interface Observation {
  id: string;
  project_id: string;
  task_id: string | null;
  source: string;
  title: string;
  summary: string;
  data: Record<string, unknown>;
  target: string;
  scope_status: string;
  observed_at: string;
  created_at: string;
}

export interface Finding {
  id: string;
  project_id: string;
  task_id: string | null;
  title: string;
  category: string;
  severity: string;
  confidence: string;
  status: string;
  asset: string;
  description: string;
  impact: string;
  remediation: string;
  refs: string[];
  observation_ids: string[];
  created_at: string;
  updated_at: string;
}

export interface EvidenceItem {
  id: string;
  project_id: string;
  finding_id: string | null;
  filename: string;
  rel_path: string;
  sha256: string;
  size: number;
  mime: string;
  source: string;
  kind: string;
  derived_from: string | null;
  notes: string;
  created_at: string;
}

export interface ReportItem {
  id: string;
  project_id: string;
  title: string;
  status: string;
  content: string;
  reviewed: boolean;
  finding_ids: string[];
  issues: string[];
  created_at: string;
  updated_at: string;
}

export interface TaskStep {
  id: string;
  task_id: string;
  sequence: number;
  label: string;
  state: string;
  tool_name: string | null;
  tool_args: Record<string, unknown> | null;
  result: unknown;
  created_at: string;
  updated_at: string;
}

export interface AgentTask {
  id: string;
  project_id: string;
  scope_version_id: string | null;
  title: string;
  prompt: string;
  state: string;
  error: string | null;
  created_at: string;
  updated_at: string;
  finished_at: string | null;
  steps?: TaskStep[];
  pending_approval?: {
    step_id: string;
    tool_name: string;
    args: Record<string, unknown>;
    reason: string;
  } | null;
}

export interface TerminalSessionInfo {
  id: string;
  project_id: string;
  shell: string;
  title: string;
  cwd: string;
  mode: string;
  status: string;
  created_at: string;
}

export interface BrowserSessionInfo {
  id: string;
  project_id: string;
  url: string;
  title: string;
  status: string;
  created_at: string;
  updated_at: string;
}
