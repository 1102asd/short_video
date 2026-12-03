from __future__ import annotations

from sqlalchemy import func, select

from app.adapters.media import ImageRequest, MockImageModel, MockSpeechModel, SpeechRequest
from app.models import Asset, Project, TimelineClip
from app.services.media import _media_url


def ensure_demo_project(session_factory, settings) -> Project | None:
    with session_factory() as session:
        count = session.scalar(select(func.count(Project.id))) or 0
        if count:
            return None

        project = Project(
            title="雨夜城市",
            premise="霓虹、雨声和末班地铁，一段没有台词的都市观察。",
            genre="都市",
            tone="冷静、电影感",
            target_duration=18,
            status="timeline_ready",
            aspect_ratio="9:16",
            width=settings.render_width,
            height=settings.render_height,
            template_id="blank",
            revision=1,
        )
        session.add(project)
        session.flush()

        image_model = MockImageModel()
        speech_model = MockSpeechModel()
        run_dir = settings.projects_dir / project.id / "generated" / "seed"
        prompts = [
            "雨夜霓虹街道，湿润路面反光，电影感竖构图",
            "末班地铁车厢，冷白灯与空座位，电影感竖构图",
            "深夜便利店玻璃窗外，雨滴和暖色招牌",
        ]
        narrations = [
            "雨从傍晚开始下，城市把灯光揉成一片模糊的颜色。",
            "末班地铁里没有人说话，只有车轮压过轨道的回声。",
            "便利店还亮着，像这座城市留给夜归人的最后一盏灯。",
        ]
        cursor = 0.0
        for index, (prompt, narration) in enumerate(
            zip(prompts, narrations, strict=True), start=1
        ):
            image_path = run_dir / "images" / f"scene-{index:02d}.png"
            image_model.generate_image(
                ImageRequest(
                    prompt=prompt,
                    output_path=image_path,
                    width=project.width,
                    height=project.height,
                    ordinal=index,
                )
            )
            image_asset = Asset(
                project_id=project.id,
                kind="image",
                name=f"城市镜头 {index}",
                url=_media_url(image_path, settings),
                mime_type="image/png",
                size_bytes=image_path.stat().st_size,
                width=project.width,
                height=project.height,
                source="generated",
                prompt=prompt,
            )
            session.add(image_asset)
            session.flush()
            audio_path = run_dir / "audio" / f"scene-{index:02d}.wav"
            speech_result = speech_model.synthesize(
                SpeechRequest(text=narration, output_path=audio_path)
            )
            audio_asset = Asset(
                project_id=project.id,
                kind="audio",
                name=f"城市旁白 {index}",
                url=_media_url(audio_path, settings),
                mime_type="audio/wav",
                size_bytes=audio_path.stat().st_size,
                duration=speech_result.duration,
                source="generated",
                prompt=narration,
            )
            session.add(audio_asset)
            session.flush()
            duration = 6.0
            session.add_all(
                [
                    TimelineClip(
                        project_id=project.id,
                        asset_id=image_asset.id,
                        track="primary",
                        kind="image",
                        name=f"城市镜头 {index}",
                        start_time=cursor,
                        duration=duration,
                        source_url=image_asset.url,
                        transition="fade",
                    ),
                    TimelineClip(
                        project_id=project.id,
                        asset_id=audio_asset.id,
                        track="audio",
                        kind="audio",
                        name=f"城市旁白 {index}",
                        start_time=cursor,
                        duration=duration,
                        source_url=audio_asset.url,
                    ),
                    TimelineClip(
                        project_id=project.id,
                        track="text",
                        kind="text",
                        name=f"字幕 {index}",
                        start_time=cursor,
                        duration=duration,
                        text=narration,
                        style_json='{"fontSize":42,"color":"#ffffff","position":"bottom"}',
                    ),
                ]
            )
            cursor += duration

        session.commit()
        project = session.get(Project, project.id)
        list(project.assets)
        list(project.clips)
        session.expunge(project)
        return project
