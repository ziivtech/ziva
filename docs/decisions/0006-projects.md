# 0006: Projects and keeping data separate per project

- **Status:** accepted
- **Date:** 2026-12-29

## Decision

- **A project** has a name (1 to 120 characters, unique ignoring case), an optional description (up to 2,000 characters), who created it and when. Creating one is audited as `project.created`, with the project's id on the audit entry.
- **API**, all requiring sign-in:
  - `GET /api/projects`: newest first.
  - `POST /api/projects`: 201. Answers 409 if the name is taken, 422 for invalid input.
  - `GET /api/projects/{id}`: 404 if it does not exist.
- **One gate for project data.** Everything that belongs to a project (chat, plans, tasks, runs, approvals, documents) lives under `/api/projects/{project_id}/...` and loads the project through `CurrentProject` (`app.projects.dependencies`). That gate checks sign-in and existence. Each module then filters its queries by that project's id. Later steps test that one project's data never shows in another.
- All projects are visible to the one CEO account. If more users arrive, the gate is where access rules will go.
- Projects cannot be renamed or deleted yet. Nobody asked for it, and deleting would interact with the append-only audit log.

## Screens

- `/`: the project list (two columns on desktop, one on a phone), a "New project" form and an empty state that explains what projects are for. After creating, the new project's page opens.
- `/projects/[projectId]`: name, date and description, with a clear note that chat arrives in a later step. Unknown ids show "Project not found".
