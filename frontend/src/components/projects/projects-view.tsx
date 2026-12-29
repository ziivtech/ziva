"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { NewProjectForm } from "@/components/projects/new-project-form";
import { Button, ErrorNote, Panel } from "@/components/ui";
import { formatDate, projectsApi, type Project } from "@/lib/projects";

type LoadState = { status: "loading" } | { status: "failed" } | { status: "ready"; projects: Project[] };

export function ProjectsView() {
  const router = useRouter();
  const [state, setState] = useState<LoadState>({ status: "loading" });
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    let active = true;
    projectsApi
      .list()
      .then((projects) => active && setState({ status: "ready", projects }))
      .catch(() => active && setState({ status: "failed" }));
    return () => {
      active = false;
    };
  }, []);

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-semibold tracking-tight">Projects</h1>
        {!creating && state.status === "ready" && (
          <Button onClick={() => setCreating(true)}>New project</Button>
        )}
      </div>

      {creating && (
        <Panel className="mt-6">
          <h2 className="mb-4 text-lg font-semibold">New project</h2>
          <NewProjectForm
            onCreated={(project) => router.push(`/projects/${project.id}`)}
            onCancel={() => setCreating(false)}
          />
        </Panel>
      )}

      <div className="mt-6">
        {state.status === "loading" && (
          <p role="status" className="text-text/70">
            Loading projects…
          </p>
        )}
        {state.status === "failed" && <ErrorNote>Projects could not be loaded. Reload the page to try again.</ErrorNote>}
        {state.status === "ready" && state.projects.length === 0 && !creating && (
          <Panel>
            <p className="font-medium">No projects yet.</p>
            <p className="mt-1 text-sm text-text/70">
              Create a project for each piece of work, then give ZIVA objectives inside it.
            </p>
          </Panel>
        )}
        {state.status === "ready" && state.projects.length > 0 && <ProjectList projects={state.projects} />}
      </div>
    </>
  );
}

function ProjectList({ projects }: { projects: Project[] }) {
  return (
    <ul className="grid gap-4 lg:grid-cols-2" aria-label="Projects">
      {projects.map((project) => (
        <li key={project.id}>
          <Link
            href={`/projects/${project.id}`}
            className="flex h-full flex-col rounded-xl border border-border bg-panel p-5 transition-colors hover:border-accent/60"
          >
            <span className="font-semibold">{project.name}</span>
            {project.description && (
              <span className="mt-1 line-clamp-2 text-sm text-text/70">{project.description}</span>
            )}
            <span className="mt-auto pt-3 text-xs text-text/50">Created {formatDate(project.created_at)}</span>
          </Link>
        </li>
      ))}
    </ul>
  );
}
