import { DocumentView } from "@/components/objectives/document-view";
import { ErrorNote } from "@/components/ui";
import { formatCost, TASK_LABELS, type Objective, type PlannedTask } from "@/lib/objectives";

type Plan = NonNullable<Objective["plan"]>;

/** A plan: the summary, every task with its brief and progress, and what planning cost. */
export function PlanDetails({ plan }: { plan: Plan }) {
  return (
    <div className="mt-4">
      <h3 className="text-sm font-semibold">Plan</h3>
      <p className="mt-1 whitespace-pre-line text-sm text-text/85">{plan.summary}</p>
      <ol aria-label="Tasks" className="mt-3 flex flex-col gap-2">
        {plan.tasks.map((task) => (
          <TaskItem key={task.position} task={task} />
        ))}
      </ol>
      {plan.cost_usd && <p className="mt-3 text-xs text-text/60">Planning cost {formatCost(plan.cost_usd)}.</p>}
    </div>
  );
}

function TaskItem({ task }: { task: PlannedTask }) {
  return (
    <li className="rounded-lg border border-border/70 p-3">
      <div className="flex flex-col gap-1 sm:flex-row sm:items-start sm:justify-between">
        <details className="min-w-0 flex-1">
          <summary className="cursor-pointer text-sm">
            <span className="font-semibold text-accent">{task.agent.toUpperCase()}</span> · {task.position}.{" "}
            {task.title}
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
        {task.status !== "proposed" && (
          <span className="shrink-0 self-start text-xs text-text/70">{TASK_LABELS[task.status]}</span>
        )}
      </div>
      {task.error && (
        <div className="mt-2">
          <ErrorNote>{task.error}</ErrorNote>
        </div>
      )}
      {task.document && (
        <details className="mt-2 rounded-lg border border-border bg-panel p-3">
          <summary className="cursor-pointer text-sm font-semibold text-accent">
            Read the document: {task.document.title}
          </summary>
          <div className="mt-2">
            <DocumentView content={task.document.content} />
          </div>
        </details>
      )}
    </li>
  );
}
