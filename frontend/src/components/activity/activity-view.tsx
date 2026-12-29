"use client";

import { useCallback, useEffect, useState } from "react";

import { ProjectFilter } from "@/components/activity/project-filter";
import { DocumentView } from "@/components/objectives/document-view";
import { Button, ErrorNote } from "@/components/ui";
import { activityApi, formatDuration, formatTokens, RUN_LABELS, type Run } from "@/lib/activity";
import { formatTime } from "@/lib/chat";
import { formatCost } from "@/lib/objectives";

const PAGE_SIZE = 30;

/** Every agent run: who, on what, how it ended, what it used and cost, and what it wrote. */
export function ActivityView() {
  const [projectId, setProjectId] = useState("");
  const [runs, setRuns] = useState<Run[] | null>(null);
  const [hasMore, setHasMore] = useState(false);
  const [loadFailed, setLoadFailed] = useState(false);

  const loadPage = useCallback(
    (before?: string) =>
      activityApi
        .runs({ project_id: projectId || undefined, before, limit: PAGE_SIZE })
        .then((page) => {
          setRuns((current) => (before ? [...(current ?? []), ...page] : page));
          setHasMore(page.length === PAGE_SIZE);
          setLoadFailed(false);
        })
        .catch(() => setLoadFailed(true)),
    [projectId],
  );

  useEffect(() => {
    void loadPage();
  }, [loadPage]);

  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">Activity</h1>
      <p className="mt-1 text-sm text-text/70">Every agent run, newest first, with the tokens it used and what it cost.</p>
      <div className="mt-6">
        <ProjectFilter
          value={projectId}
          onChange={(id) => {
            setRuns(null);
            setProjectId(id);
          }}
        />
      </div>
      {loadFailed && (
        <div className="mt-6">
          <ErrorNote>The activity could not be loaded. Reload the page to try again.</ErrorNote>
        </div>
      )}
      {runs === null && !loadFailed && (
        <p role="status" className="mt-6 text-text/70">
          Loading activity…
        </p>
      )}
      {runs !== null && runs.length === 0 && <p className="mt-6 text-sm text-text/70">No runs yet.</p>}
      {runs !== null && runs.length > 0 && (
        <ol aria-label="Runs" className="mt-6 flex flex-col gap-3">
          {runs.map((run) => (
            <RunItem key={run.id} run={run} />
          ))}
        </ol>
      )}
      {hasMore && runs && (
        <div className="mt-4">
          <Button variant="quiet" onClick={() => void loadPage(runs[runs.length - 1].started_at)}>
            Show older runs
          </Button>
        </div>
      )}
    </>
  );
}

function RunItem({ run }: { run: Run }) {
  const [full, setFull] = useState<string | null>(null);
  const duration = formatDuration(run.started_at, run.finished_at);
  const what = run.task ?? (run.objective ? `Plan: ${run.objective}` : "Chat reply");

  async function showAll() {
    const loaded = await activityApi.run(run.id);
    setFull(loaded.result);
  }

  return (
    <li className="rounded-xl border border-border bg-panel p-4">
      <div className="flex flex-col gap-1 sm:flex-row sm:items-start sm:justify-between">
        <p className="min-w-0 text-sm">
          <span className="font-semibold text-accent">{run.agent.toUpperCase()}</span>
          <span className="text-text/60"> · {run.project.name}</span>
          <span className="block break-words">{what}</span>
        </p>
        <span className="shrink-0 self-start rounded-full border border-border px-3 py-0.5 text-xs">
          {RUN_LABELS[run.status]}
        </span>
      </div>
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1 text-xs text-text/70 sm:grid-cols-4">
        <div>
          <dt className="inline">Started </dt>
          <dd className="inline text-text/90">{formatTime(run.started_at)}</dd>
        </div>
        <div>
          <dt className="inline">Took </dt>
          <dd className="inline text-text/90">{duration || "still running"}</dd>
        </div>
        <div>
          <dt className="inline">Tokens </dt>
          <dd className="inline text-text/90">
            {formatTokens(run.input_tokens)} in · {formatTokens(run.output_tokens)} out
          </dd>
        </div>
        <div>
          <dt className="inline">Cost </dt>
          <dd className="inline text-text/90">
            {formatCost(run.cost_usd)} of {formatCost(run.cost_limit_usd)}
          </dd>
        </div>
      </dl>
      {run.error && (
        <div className="mt-3">
          <ErrorNote>{run.error}</ErrorNote>
        </div>
      )}
      {run.result && (
        <details className="mt-3" onToggle={(event) => event.currentTarget.open && run.result_is_cut && !full && void showAll()}>
          <summary className="cursor-pointer text-sm font-semibold text-accent">Result</summary>
          <div className="mt-2">
            <DocumentView content={full ?? run.result} />
            {run.result_is_cut && !full && <p className="mt-1 text-xs text-text/60">Loading the rest…</p>}
          </div>
        </details>
      )}
      <p className="mt-3 text-xs text-text/50">
        {run.model} · instructions {run.agent_version.split("@")[0]} · {run.requests}{" "}
        {run.requests === 1 ? "request" : "requests"}
      </p>
    </li>
  );
}
