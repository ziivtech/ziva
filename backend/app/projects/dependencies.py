"""The single way project-scoped endpoints load their project.

Every endpoint under /api/projects/{project_id}/... takes `CurrentProject`. It requires a
signed-in user and answers 404 for a project that does not exist, so later modules
(chat, plans, runs) always filter their data by a project that was checked here.
"""

import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, status

from app.auth.dependencies import CurrentUser, DbSession
from app.projects.models import Project
from app.projects.service import get_project


def current_project(project_id: uuid.UUID, _user: CurrentUser, db: DbSession) -> Project:
    project = get_project(db, project_id)
    if project is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Project not found.")
    return project


CurrentProject = Annotated[Project, Depends(current_project)]
