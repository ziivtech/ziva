import { api } from "@/lib/api";

type ProjectRef = { id: string; name: string };

export type AgentState = {
  agent: string;
  working_on: { project: ProjectRef; doing: string; started_at: string } | null;
  month_usd: string;
};

export type Overview = {
  now: string;
  spend: { today_usd: string; month_usd: string; month_limit_usd: string };
  agents: AgentState[];
  waiting: { count: number; items: { id: string; title: string; expires_at: string; project: ProjectRef }[] };
  documents: { id: string; title: string; agent: string; objective: string; project: ProjectRef; created_at: string }[];
};

export type RunStatus = "running" | "succeeded" | "failed" | "limit_reached" | "budget_refused" | "model_refused";

export type Run = {
  id: string;
  project: ProjectRef;
  agent: string;
  agent_version: string;
  model: string;
  status: RunStatus;
  objective: string | null;
  task: string | null;
  requests: number;
  input_tokens: number;
  output_tokens: number;
  cache_read_tokens: number;
  cache_write_tokens: number;
  cost_usd: string;
  cost_limit_usd: string;
  started_at: string;
  finished_at: string | null;
  error: string | null;
  result: string;
  result_is_cut: boolean;
};

export type AuditEntry = {
  id: number;
  occurred_at: string;
  actor_type: "user" | "agent" | "system";
  actor_id: string | null;
  action: string;
  project: ProjectRef | null;
  subject_type: string | null;
  subject_id: string | null;
  details: Record<string, unknown>;
  hash: string;
};

function query(params: Record<string, string | number | undefined>): string {
  const entries = Object.entries(params).filter((entry): entry is [string, string | number] => entry[1] !== undefined);
  return entries.length ? "?" + new URLSearchParams(entries.map(([key, value]) => [key, String(value)])).toString() : "";
}

export const activityApi = {
  overview: () => api<Overview>("/overview"),
  runs: (params: { project_id?: string; before?: string; limit?: number } = {}) =>
    api<Run[]>(`/activity${query(params)}`),
  run: (id: string) => api<Run>(`/activity/${encodeURIComponent(id)}`),
  audit: (params: { project_id?: string; before_id?: number; limit?: number } = {}) =>
    api<AuditEntry[]>(`/audit${query(params)}`),
};

/** What each agent does, in the words used across ZIVA. */
export const AGENT_ROLES: Record<string, string> = {
  ziva: "Planner and coordinator",
  nyansa: "Requirements and research",
  ananse: "Architecture and design",
  sika: "Finance",
  dawuro: "Marketing",
  okyeame: "Secretary",
};

export const RUN_LABELS: Record<RunStatus, string> = {
  running: "Running",
  succeeded: "Succeeded",
  failed: "Failed",
  limit_reached: "Stopped at a limit",
  budget_refused: "Refused: budget",
  model_refused: "Declined by the model",
};

export function formatTokens(count: number): string {
  return count >= 10_000 ? `${Math.round(count / 1000)}k` : count.toLocaleString("en-GB");
}

export function formatDuration(startIso: string, endIso: string | null): string {
  if (!endIso) return "";
  const seconds = Math.max(0, Math.round((Date.parse(endIso) - Date.parse(startIso)) / 1000));
  return seconds < 60 ? `${seconds}s` : `${Math.floor(seconds / 60)}m ${seconds % 60}s`;
}

export function greeting(hour: number): string {
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}
