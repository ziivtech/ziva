import { api } from "@/lib/api";

export type ObjectiveStatus = "planning" | "awaiting_approval" | "approved" | "rejected" | "expired" | "failed";

export type PlannedTask = {
  position: number;
  agent: string;
  title: string;
  brief: string;
  done_when: string;
  depends_on: number[];
  status: string;
};

export type Objective = {
  id: string;
  text: string;
  status: ObjectiveStatus;
  error: string | null;
  created_at: string;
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
  rejected: "Rejected",
  expired: "Approval expired",
  failed: "Planning failed",
};

/** Costs are tiny, so show enough digits for them not to read as zero. */
export function formatCost(usd: string): string {
  const amount = Number(usd);
  return amount < 0.01 ? `$${amount.toFixed(4)}` : `$${amount.toFixed(2)}`;
}
