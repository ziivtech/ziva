import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.auth.dependencies import CurrentUser, DbSession
from app.projects.dependencies import CurrentProject
from app.projects.service import DuplicateProjectNameError, create_project, list_projects

router = APIRouter(prefix="/api/projects", tags=["projects"])


class ProjectIn(BaseModel):
    name: str = Field(max_length=120)
    description: str = Field(default="", max_length=2000)

    @field_validator("name")
    @classmethod
    def name_is_not_blank(cls, name: str) -> str:
        if not name.strip():
            raise ValueError("Give the project a name.")
        return name


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str
    created_at: datetime


@router.get("")
def get_projects(_user: CurrentUser, db: DbSession) -> list[ProjectOut]:
    return [ProjectOut.model_validate(project) for project in list_projects(db)]


@router.post("", status_code=status.HTTP_201_CREATED)
def post_project(body: ProjectIn, user: CurrentUser, db: DbSession) -> ProjectOut:
    try:
        project = create_project(db, creator=user, name=body.name, description=body.description)
    except DuplicateProjectNameError:
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="A project with this name already exists."
        ) from None
    db.commit()
    return ProjectOut.model_validate(project)


@router.get("/{project_id}")
def get_one_project(project: CurrentProject) -> ProjectOut:
    return ProjectOut.model_validate(project)
