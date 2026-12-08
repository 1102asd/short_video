from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.registry import list_models
from app.models import (
    Asset,
    Job,
    Project,
    ProviderConfig,
    ResearchSource,
    Scene,
    TimelineClip,
    utcnow,
)
from app.schemas import (
    AssetRead,
    ImageAssetGenerateRequest,
    ImageGenerateRequest,
    JobRead,
    ModelRead,
    NetworkProxySetting,
    ProjectCreate,
    ProjectRead,
    ProjectUpdate,
    ProviderCreate,
    ProviderDiscoveryRequest,
    ProviderRead,
    ProviderTestResult,
    ProviderUpdate,
    ResearchGenerateRequest,
    ResearchPlatformStatus,
    ResearchSearchRequest,
    ResearchSourceRead,
    SceneRead,
    SceneUpdate,
    SpeechGenerateRequest,
    SpeechAssetGenerateRequest,
    StoryGenerateRequest,
    TimelineClipCreate,
    TimelineClipRead,
    TimelineClipUpdate,
    TimelineGenerateRequest,
    TimelineSplitRequest,
)
from app.services.assets import generate_image_asset, generate_speech_asset, upload_asset
from app.services.happywan import start_happywan
from app.services.app_settings import get_setting, set_setting
from app.services.providers import (
    create_provider,
    delete_provider,
    discover_models,
    discover_provider_models,
    list_providers,
    test_provider,
    update_provider,
)
from app.services.media import (
    start_image_generation,
    start_scene_image_generation,
    start_speech_generation,
)
from app.services.platform_login import get_login, start_login
from app.services.rendering import start_render
from app.services.research import (
    delete_browser_session,
    load_browser_session,
    list_platform_statuses,
    save_bulk_browser_sessions,
    save_browser_session,
    start_research,
    start_research_video,
)
from app.services.story import start_story_generation
from app.services.timeline import start_timeline_generation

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


def get_clip_or_404(db: Session, project_id: str, clip_id: str) -> TimelineClip:
    clip = db.get(TimelineClip, clip_id)
    if clip is None or clip.project_id != project_id:
        raise HTTPException(status_code=404, detail="片段不存在")
    return clip


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "mujian"}


@router.get("/models", response_model=list[ModelRead])
async def models(db: Session = Depends(get_db)) -> list[ModelRead]:
    return list_models(db)


@router.get("/settings/network", response_model=NetworkProxySetting)
async def get_network_setting(db: Session = Depends(get_db)) -> NetworkProxySetting:
    return NetworkProxySetting(proxy_url=get_setting(db, "network_proxy", ""))


@router.put("/settings/network", response_model=NetworkProxySetting)
async def update_network_setting(
    payload: NetworkProxySetting,
    db: Session = Depends(get_db),
) -> NetworkProxySetting:
    set_setting(db, "network_proxy", payload.proxy_url.strip())
    return payload


@router.get("/providers", response_model=list[ProviderRead])
async def providers(db: Session = Depends(get_db)) -> list[ProviderRead]:
    return list_providers(db)


@router.post("/providers", response_model=ProviderRead, status_code=201)
async def create_model_provider(
    payload: ProviderCreate,
    request: Request,
    db: Session = Depends(get_db),
) -> ProviderRead:
    return create_provider(db, payload, request.app.state.settings)


