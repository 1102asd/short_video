from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.registry import list_models
from app.models import Job, Project, Scene, utcnow
from app.schemas import (
    ImageGenerateRequest,
    JobRead,
    ModelRead,
    ProjectCreate,
    ProjectRead,
    ProjectUpdate,
    SceneRead,
    SceneUpdate,
    SpeechGenerateRequest,
    StoryGenerateRequest,
)
from app.services.media import (
    start_image_generation,
    start_scene_image_generation,
    start_speech_generation,
)
from app.services.rendering import start_render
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


@router.get("/projects/{project_id}/jobs", response_model=list[JobRead])
async def list_project_jobs(
    project_id: str,
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
) -> list[Job]:
    get_project_or_404(db, project_id)
    return list(
        db.scalars(
            select(Job)
            .where(Job.project_id == project_id)
            .order_by(Job.created_at.desc())
            .limit(limit)
        ).all()
    )


@router.post(
    "/projects/{project_id}/generate/images",
    response_model=JobRead,
    status_code=202,
)
async def generate_images(
    project_id: str,
    payload: ImageGenerateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> Job:
    get_project_or_404(db, project_id)
    try:
        return start_image_generation(request.app, project_id, payload.model_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/projects/{project_id}/scenes/{scene_id}/generate/image",
    response_model=JobRead,
    status_code=202,
)
async def generate_scene_image(
    project_id: str,
    scene_id: str,
    payload: ImageGenerateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> Job:
    project = get_project_or_404(db, project_id)
    if not any(scene.id == scene_id for scene in project.scenes):
        raise HTTPException(status_code=404, detail="镜头不存在")
    try:
        return start_scene_image_generation(
            request.app, project_id, scene_id, payload.model_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/projects/{project_id}/generate/speech",
    response_model=JobRead,
    status_code=202,
)
async def generate_speech(
    project_id: str,
    payload: SpeechGenerateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> Job:
    get_project_or_404(db, project_id)
    try:
        return start_speech_generation(request.app, project_id, payload.model_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/projects/{project_id}/render",
    response_model=JobRead,
    status_code=202,
)
async def render_project(
    project_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> Job:
    get_project_or_404(db, project_id)
    return start_render(request.app, project_id)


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
        content_changed = bool(
            set(changes) & {"premise", "genre", "tone", "target_duration"}
        )
        for key, value in changes.items():
            setattr(project, key, value)
        project.revision += 1
        if content_changed:
            project.export_url = None
            project.subtitle_url = None
            project.status = "draft"
        project.updated_at = utcnow()
        db.commit()
        db.refresh(project)
    return project


@router.patch(
    "/projects/{project_id}/scenes/{scene_id}",
    response_model=ProjectRead,
)
async def update_scene(
    project_id: str,
    scene_id: str,
    payload: SceneUpdate,
    db: Session = Depends(get_db),
) -> Project:
    project = get_project_or_404(db, project_id)
    scene = db.get(Scene, scene_id)
    if scene is None or scene.project_id != project_id:
        raise HTTPException(status_code=404, detail="镜头不存在")
    changes = payload.model_dump(exclude_unset=True)
    if changes:
        if "image_prompt" in changes:
            scene.image_url = None
            scene.status = "pending"
        if "narration" in changes:
            scene.audio_url = None
            scene.audio_duration = None
        for key, value in changes.items():
            setattr(scene, key, value)
        project.revision += 1
        project.status = "story_ready"
        project.export_url = None
        project.subtitle_url = None
        project.updated_at = utcnow()
        db.commit()
        db.refresh(project)
    return project


@router.get("/projects/{project_id}/export")
async def download_export(
    project_id: str,
    request: Request,
    db: Session = Depends(get_db),
):
    project = get_project_or_404(db, project_id)
    if not project.export_url:
        raise HTTPException(status_code=409, detail="成片尚未生成")
    relative = project.export_url.removeprefix("/media/")
    output = request.app.state.settings.media_dir / relative
    if not output.exists():
        raise HTTPException(status_code=404, detail="成片文件不存在")
    return Response(
        content=output.read_bytes(),
        media_type="video/mp4",
        headers={"Content-Disposition": f'attachment; filename="{project.id}.mp4"'},
    )
