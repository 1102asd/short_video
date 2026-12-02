from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from app.adapters.base import ModelRequestError
from app.adapters.media import ImageRequest, SpeechRequest
from app.adapters.registry import resolve_image_model, resolve_speech_model
from app.models import Job, Project, Scene, utcnow
from app.services.jobs import enqueue_job


def start_image_generation(app, project_id: str, model_id: str) -> Job:
    model = resolve_image_model(model_id)
    settings = app.state.settings
    return enqueue_job(
        app,
        project_id,
        "images",
        lambda session, project, job: _generate_images(
            session, project, job, model, settings
        ),
    )


def start_speech_generation(app, project_id: str, model_id: str) -> Job:
    model = resolve_speech_model(model_id)
    settings = app.state.settings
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
    image_dir = settings.projects_dir / project.id / "images"
    failures: list[str] = []
    scenes = list(project.scenes)
    for index, scene in enumerate(scenes, start=1):
        if project.revision != job.revision:
            job.message = "项目已修改，本次画面结果未写入"
            return
        scene.status = "generating"
        job.progress = max(5, int(index / len(scenes) * 85))
        job.message = f"正在生成镜头 {index}/{len(scenes)}"
        session.commit()
        output = image_dir / f"scene-{scene.ordinal:02d}.png"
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
            scene.image_url = _media_url(output, settings)
            scene.status = "ready"
            scene.error_message = None
        except Exception as exc:
            scene.status = "failed"
            scene.error_message = str(exc)
            failures.append(f"镜头 {scene.ordinal}: {exc}")
        session.commit()

    project.status = "visuals_ready" if not failures else "story_ready"
    project.export_url = None
    project.subtitle_url = None
    project.updated_at = utcnow()
    if failures:
        raise ModelRequestError("；".join(failures))


def _generate_speech(
    session: Session,
    project: Project,
    job: Job,
    model,
    settings,
) -> None:
    _assert_scenes(project)
    audio_dir = settings.projects_dir / project.id / "audio"
    extension = ".wav" if getattr(model, "__class__", None).__name__ == "MockSpeechModel" else ".mp3"
    scenes = list(project.scenes)
    for index, scene in enumerate(scenes, start=1):
        if project.revision != job.revision:
            job.message = "项目已修改，本次配音结果未写入"
            return
        job.progress = max(5, int(index / len(scenes) * 80))
        job.message = f"正在生成旁白 {index}/{len(scenes)}"
        session.commit()
        output = audio_dir / f"scene-{scene.ordinal:02d}{extension}"
        result = model.synthesize(
            SpeechRequest(text=scene.narration, output_path=output)
        )
        scene.audio_url = _media_url(result.path, settings)
        scene.audio_duration = result.duration
        scene.updated_at = utcnow()
        session.commit()

    subtitle_path = settings.projects_dir / project.id / "captions" / "captions.srt"
    write_srt(scenes, subtitle_path)
    project.subtitle_url = _media_url(subtitle_path, settings)
    project.status = "voiced"
    project.export_url = None
    project.updated_at = utcnow()
    job.message = "旁白和字幕已生成"


def write_srt(scenes: list[Scene], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cursor = 0.0
    blocks: list[str] = []
    for index, scene in enumerate(scenes, start=1):
        duration = max(scene.duration, (scene.audio_duration or 0) + 0.4)
        start, end = cursor, cursor + duration
        wrapped = _wrap_caption(scene.narration)
        blocks.append(
            f"{index}\n{_format_timestamp(start)} --> {_format_timestamp(end)}\n{wrapped}\n"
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


def _media_url(path: Path, settings) -> str:
    relative = path.resolve().relative_to(settings.storage_dir.resolve())
    return f"/media/{relative.as_posix()}"
