from __future__ import annotations

from sqlalchemy import func, select

from app.adapters.base import StoryRequest
from app.adapters.media import ImageRequest, MockImageModel, MockSpeechModel, SpeechRequest
from app.adapters.mock import MockTextModel
from app.models import Project, Scene
from app.services.media import _media_url, write_srt


def ensure_demo_project(session_factory, settings) -> Project | None:
    with session_factory() as session:
        count = session.scalar(select(func.count(Project.id))) or 0
        if count:
            return None

        project = Project(
            title="雾海灯塔",
            premise="守灯人发现灯塔照亮的不是海面，而是失踪多年的记忆。",
            genre="悬疑",
            tone="潮湿、克制、神秘",
            target_duration=96,
            status="story_ready",
        )
        session.add(project)
        session.flush()

        draft = MockTextModel().generate_story(
            StoryRequest(
                title=project.title,
                premise=project.premise,
                genre=project.genre,
                tone=project.tone,
                target_duration=project.target_duration,
            )
        )
        project.summary = draft.summary
        project.character_bible = draft.character_bible
        project.style_prompt = draft.style_prompt

        image_model = MockImageModel()
        speech_model = MockSpeechModel()
        image_dir = settings.projects_dir / project.id / "images" / "seed"
        audio_dir = settings.projects_dir / project.id / "audio" / "seed"
        scenes: list[Scene] = []
        for item in draft.scenes:
            scene = Scene(
                project_id=project.id,
                ordinal=len(scenes) + 1,
                narration=item.narration,
                image_prompt=item.image_prompt,
                duration=item.duration,
                transition=item.transition,
                status="ready",
            )
            image_result = image_model.generate_image(
                ImageRequest(
                    prompt=item.image_prompt,
                    output_path=image_dir / f"scene-{scene.ordinal:02d}.png",
                    width=settings.render_width,
                    height=settings.render_height,
                    ordinal=scene.ordinal,
                )
            )
            speech_result = speech_model.synthesize(
                SpeechRequest(
                    text=item.narration,
                    output_path=audio_dir / f"scene-{scene.ordinal:02d}.wav",
                )
            )
            scene.image_url = _media_url(image_result.path, settings)
            scene.audio_url = _media_url(speech_result.path, settings)
            scene.audio_duration = speech_result.duration
            scenes.append(scene)
            session.add(scene)

        session.flush()
        subtitle_path = settings.projects_dir / project.id / "captions" / "seed" / "captions.srt"
        write_srt(scenes, subtitle_path)
        project.subtitle_url = _media_url(subtitle_path, settings)
        project.status = "voiced"
        project.revision = 1
        session.commit()
        session.refresh(project)
        list(project.scenes)
        session.expunge(project)
        return project
