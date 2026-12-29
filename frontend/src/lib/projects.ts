import { api } from "@/lib/api";

export type Project = {
  id: string;
  name: string;
  description: string;
  created_at: string;
};

export type NewProject = { name: string; description: string };

export const projectsApi = {
  list: () => api<Project[]>("/projects"),
  get: (id: string) => api<Project>(`/projects/${encodeURIComponent(id)}`),
  create: (project: NewProject) => api<Project>("/projects", { method: "POST", json: project }),
};

const dateFormat = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium" });

export function formatDate(isoDate: string): string {
  return dateFormat.format(new Date(isoDate));
}
