"use client";

import { useState, type FormEvent } from "react";

import { Button, ErrorNote, TextArea, TextField } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { projectsApi, type Project } from "@/lib/projects";

type Props = {
  onCreated: (project: Project) => void;
  onCancel: () => void;
};

export function NewProjectForm({ onCreated, onCancel }: Props) {
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setSaving(true);
    setError(null);
    try {
      const project = await projectsApi.create({
        name: String(form.get("name") ?? ""),
        description: String(form.get("description") ?? ""),
      });
      onCreated(project);
    } catch (caught) {
      setError(
        caught instanceof ApiError && caught.status !== 422
          ? caught.message
          : "Give the project a name of up to 120 characters.",
      );
      setSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-4" aria-label="New project">
      <TextField id="project-name" name="name" label="Name" maxLength={120} required autoFocus />
      <TextArea
        id="project-description"
        name="description"
        label="Description (optional)"
        maxLength={2000}
        placeholder="What is this project about?"
      />
      {error && <ErrorNote>{error}</ErrorNote>}
      <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
        <Button type="button" variant="quiet" onClick={onCancel} disabled={saving}>
          Cancel
        </Button>
        <Button type="submit" disabled={saving}>
          {saving ? "Creating…" : "Create project"}
        </Button>
      </div>
    </form>
  );
}
