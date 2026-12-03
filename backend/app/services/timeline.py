from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.adapters.base import StoryRequest
from app.adapters.media import ImageRequest, SpeechRequest
from app.adapters.registry import (
    resolve_image_model,
    resolve_speech_model,
    resolve_story_model,
)
from app.models import Asset, Job, Project, TimelineClip, utcnow
from app.services.jobs import enqueue_job, ensure_current_revision
from app.services.media import _media_url


def start_timeline_generation(
    app,
    project_id: str,
    prompt: str,
    template_id: str,
    target_duration: int,
    text_model_id: str | None = None,
    image_model_id: str | None = None,
    speech_model_id: str | None = None,
) -> Job:
    settings = app.state.settings
    return enqueue_job(
        app,
        project_id,
        "timeline",
        lambda session, project, job: _generate_timeline(
            session,
            project,
            job,
            settings,
            prompt,
            template_id,
            target_duration,
            text_model_id,
            image_model_id,
            speech_model_id,
        ),
    )


def _generate_timeline(
    session: Session,
    project: Project,
    job: Job,
    settings,
    prompt: str,
    template_id: str,
    target_duration: int,
    text_model_id: str | None,
    image_model_id: str | None,
    speech_model_id: str | None,
) -> None:
    job.progress = 10
    job.message = "正在生成镜头结构"
    session.commit()
    draft = resolve_story_model(session, text_model_id, settings).generate_story(
        StoryRequest(
            title=project.title,
            premise=prompt,
            genre=template_id,
            tone=project.tone or "简洁、有节奏",
            target_duration=target_duration,
        )
    )
    image_model = resolve_image_model(session, image_model_id, settings)
    speech_model = resolve_speech_model(session, speech_model_id, settings)
    run_id = str(uuid.uuid4())
    base_dir = settings.projects_dir / project.id / "generated" / run_id
    assets: list[Asset] = []
    clips: list[TimelineClip] = []
    cursor = 0.0

    for index, scene in enumerate(draft.scenes, start=1):
        job.progress = min(85, 10 + round(index / len(draft.scenes) * 70))
        job.message = f"正在生成素材 {index}/{len(draft.scenes)}"
        session.commit()

        image_path = base_dir / "images" / f"scene-{index:02d}.png"
        image_model.generate_image(
            ImageRequest(
                prompt=scene.image_prompt,
                output_path=image_path,
                width=project.width,
                height=project.height,
                ordinal=index,
            )
        )
        image_asset = Asset(
            project_id=project.id,
            kind="image",
            name=f"镜头 {index}",
            url=_media_url(image_path, settings),
            mime_type="image/png",
            size_bytes=image_path.stat().st_size,
            width=project.width,
            height=project.height,
            source="generated",
            prompt=scene.image_prompt,
        )
        session.add(image_asset)
        session.flush()
        assets.append(image_asset)
        clips.append(
            TimelineClip(
                project_id=project.id,
                asset_id=image_asset.id,
                track="primary",
                kind="image",
                name=f"镜头 {index}",
                start_time=cursor,
                duration=scene.duration,
                source_url=image_asset.url,
                transition=scene.transition,
            )
        )

        audio_path = base_dir / "audio" / f"scene-{index:02d}.wav"
        speech_model.synthesize(SpeechRequest(text=scene.narration, output_path=audio_path))
        audio_asset = Asset(
            project_id=project.id,
            kind="audio",
            name=f"旁白 {index}",
            url=_media_url(audio_path, settings),
            mime_type="audio/wav",
            size_bytes=audio_path.stat().st_size,
            source="generated",
            prompt=scene.narration,
        )
        session.add(audio_asset)
        session.flush()
        assets.append(audio_asset)
        clips.append(
            TimelineClip(
                project_id=project.id,
                asset_id=audio_asset.id,
                track="audio",
                kind="audio",
                name=f"旁白 {index}",
                start_time=cursor,
                duration=scene.duration,
                source_url=audio_asset.url,
            )
        )
        clips.append(
            TimelineClip(
                project_id=project.id,
                track="text",
                kind="text",
                name=f"字幕 {index}",
                start_time=cursor,
                duration=scene.duration,
                text=scene.narration,
                style_json='{"fontSize":42,"color":"#ffffff","position":"bottom"}',
            )
        )
        cursor += scene.duration

    ensure_current_revision(session, project, job)
    for clip in project.clips:
        session.delete(clip)
    for asset in assets:
        session.add(asset)
    for clip in clips:
        session.add(clip)
    project.status = "timeline_ready"
    project.summary = draft.summary
    project.character_bible = draft.character_bible
    project.style_prompt = draft.style_prompt
    project.target_duration = round(cursor)
    project.export_url = None
    project.subtitle_url = None
    project.revision += 1
    project.updated_at = utcnow()
    job.progress = 95
    job.message = f"已生成 {len(draft.scenes)} 个镜头"
