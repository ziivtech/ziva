"use client";

import { useState } from "react";

import { Button, ErrorNote } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { approvalsApi, type Decision } from "@/lib/approvals";
import { formatTime } from "@/lib/chat";

type Props = {
  projectId: string;
  approval: { id: string; expires_at: string; content_hash: string };
  onDecided: () => void;
};

/** Approve or reject a plan, exactly as it is shown above these buttons. */
export function PlanDecision({ projectId, approval, onDecided }: Props) {
  const [sending, setSending] = useState<Decision | null>(null);
  const [problem, setProblem] = useState<string | null>(null);

  async function decide(decision: Decision) {
    setSending(decision);
    setProblem(null);
    try {
      await approvalsApi.decide(projectId, approval.id, decision, approval.content_hash);
      onDecided();
    } catch (error) {
      setProblem(error instanceof ApiError ? error.message : "The decision could not be sent. Try again.");
      // The plan may have changed, been decided elsewhere or expired: show the current state.
      if (error instanceof ApiError && error.status === 409) onDecided();
    } finally {
      setSending(null);
    }
  }

  return (
    <div className="mt-4 flex flex-col gap-3">
      <p className="text-xs text-text/60">Decide before {formatTime(approval.expires_at)}, or the plan expires.</p>
      {problem && <ErrorNote>{problem}</ErrorNote>}
      <div className="flex flex-col gap-2 sm:flex-row">
        <Button onClick={() => void decide("approve")} disabled={sending !== null}>
          {sending === "approve" ? "Approving…" : "Approve plan"}
        </Button>
        <Button variant="quiet" onClick={() => void decide("reject")} disabled={sending !== null}>
          {sending === "reject" ? "Rejecting…" : "Reject"}
        </Button>
      </div>
    </div>
  );
}
