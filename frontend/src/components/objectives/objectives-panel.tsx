"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import { Button, ErrorNote, Panel, TextArea } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { formatTime } from "@/lib/chat";
import { formatCost, objectivesApi, STATUS_LABELS, type Objective, type PlannedTask } from "@/lib/objectives";

const MAX_LENGTH = 2000;
// While ZIVA is drafting, the list is checked again this often, to show the plan when it is saved.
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

  const drafting = objectives?.some((objective) => objective.status === "planning") ?? false;
  useEffect(() => {
    if (!drafting) return;
    const timer = setInterval(() => void load(), REFRESH_MS);
    return () => clearInterval(timer);
  }, [drafting, load]);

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
            <ObjectiveItem key={objective.id} objective={objective} />
          ))}
        </ol>
      )}
    </Panel>
  );
}

function ObjectiveItem({ objective }: { objective: Objective }) {
  const { plan, approval } = objective;
  return (
    <li className="rounded-lg border border-border bg-background p-4">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <p className="break-words font-medium">{objective.text}</p>
        <span className="shrink-0 self-start rounded-full border border-border px-3 py-0.5 text-xs text-accent">
          {STATUS_LABELS[objective.status]}
        </span>
      </div>
      <p className="mt-1 text-xs text-text/60">Set {formatTime(objective.created_at)}</p>
      {objective.error && (
        <div className="mt-3">
          <ErrorNote>{objective.error}</ErrorNote>
        </div>
      )}
      {plan && (
        <div className="mt-4">
          <h3 className="text-sm font-semibold">Plan</h3>
          <p className="mt-1 whitespace-pre-line text-sm text-text/85">{plan.summary}</p>
          <ol aria-label="Tasks" className="mt-3 flex flex-col gap-2">
            {plan.tasks.map((task) => (
              <TaskItem key={task.position} task={task} />
            ))}
          </ol>
          <p className="mt-3 text-xs text-text/60">
            {plan.cost_usd && <>Planning cost {formatCost(plan.cost_usd)}. </>}
            {approval?.status === "pending" && (
              <>
                Approve or reject it before {formatTime(approval.expires_at)}. Approving comes in the next build step.
              </>
            )}
          </p>
        </div>
      )}
    </li>
  );
}

function TaskItem({ task }: { task: PlannedTask }) {
  return (
    <li className="rounded-lg border border-border/70 p-3">
      <details>
        <summary className="cursor-pointer text-sm">
          <span className="font-semibold text-accent">{task.agent.toUpperCase()}</span> · {task.position}. {task.title}
          {task.depends_on.length > 0 && (
            <span className="text-text/60"> (after task {task.depends_on.join(", ")})</span>
          )}
        </summary>
        <p className="mt-2 whitespace-pre-line text-sm text-text/85">{task.brief}</p>
        <p className="mt-2 text-sm">
          <span className="text-text/60">Done when: </span>
          {task.done_when}
        </p>
      </details>
    </li>
  );
}
