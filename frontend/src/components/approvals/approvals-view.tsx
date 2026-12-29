"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { PlanDecision } from "@/components/approvals/plan-decision";
import { PlanDetails } from "@/components/objectives/plan-details";
import { ErrorNote, Panel } from "@/components/ui";
import { approvalsApi, DECIDED_LABELS, type Approval } from "@/lib/approvals";
import { formatTime } from "@/lib/chat";

export function ApprovalsView() {
  const [approvals, setApprovals] = useState<Approval[] | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);

  const load = useCallback(
    () =>
      approvalsApi
        .list()
        .then((loaded) => {
          setApprovals(loaded);
          setLoadFailed(false);
        })
        .catch(() => setLoadFailed(true)),
    [],
  );

  useEffect(() => {
    void load();
  }, [load]);

  const waiting = approvals?.filter((approval) => approval.status === "pending") ?? [];
  const decided = approvals?.filter((approval) => approval.status !== "pending") ?? [];

  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">Approvals</h1>
      <p className="mt-1 text-sm text-text/70">
        Plans wait here for your decision. Each approval is for the plan exactly as shown, works once, and expires after
        24 hours.
      </p>
      {loadFailed && (
        <div className="mt-6">
          <ErrorNote>The approvals could not be loaded. Reload the page to try again.</ErrorNote>
        </div>
      )}
      {approvals === null && !loadFailed && (
        <p role="status" className="mt-6 text-text/70">
          Loading approvals…
        </p>
      )}
      {approvals !== null && (
        <>
          <h2 className="mt-8 text-lg font-semibold">Waiting for you</h2>
          {waiting.length === 0 ? (
            <p className="mt-2 text-sm text-text/70">Nothing is waiting for your decision.</p>
          ) : (
            <ol aria-label="Waiting for you" className="mt-3 flex flex-col gap-4">
              {waiting.map((approval) => (
                <li key={approval.id}>
                  <WaitingApproval approval={approval} onDecided={() => void load()} />
                </li>
              ))}
            </ol>
          )}
          {decided.length > 0 && (
            <>
              <h2 className="mt-10 text-lg font-semibold">Decided</h2>
              <ol aria-label="Decided" className="mt-3 flex flex-col gap-2">
                {decided.map((approval) => (
                  <DecidedApproval key={approval.id} approval={approval} />
                ))}
              </ol>
            </>
          )}
        </>
      )}
    </>
  );
}

function WaitingApproval({ approval, onDecided }: { approval: Approval; onDecided: () => void }) {
  const objective = approval.objective;
  return (
    <Panel className="p-4 sm:p-6">
      <ProjectLink approval={approval} />
      <p className="mt-1 break-words font-medium">{objective?.text ?? approval.title}</p>
      <p className="mt-1 text-xs text-text/60">Requested {formatTime(approval.created_at)}</p>
      {objective?.plan && <PlanDetails plan={objective.plan} />}
      <PlanDecision projectId={approval.project.id} approval={approval} onDecided={onDecided} />
    </Panel>
  );
}

function DecidedApproval({ approval }: { approval: Approval }) {
  const when = approval.decided_at ?? approval.expires_at;
  return (
    <li className="flex flex-col gap-1 rounded-lg border border-border bg-panel px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
      <div className="min-w-0">
        <ProjectLink approval={approval} />
        <p className="break-words text-sm">{approval.objective?.text ?? approval.title}</p>
      </div>
      <p className="shrink-0 text-xs text-text/70">
        {DECIDED_LABELS[approval.status]} · {formatTime(when)}
      </p>
    </li>
  );
}

function ProjectLink({ approval }: { approval: Approval }) {
  return (
    <Link href={`/projects/${approval.project.id}`} className="text-xs text-accent hover:underline">
      {approval.project.name}
    </Link>
  );
}
