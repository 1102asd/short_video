from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Project, utcnow
from app.adapters.registry import list_models
from app.models import Job
from app.schemas import (
    JobRead,
    ModelRead,
    ProjectCreate,
    ProjectRead,
    ProjectUpdate,
    StoryGenerateRequest,
)
from app.services.story import start_story_generation

router = APIRouter(prefix="/api")


async def get_db(request: Request):
    session = request.app.state.session_factory()
    try:
        yield session
    finally:
        session.close()


def get_project_or_404(db: Session, project_id: str) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在")
    return project


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "mujian"}


@router.get("/models", response_model=list[ModelRead])
async def models() -> list[ModelRead]:
    return list_models()


@router.get("/projects", response_model=list[ProjectRead])
async def list_projects(db: Session = Depends(get_db)) -> list[Project]:
    return list(db.scalars(select(Project).order_by(Project.updated_at.desc())).all())


@router.post("/projects", response_model=ProjectRead, status_code=201)
async def create_project(payload: ProjectCreate, db: Session = Depends(get_db)) -> Project:
    project = Project(**payload.model_dump())
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.post(
    "/projects/{project_id}/generate/story",
    response_model=JobRead,
    status_code=202,
)
async def generate_story(
    project_id: str,
    payload: StoryGenerateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> Job:
    get_project_or_404(db, project_id)
    try:
        return start_story_generation(request.app, project_id, payload.model_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/jobs/{job_id}", response_model=JobRead)
async def get_job(job_id: str, db: Session = Depends(get_db)) -> Job:
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return job


@router.get("/projects/{project_id}", response_model=ProjectRead)
async def get_project(project_id: str, db: Session = Depends(get_db)) -> Project:
    return get_project_or_404(db, project_id)


@router.patch("/projects/{project_id}", response_model=ProjectRead)
async def update_project(
    project_id: str,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
) -> Project:
    project = get_project_or_404(db, project_id)
    changes = payload.model_dump(exclude_unset=True)
    if changes:
        for key, value in changes.items():
            setattr(project, key, value)
        project.revision += 1
        project.export_url = None
        project.subtitle_url = None
        project.status = "draft"
        project.updated_at = utcnow()
        db.commit()
        db.refresh(project)
    return project
