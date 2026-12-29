"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import { Button, ErrorNote, Panel, TextArea } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { formatTime } from "@/lib/chat";
import { PlanDecision } from "@/components/approvals/plan-decision";
import { PlanDetails } from "@/components/objectives/plan-details";
import { formatCost, isInProgress, objectivesApi, STATUS_LABELS, type Objective } from "@/lib/objectives";

const MAX_LENGTH = 2000;
// While ZIVA plans or the agents work, the list is checked again this often to show progress.
const REFRESH_MS = 3000;

export function ObjectivesPanel({ projectId }: { projectId: string }) {
  const [objectives, setObjectives] = useState<Objective[] | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const load = useCallback(
    () =>
      objectivesApi
        .list(projectId)
        .then((loaded) => {
          setObjectives(loaded);
          setLoadFailed(false);
        })
        .catch(() => setLoadFailed(true)),
    [projectId],
  );

  useEffect(() => {
    void load();
  }, [load]);

  const inProgress = objectives?.some((objective) => isInProgress(objective.status)) ?? false;
  useEffect(() => {
    if (!inProgress) return;
    const timer = setInterval(() => void load(), REFRESH_MS);
    return () => clearInterval(timer);
  }, [inProgress, load]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const text = draft.trim();
    if (!text || sending) return;
    setSending(true);
    setProblem(null);
    try {
      const created = await objectivesApi.create(projectId, text);
      setObjectives((current) => [created, ...(current ?? [])]);
      setDraft("");
    } catch (error) {
      setProblem(error instanceof ApiError ? error.message : "ZIVA could not be reached. Try again.");
    } finally {
      setSending(false);
    }
  }

  return (
    <Panel className="mt-6">
      <h2 className="text-lg font-semibold">Objectives</h2>
      <p className="mt-1 text-sm text-text/70">
        Give ZIVA an objective. It drafts a plan of tasks for its agents, and nothing runs until you approve it.
      </p>
      <form onSubmit={submit} className="mt-4 flex flex-col gap-3">
        <TextArea
          id="objective"
          label="New objective"
          placeholder="For example: Plan a school fees reminder feature"
          value={draft}
          maxLength={MAX_LENGTH}
          onChange={(event) => setDraft(event.target.value)}
        />
        {problem && <ErrorNote>{problem}</ErrorNote>}
        <div>
          <Button type="submit" disabled={sending || !draft.trim()}>
            {sending ? "Sending…" : "Plan it"}
          </Button>
        </div>
      </form>
      {loadFailed && (
        <div className="mt-4">
          <ErrorNote>The objectives could not be loaded. Reload the page to try again.</ErrorNote>
        </div>
      )}
      {objectives && objectives.length > 0 && (
        <ol aria-label="Objectives" className="mt-6 flex flex-col gap-4">
          {objectives.map((objective) => (
            <ObjectiveItem
              key={objective.id}
              projectId={projectId}
              objective={objective}
              onChanged={() => void load()}
            />
          ))}
        </ol>
      )}
    </Panel>
  );
}

type ItemProps = { projectId: string; objective: Objective; onChanged: () => void };

function ObjectiveItem({ projectId, objective, onChanged }: ItemProps) {
  const { plan, approval } = objective;
  const waiting = objective.status === "awaiting_approval" && approval?.status === "pending";
  return (
    <li className="rounded-lg border border-border bg-background p-4">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <p className="break-words font-medium">{objective.text}</p>
        <span className="shrink-0 self-start rounded-full border border-border px-3 py-0.5 text-xs text-accent">
          {objective.status === "failed" && !plan ? "Planning failed" : STATUS_LABELS[objective.status]}
        </span>
      </div>
      <p className="mt-1 text-xs text-text/60">
        Set {formatTime(objective.created_at)}
        {objective.total_cost_usd && Number(objective.total_cost_usd) > 0 && (
          <> · Cost so far {formatCost(objective.total_cost_usd)}</>
        )}
      </p>
      {objective.error && (
        <div className="mt-3">
          <ErrorNote>{objective.error}</ErrorNote>
        </div>
      )}
      {plan && <PlanDetails plan={plan} />}
      {waiting && approval && <PlanDecision projectId={projectId} approval={approval} onDecided={onChanged} />}
    </li>
  );
}
