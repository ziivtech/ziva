import { api } from "@/lib/api";
import type { Objective } from "@/lib/objectives";

export type ApprovalStatus = "pending" | "approved" | "rejected" | "expired";
export type Decision = "approve" | "reject";

export type Approval = {
  id: string;
  kind: "plan";
  title: string;
  status: ApprovalStatus;
  content_hash: string;
  created_at: string;
  expires_at: string;
  decided_at: string | null;
  project: { id: string; name: string };
  objective: Objective | null;
};

export const DECIDED_LABELS: Record<ApprovalStatus, string> = {
  pending: "Waiting",
  approved: "Approved",
  rejected: "Rejected",
  expired: "Expired",
};

export const approvalsApi = {
  list: () => api<Approval[]>("/approvals"),
  /** The hash of what the CEO was shown goes with the decision, so it applies only to that. */
  decide: (projectId: string, approvalId: string, decision: Decision, contentHash: string) =>
    api<Approval>(
      `/projects/${encodeURIComponent(projectId)}/approvals/${encodeURIComponent(approvalId)}/decision`,
      { method: "POST", json: { decision, content_hash: contentHash } },
    ),
};
