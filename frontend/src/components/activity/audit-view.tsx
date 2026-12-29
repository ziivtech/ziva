"use client";

import { useCallback, useEffect, useState } from "react";

import { ProjectFilter } from "@/components/activity/project-filter";
import { Button, ErrorNote } from "@/components/ui";
import { activityApi, type AuditEntry } from "@/lib/activity";
import { formatTime } from "@/lib/chat";

const PAGE_SIZE = 100;

/** The audit log: every significant action, newest first. Entries can never be changed. */
export function AuditView() {
  const [projectId, setProjectId] = useState("");
  const [entries, setEntries] = useState<AuditEntry[] | null>(null);
  const [hasMore, setHasMore] = useState(false);
  const [loadFailed, setLoadFailed] = useState(false);

  const loadPage = useCallback(
    (beforeId?: number) =>
      activityApi
        .audit({ project_id: projectId || undefined, before_id: beforeId, limit: PAGE_SIZE })
        .then((page) => {
          setEntries((current) => (beforeId ? [...(current ?? []), ...page] : page));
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
      <h1 className="text-2xl font-semibold tracking-tight">Audit log</h1>
      <p className="mt-1 text-sm text-text/70">
        Every significant action, newest first. Entries are never changed or deleted, and each one is chained to the
        one before it by its fingerprint.
      </p>
      <div className="mt-6">
        <ProjectFilter
          value={projectId}
          onChange={(id) => {
            setEntries(null);
            setProjectId(id);
          }}
        />
      </div>
      {loadFailed && (
        <div className="mt-6">
          <ErrorNote>The audit log could not be loaded. Reload the page to try again.</ErrorNote>
        </div>
      )}
      {entries === null && !loadFailed && (
        <p role="status" className="mt-6 text-text/70">
          Loading the audit log…
        </p>
      )}
      {entries !== null && entries.length === 0 && <p className="mt-6 text-sm text-text/70">No entries.</p>}
      {entries !== null && entries.length > 0 && (
        <ol aria-label="Audit entries" className="mt-6 flex flex-col divide-y divide-border rounded-xl border border-border bg-panel">
          {entries.map((entry) => (
            <EntryItem key={entry.id} entry={entry} />
          ))}
        </ol>
      )}
      {hasMore && entries && (
        <div className="mt-4">
          <Button variant="quiet" onClick={() => void loadPage(entries[entries.length - 1].id)}>
            Show older entries
          </Button>
        </div>
      )}
    </>
  );
}

function actor(entry: AuditEntry): string {
  if (entry.actor_type === "agent") return (entry.actor_id ?? "agent").toUpperCase();
  if (entry.actor_type === "user") return "You";
  return "ZIVA system";
}

function EntryItem({ entry }: { entry: AuditEntry }) {
  const details = Object.entries(entry.details ?? {});
  return (
    <li className="flex flex-col gap-1 px-4 py-3 text-sm">
      <div className="flex flex-col gap-1 sm:flex-row sm:items-baseline sm:justify-between">
        <p className="min-w-0 break-words">
          <span className="font-mono text-accent">{entry.action}</span>
          <span className="text-text/70"> · {actor(entry)}</span>
          {entry.project && <span className="text-text/60"> · {entry.project.name}</span>}
        </p>
        <time dateTime={entry.occurred_at} className="shrink-0 text-xs text-text/60">
          {formatTime(entry.occurred_at)}
        </time>
      </div>
      {details.length > 0 && (
        <dl className="flex flex-wrap gap-x-4 gap-y-0.5 text-xs text-text/70">
          {details.map(([key, value]) => (
            <div key={key} className="min-w-0 break-all">
              <dt className="inline">{key}: </dt>
              <dd className="inline text-text/85">{typeof value === "string" ? value : JSON.stringify(value)}</dd>
            </div>
          ))}
        </dl>
      )}
      <p className="text-xs text-text/40">
        #{entry.id} · fingerprint {entry.hash.slice(0, 12)}
      </p>
    </li>
  );
}
