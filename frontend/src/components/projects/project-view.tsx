"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ChatPanel } from "@/components/chat/chat-panel";
import { ObjectivesPanel } from "@/components/objectives/objectives-panel";
import { ErrorNote, Panel } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { formatDate, projectsApi, type Project } from "@/lib/projects";

type LoadState =
  | { status: "loading" }
  | { status: "missing" }
  | { status: "failed" }
  | { status: "ready"; project: Project };

export function ProjectView({ projectId }: { projectId: string }) {
  const [state, setState] = useState<LoadState>({ status: "loading" });

  useEffect(() => {
    let active = true;
    projectsApi
      .get(projectId)
      .then((project) => active && setState({ status: "ready", project }))
      .catch((error: unknown) => {
        if (!active) return;
        const missing = error instanceof ApiError && (error.status === 404 || error.status === 422);
        setState({ status: missing ? "missing" : "failed" });
      });
    return () => {
      active = false;
    };
  }, [projectId]);

  return (
    <>
      <Link href="/projects" className="text-sm text-accent hover:underline">
        ← All projects
      </Link>
      <div className="mt-4">
        {state.status === "loading" && (
          <p role="status" className="text-text/70">
            Loading project…
          </p>
        )}
        {state.status === "missing" && (
          <Panel>
            <h1 className="text-lg font-semibold">Project not found</h1>
            <p className="mt-1 text-sm text-text/70">It may have been typed wrongly. Go back to all projects.</p>
          </Panel>
        )}
        {state.status === "failed" && <ErrorNote>The project could not be loaded. Reload the page to try again.</ErrorNote>}
        {state.status === "ready" && <ProjectDetails project={state.project} />}
      </div>
    </>
  );
}

function ProjectDetails({ project }: { project: Project }) {
  return (
    <>
      <h1 className="break-words text-2xl font-semibold tracking-tight">{project.name}</h1>
      <p className="mt-1 text-sm text-text/60">Created {formatDate(project.created_at)}</p>
      {project.description && <p className="mt-4 max-w-3xl whitespace-pre-line text-text/85">{project.description}</p>}
      <ObjectivesPanel projectId={project.id} />
      <ChatPanel projectId={project.id} />
    </>
  );
}