@router.post("/providers/discover-models", response_model=list[str])
async def discover_provider_models_unsaved(
    payload: ProviderDiscoveryRequest,
) -> list[str]:
    try:
        return discover_models(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch("/providers/{provider_id}", response_model=ProviderRead)
async def update_model_provider(
    provider_id: str,
    payload: ProviderUpdate,
    request: Request,
    db: Session = Depends(get_db),
) -> ProviderRead:
    provider = db.get(ProviderConfig, provider_id)
    if provider is None:
        raise HTTPException(status_code=404, detail="模型配置不存在")
    try:
        return update_provider(db, provider, payload, request.app.state.settings)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/providers/{provider_id}", status_code=204)
async def delete_model_provider(
    provider_id: str,
    db: Session = Depends(get_db),
) -> Response:
    provider = db.get(ProviderConfig, provider_id)
    if provider is not None:
        delete_provider(db, provider)
    return Response(status_code=204)


@router.post("/providers/{provider_id}/test", response_model=ProviderTestResult)
async def test_model_provider(
    provider_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> ProviderTestResult:
    provider = db.get(ProviderConfig, provider_id)
    if provider is None:
        raise HTTPException(status_code=404, detail="模型配置不存在")
    try:
        return test_provider(provider, request.app.state.settings)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/providers/{provider_id}/discover-models", response_model=list[str])
async def discover_saved_provider_models(
    provider_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> list[str]:
    provider = db.get(ProviderConfig, provider_id)
    if provider is None:
        raise HTTPException(status_code=404, detail="模型配置不存在")
    try:
        return discover_provider_models(provider, request.app.state.settings)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/research/platforms", response_model=list[ResearchPlatformStatus])
async def research_platforms(request: Request) -> list[ResearchPlatformStatus]:
    return list_platform_statuses(request.app.state.settings)


@router.post("/research/platforms/sessions/bulk")
async def import_bulk_platform_sessions(
    request: Request,
    payload: Any = Body(...),
) -> dict[str, int]:
    try:
        return save_bulk_browser_sessions(request.app.state.settings, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/research/platforms/{platform}/session")
async def get_platform_session(platform: str, request: Request) -> dict:
    try:
        return load_browser_session(request.app.state.settings, platform)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/research/platforms/{platform}/session", status_code=204)
async def save_platform_session(
    platform: str,
    request: Request,
    payload: Any = Body(...),
) -> Response:
    try:
        save_browser_session(request.app.state.settings, platform, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return Response(status_code=204)


@router.delete("/research/platforms/{platform}/session", status_code=204)
async def delete_platform_session(platform: str, request: Request) -> Response:
    try:
        delete_browser_session(request.app.state.settings, platform)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return Response(status_code=204)


@router.post("/research/platforms/{platform}/login/start")
async def start_platform_login(
    platform: str,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    proxy_url = get_setting(db, "network_proxy", "")
    try:
        flow = start_login(request.app.state.settings, platform, proxy_url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"session_id": flow.id, **flow.snapshot()}


@router.get("/research/platforms/{platform}/login/{session_id}")
async def platform_login_status(platform: str, session_id: str) -> dict:
    flow = get_login(session_id)
    if flow is None or flow.platform != platform:
        raise HTTPException(status_code=404, detail="登录会话不存在")
    return flow.snapshot()


@router.get("/research/platforms/{platform}/login/{session_id}/qr")
async def platform_login_qr(platform: str, session_id: str) -> FileResponse:
    flow = get_login(session_id)
    if (
        flow is None
        or flow.platform != platform
        or not flow.qr_path.exists()
    ):
        raise HTTPException(status_code=404, detail="二维码不存在")
    return FileResponse(
        flow.qr_path,
        media_type="image/png",
        headers={"Cache-Control": "no-store"},
    )


@router.post(
    "/projects/{project_id}/research/search",
    response_model=JobRead,
    status_code=202,
)
async def search_project_research(
    project_id: str,
    payload: ResearchSearchRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> Job:
    get_project_or_404(db, project_id)
    return start_research(request.app, project_id, payload)


@router.get(
    "/projects/{project_id}/research/sources",
    response_model=list[ResearchSourceRead],
)
async def list_research_sources(
    project_id: str,
    db: Session = Depends(get_db),
) -> list[ResearchSource]:
    get_project_or_404(db, project_id)
    return list(
        db.scalars(
            select(ResearchSource)
            .where(ResearchSource.project_id == project_id)
            .order_by(ResearchSource.created_at.desc())
        ).all()
    )


@router.get(
    "/projects/{project_id}/research/tasks",
    response_model=list[JobRead],
)
async def list_research_tasks(
    project_id: str,
    db: Session = Depends(get_db),
) -> list[Job]:
    get_project_or_404(db, project_id)
    return list(
        db.scalars(
            select(Job)
            .where(
                Job.project_id == project_id,
                Job.kind == "research",
            )
            .order_by(Job.created_at.desc())
            .limit(20)
        ).all()
    )


@router.post("/projects/{project_id}/research/happywan", response_model=JobRead, status_code=202)
async def generate_happywan(
    project_id: str,
    request: Request,
    target_duration: int = Query(45, ge=10, le=300),
    db: Session = Depends(get_db),
) -> Job:
    get_project_or_404(db, project_id)
    try:
        return start_happywan(request.app, project_id, target_duration)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/projects/{project_id}/research/generate",
    response_model=JobRead,
    status_code=202,
)
async def generate_research_video(
    project_id: str,
    payload: ResearchGenerateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> Job:
    get_project_or_404(db, project_id)
    return start_research_video(
        request.app,
        project_id,
        payload.source_ids,
        payload.target_duration,
        payload.text_model_id,
        payload.image_model_id,
        payload.speech_model_id,
    )


@router.post(
    "/projects/{project_id}/assets/upload",
    response_model=AssetRead,
    status_code=201,
)
async def upload_project_asset(
    project_id: str,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> Asset:
    project = get_project_or_404(db, project_id)
    return upload_asset(db, project, file, request.app.state.settings)


@router.get("/projects/{project_id}/assets", response_model=list[AssetRead])
async def list_project_assets(
    project_id: str,
    db: Session = Depends(get_db),
) -> list[Asset]:
    get_project_or_404(db, project_id)
    return list(
        db.scalars(
            select(Asset)
            .where(Asset.project_id == project_id)
            .order_by(Asset.created_at.desc())
        ).all()
    )


@router.post(
    "/projects/{project_id}/assets/generate/image",
    response_model=AssetRead,
    status_code=201,
)
async def generate_project_image_asset(
    project_id: str,
    payload: ImageAssetGenerateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> Asset:
    project = get_project_or_404(db, project_id)
    try:
        return generate_image_asset(
            db, project, payload.prompt, payload.model_id, request.app.state.settings
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/projects/{project_id}/assets/generate/speech",
    response_model=AssetRead,
    status_code=201,
)
async def generate_project_speech_asset(
    project_id: str,
    payload: SpeechAssetGenerateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> Asset:
    project = get_project_or_404(db, project_id)
    try:
        return generate_speech_asset(
            db, project, payload.text, payload.model_id, request.app.state.settings
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/projects/{project_id}/generate/timeline",
    response_model=JobRead,
    status_code=202,
)
async def generate_project_timeline(
    project_id: str,
    payload: TimelineGenerateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> Job:
    get_project_or_404(db, project_id)
    return start_timeline_generation(
        request.app,
        project_id,
        payload.prompt,
        payload.template_id,
        payload.target_duration,
        payload.text_model_id,
        payload.image_model_id,
        payload.speech_model_id,
    )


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


@router.post(
    "/projects/{project_id}/clips",
    response_model=TimelineClipRead,
    status_code=201,
)
async def create_timeline_clip(
    project_id: str,
    payload: TimelineClipCreate,
    db: Session = Depends(get_db),
) -> TimelineClip:
    project = get_project_or_404(db, project_id)
    if payload.track not in {"primary", "overlay", "text", "audio"}:
        raise HTTPException(status_code=400, detail="未知轨道类型")
    asset = None
    if payload.asset_id:
        asset = db.get(Asset, payload.asset_id)
        if asset is None or asset.project_id != project_id:
            raise HTTPException(status_code=404, detail="素材不存在")
    clip = TimelineClip(
        project_id=project_id,
        asset_id=asset.id if asset else None,
        track=payload.track,
        kind=payload.kind or (asset.kind if asset else "image"),
        name=payload.name or (asset.name if asset else "片段"),
        start_time=payload.start_time,
        duration=payload.duration,
        source_in=payload.source_in,
        source_url=asset.url if asset else payload.source_url,
        text=payload.text,
        style_json=payload.style_json,
        volume=payload.volume,
        opacity=payload.opacity,
        transition=payload.transition,
    )
    db.add(clip)
    project.revision += 1
    project.export_url = None
    project.status = "timeline_ready"
    project.updated_at = utcnow()
    db.commit()
    db.refresh(clip)
    return clip


@router.patch(
    "/projects/{project_id}/clips/{clip_id}",
    response_model=TimelineClipRead,
)
async def update_timeline_clip(
    project_id: str,
    clip_id: str,
    payload: TimelineClipUpdate,
    db: Session = Depends(get_db),
) -> TimelineClip:
    project = get_project_or_404(db, project_id)
    clip = get_clip_or_404(db, project_id, clip_id)
    changes = payload.model_dump(exclude_unset=True)
    for key, value in changes.items():
        setattr(clip, key, value)
    clip.updated_at = utcnow()
    project.revision += 1
    project.export_url = None
    project.status = "timeline_ready"
    project.updated_at = utcnow()
    db.commit()
    db.refresh(clip)
    return clip


@router.delete(
    "/projects/{project_id}/clips/{clip_id}",
    status_code=204,
)
async def delete_timeline_clip(
    project_id: str,
    clip_id: str,
    db: Session = Depends(get_db),
) -> Response:
    project = get_project_or_404(db, project_id)
    clip = get_clip_or_404(db, project_id, clip_id)
    db.delete(clip)
    project.revision += 1
    project.export_url = None
    project.updated_at = utcnow()
    db.commit()
    return Response(status_code=204)


@router.post(
    "/projects/{project_id}/clips/{clip_id}/split",
    response_model=list[TimelineClipRead],
)
async def split_timeline_clip(
    project_id: str,
    clip_id: str,
    payload: TimelineSplitRequest,
    db: Session = Depends(get_db),
) -> list[TimelineClip]:
    project = get_project_or_404(db, project_id)
    clip = get_clip_or_404(db, project_id, clip_id)
    if payload.at <= 0 or payload.at >= clip.duration:
        raise HTTPException(status_code=400, detail="分割点必须位于片段内部")
    remaining = TimelineClip(
        project_id=project_id,
        asset_id=clip.asset_id,
        track=clip.track,
        kind=clip.kind,
        name=clip.name,
        start_time=clip.start_time + payload.at,
        duration=clip.duration - payload.at,
        source_in=clip.source_in
        + (payload.at if clip.kind in {"video", "audio"} else 0),
        source_url=clip.source_url,
        text=clip.text,
        style_json=clip.style_json,
        volume=clip.volume,
        opacity=clip.opacity,
        transition=clip.transition,
    )
    clip.duration = payload.at
    db.add(remaining)
    project.revision += 1
    project.export_url = None
    project.updated_at = utcnow()
    db.commit()
    db.refresh(clip)
    db.refresh(remaining)
    return [clip, remaining]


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
