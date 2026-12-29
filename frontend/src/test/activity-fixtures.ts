import type { AuditEntry, Overview, Run } from "@/lib/activity";

export const PROJECT = { id: "11111111-1111-1111-1111-111111111111", name: "School fees" };

export function overview(changes: Partial<Overview> = {}): Overview {
  return {
    now: "2026-12-29T10:00:00Z",
    spend: { today_usd: "0.4200", month_usd: "7.5000", month_limit_usd: "30.00" },
    agents: ["ziva", "nyansa", "ananse", "sika", "dawuro", "okyeame"].map((agent) => ({
      agent,
      working_on: null,
      month_usd: "0",
    })),
    waiting: { count: 0, items: [] },
    documents: [],
    ...changes,
  };
}

export function run(changes: Partial<Run> = {}): Run {
  return {
    id: "run-1",
    project: PROJECT,
    agent: "nyansa",
    agent_version: "1+rules1@abc",
    model: "claude-opus-5-6",
    status: "succeeded",
    objective: "Plan a school fees reminder feature",
    task: "Requirements",
    requests: 3,
    input_tokens: 12_400,
    output_tokens: 3_100,
    cache_read_tokens: 0,
    cache_write_tokens: 0,
    cost_usd: "0.1116",
    cost_limit_usd: "0.50",
    started_at: "2026-12-29T10:00:00Z",
    finished_at: "2026-12-29T10:01:35Z",
    error: null,
    result: "# Requirements\n\n1. Must remind parents.",
    result_is_cut: false,
    ...changes,
  };
}

export function auditEntry(changes: Partial<AuditEntry> = {}): AuditEntry {
  return {
    id: 42,
    occurred_at: "2026-12-29T10:02:00Z",
    actor_type: "user",
    actor_id: "user-1",
    action: "approval.approved",
    project: PROJECT,
    subject_type: "approval",
    subject_id: "appr-1",
    details: { kind: "plan" },
    hash: "0123456789abcdef".repeat(4),
    ...changes,
  };
}
