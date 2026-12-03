from __future__ import annotations

import shutil
from pathlib import Path

from sqlalchemy.orm import Session

from app.adapters.base import ModelRequestError
from app.adapters.media import ImageRequest, SpeechRequest, estimate_speech_duration, probe_duration
from app.adapters.registry import resolve_image_model, resolve_speech_model
from app.models import Job, Project, Scene, utcnow
from app.services.jobs import enqueue_job, ensure_current_revision


def start_image_generation(app, project_id: str, model_id: str) -> Job:
    settings = app.state.settings
    with app.state.session_factory() as session:
        model = resolve_image_model(session, model_id, settings)
    return enqueue_job(
        app,
        project_id,
        "images",
        lambda session, project, job: _generate_images(
            session, project, job, model, settings
        ),
    )


def start_scene_image_generation(
    app,
    project_id: str,
    scene_id: str,
    model_id: str,
) -> Job:
    settings = app.state.settings
    with app.state.session_factory() as session:
        model = resolve_image_model(session, model_id, settings)
    return enqueue_job(
        app,
        project_id,
        "scene-image",
        lambda session, project, job: _generate_scene_image(
            session, project, job, model, settings, scene_id
        ),
    )


def start_speech_generation(app, project_id: str, model_id: str) -> Job:
    settings = app.state.settings
    with app.state.session_factory() as session:
        model = resolve_speech_model(session, model_id, settings)
    return enqueue_job(
        app,
        project_id,
        "speech",
        lambda session, project, job: _generate_speech(
            session, project, job, model, settings
        ),
    )


def _assert_scenes(project: Project) -> None:
    if not project.scenes:
        raise ModelRequestError("项目还没有镜头，请先生成故事")


def _generate_images(
    session: Session,
    project: Project,
    job: Job,
    model,
    settings,
) -> None:
    _assert_scenes(project)
    work_images = settings.work_dir / "media" / project.id / job.id / "images"
    failures: list[str] = []
    scenes = list(project.scenes)
    for index, scene in enumerate(scenes, start=1):
        job.progress = max(5, int(index / len(scenes) * 85))
        job.message = f"正在生成镜头 {index}/{len(scenes)}"
        session.commit()
        output = work_images / f"scene-{scene.ordinal:02d}.png"
        try:
            model.generate_image(
                ImageRequest(
                    prompt=scene.image_prompt,
                    output_path=output,
                    width=settings.render_width,
                    height=settings.render_height,
                    ordinal=scene.ordinal,
                )
            )
        except Exception as exc:
            failures.append(f"镜头 {scene.ordinal}: {exc}")

    ensure_current_revision(session, project, job)
    if failures:
        raise ModelRequestError("；".join(failures))
    published = settings.projects_dir / project.id / "images" / job.id
    _publish_directory(work_images, published)
    for scene in scenes:
        scene.image_url = _media_url(published / f"scene-{scene.ordinal:02d}.png", settings)
        scene.status = "ready"
        scene.error_message = None
    project.status = "visuals_ready"
    project.export_url = None
    project.revision += 1
    project.updated_at = utcnow()


def _generate_scene_image(
    session: Session,
    project: Project,
    job: Job,
    model,
    settings,
    scene_id: str,
) -> None:
    scene = session.get(Scene, scene_id)
    if scene is None or scene.project_id != project.id:
        raise ModelRequestError("镜头不存在")
    work_images = settings.work_dir / "media" / project.id / job.id / "images"
    output = work_images / f"scene-{scene.ordinal:02d}.png"
    model.generate_image(
        ImageRequest(
            prompt=scene.image_prompt,
            output_path=output,
            width=settings.render_width,
            height=settings.render_height,
            ordinal=scene.ordinal,
        )
    )
    ensure_current_revision(session, project, job)
    published = settings.projects_dir / project.id / "images" / job.id
    _publish_directory(work_images, published)
    scene.image_url = _media_url(published / f"scene-{scene.ordinal:02d}.png", settings)
    scene.status = "ready"
    scene.error_message = None
    project.status = "visuals_ready"
    project.export_url = None
    project.revision += 1
    project.updated_at = utcnow()


def _generate_speech(
    session: Session,
    project: Project,
    job: Job,
    model,
    settings,
) -> None:
    _assert_scenes(project)
    work_audio = settings.work_dir / "media" / project.id / job.id / "audio"
    extension = ".wav" if model.__class__.__name__ == "MockSpeechModel" else ".mp3"
    scenes = list(project.scenes)
    notices: list[str] = []
    for index, scene in enumerate(scenes, start=1):
        job.progress = max(5, int(index / len(scenes) * 80))
        job.message = f"正在生成旁白 {index}/{len(scenes)}"
        session.commit()
        output = work_audio / f"scene-{scene.ordinal:02d}{extension}"
        result = model.synthesize(SpeechRequest(text=scene.narration, output_path=output))
        if result.notice:
            notices.append(result.notice)

    ensure_current_revision(session, project, job)
    published = settings.projects_dir / project.id / "audio" / job.id
    _publish_directory(work_audio, published)
    for scene in scenes:
        result_path = published / f"scene-{scene.ordinal:02d}{extension}"
        scene.audio_url = _media_url(result_path, settings)
        scene.audio_duration = _probe_or_estimate(result_path)
        scene.updated_at = utcnow()

    captions_work = settings.work_dir / "media" / project.id / job.id / "captions"
    subtitle_work = captions_work / "captions.srt"
    write_srt(scenes, subtitle_work)
    captions_published = settings.projects_dir / project.id / "captions" / job.id
    _publish_directory(captions_work, captions_published)
    project.subtitle_url = _media_url(captions_published / "captions.srt", settings)
    project.status = "voiced"
    project.export_url = None
    project.revision += 1
    project.updated_at = utcnow()
    job.message = "旁白和字幕已生成"
    if notices:
        job.message += f"；{notices[0]}"


def write_srt(scenes: list[Scene], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cursor = 0.0
    blocks: list[str] = []
    for index, scene in enumerate(scenes, start=1):
        duration = max(scene.duration, (scene.audio_duration or 0) + 0.4)
        start, end = cursor, cursor + duration
        blocks.append(
            f"{index}\n{_format_timestamp(start)} --> {_format_timestamp(end)}\n"
            f"{_wrap_caption(scene.narration)}\n"
        )
        cursor = end
    path.write_text("\n".join(blocks), encoding="utf-8")


def _wrap_caption(text: str, width: int = 18) -> str:
    compact = " ".join(text.split())
    return "\n".join(compact[index : index + width] for index in range(0, len(compact), width))


def _format_timestamp(seconds: float) -> str:
    milliseconds = int(round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def _publish_directory(source: Path, destination: Path) -> None:
    if not source.exists():
        raise ModelRequestError("生成结果目录不存在")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        shutil.rmtree(destination)
    shutil.move(str(source), str(destination))


def _probe_or_estimate(path: Path) -> float:
    try:
        return probe_duration(path)
    except Exception:
        return estimate_speech_duration("")


def _media_url(path: Path, settings) -> str:
    relative = path.resolve().relative_to(settings.media_dir.resolve())
    return f"/media/{relative.as_posix()}"
