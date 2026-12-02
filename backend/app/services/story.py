from __future__ import annotations

from sqlalchemy.orm import Session

from app.adapters.base import StoryModel, StoryRequest
from app.adapters.registry import resolve_story_model
from app.models import Job, Project, Scene
from app.services.jobs import enqueue_job


def start_story_generation(app, project_id: str, model_id: str) -> Job:
    model = resolve_story_model(model_id)
    return enqueue_job(
        app,
        project_id,
        "story",
        lambda session, project, job: _generate_story(session, project, job, model),
    )


def _generate_story(
    session: Session,
    project: Project,
    job: Job,
    model: StoryModel,
) -> None:
    job.progress = 20
    job.message = "正在拆解故事节拍"
    session.commit()
    draft = model.generate_story(
        StoryRequest(
            title=project.title,
            premise=project.premise,
            genre=project.genre,
            tone=project.tone,
            target_duration=project.target_duration,
        )
    )
    session.refresh(project)
    if project.revision != job.revision:
        job.message = "项目已修改，本次结果未写入"
        job.progress = 100
        return

    project.scenes.clear()
    for index, item in enumerate(draft.scenes, start=1):
        project.scenes.append(
            Scene(
                ordinal=index,
                narration=item.narration,
                image_prompt=item.image_prompt,
                duration=item.duration,
                transition=item.transition,
                status="pending",
            )
        )
    project.summary = draft.summary
    project.character_bible = draft.character_bible
    project.style_prompt = draft.style_prompt
    project.status = "story_ready"
    project.export_url = None
    project.subtitle_url = None
    job.progress = 90
    job.message = f"已生成 {len(draft.scenes)} 个镜头"
