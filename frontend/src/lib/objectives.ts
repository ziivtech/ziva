import { api } from "@/lib/api";

export type ObjectiveStatus =
  | "planning"
  | "awaiting_approval"
  | "approved"
  | "working"
  | "done"
  | "rejected"
  | "expired"
  | "failed";

export type TaskStatus = "proposed" | "waiting" | "running" | "done" | "failed" | "cancelled";

export type TaskDocument = { id: string; title: string; content: string; created_at: string };

export type PlannedTask = {
  position: number;
  agent: string;
  title: string;
  brief: string;
  done_when: string;
  depends_on: number[];
  status: TaskStatus;
  error?: string | null;
  document?: TaskDocument | null;
};

export type Objective = {
  id: string;
  text: string;
  status: ObjectiveStatus;
  error: string | null;
  created_at: string;
  /** Everything spent on this objective so far: planning and every agent's runs. */
  total_cost_usd?: string;
  plan: { id: string; summary: string; cost_usd: string | null; tasks: PlannedTask[] } | null;
  approval: { id: string; status: string; expires_at: string; content_hash: string } | null;
};

const objectivesPath = (projectId: string) => `/projects/${encodeURIComponent(projectId)}/objectives`;

export const objectivesApi = {
  list: (projectId: string) => api<Objective[]>(objectivesPath(projectId)),
  create: (projectId: string, text: string) =>
    api<Objective>(objectivesPath(projectId), { method: "POST", json: { text } }),
};

export const STATUS_LABELS: Record<ObjectiveStatus, string> = {
  planning: "ZIVA is drafting the plan",
  awaiting_approval: "Waiting for your approval",
  approved: "Approved",
  working: "Agents at work",
  done: "Done",
  rejected: "Rejected",
  expired: "Approval expired",
  failed: "Stopped",
};

export const TASK_LABELS: Record<TaskStatus, string> = {
  proposed: "Proposed",
  waiting: "Waiting",
  running: "Working on it",
  done: "Done",
  failed: "Failed",
  cancelled: "Cancelled",
};

/** Objectives in these states change on their own, so the page checks them again. */
export function isInProgress(status: ObjectiveStatus): boolean {
  return status === "planning" || status === "approved" || status === "working";
}

/** Costs are tiny, so show enough digits for them not to read as zero. */
export function formatCost(usd: string): string {
  const amount = Number(usd);
  return amount > 0 && amount < 0.01 ? `$${amount.toFixed(4)}` : `$${amount.toFixed(2)}`;
}
