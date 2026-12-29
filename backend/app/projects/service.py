import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.audit import ActorType, record
from app.auth.models import User
from app.projects.models import Project


class DuplicateProjectNameError(Exception):
    pass


def list_projects(db: Session) -> Sequence[Project]:
    """Newest first."""
    return db.scalars(select(Project).order_by(Project.created_at.desc(), Project.id)).all()


def get_project(db: Session, project_id: uuid.UUID) -> Project | None:
    return db.get(Project, project_id)


def create_project(db: Session, *, creator: User, name: str, description: str) -> Project:
    """Create a project and record it in the audit log. The caller commits."""
    name = name.strip()
    taken = db.scalar(select(Project.id).where(func.lower(Project.name) == name.lower()))
    if taken is not None:
        raise DuplicateProjectNameError(name)

    project = Project(name=name, description=description.strip(), created_by=creator.id)
    db.add(project)
    db.flush()
    record(
        db,
        actor_type=ActorType.USER,
        actor_id=str(creator.id),
        project_id=project.id,
        action="project.created",
        subject_type="project",
        subject_id=str(project.id),
        details={"name": project.name},
    )
    return project
