"use client";

import { useEffect, useState } from "react";

import { projectsApi, type Project } from "@/lib/projects";

/** Narrow a list to one project. Empty means all projects. */
export function ProjectFilter({ value, onChange }: { value: string; onChange: (projectId: string) => void }) {
  const [projects, setProjects] = useState<Project[]>([]);

  useEffect(() => {
    projectsApi
      .list()
      .then(setProjects)
      .catch(() => setProjects([]));
  }, []);

  return (
    <div className="flex flex-col gap-1.5 sm:w-72">
      <label htmlFor="project-filter" className="text-sm font-medium">
        Project
      </label>
      <select
        id="project-filter"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="min-h-11 rounded-lg border border-border bg-background px-3 text-base text-text"
      >
        <option value="">All projects</option>
        {projects.map((project) => (
          <option key={project.id} value={project.id}>
            {project.name}
          </option>
        ))}
      </select>
    </div>
  );
}
