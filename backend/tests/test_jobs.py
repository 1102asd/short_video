from __future__ import annotations

from sqlalchemy import select


def test_stale_running_jobs_are_failed_on_startup(tmp_path):
    from app.config import Settings
    from app.db import Base, create_engine_and_session
    from app.main import create_app
    from app.models import Job, Project, Scene

    settings = Settings(
        storage_dir=tmp_path / "storage",
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        seed_demo=False,
    )
    engine, session_factory = create_engine_and_session(settings)
    Base.metadata.create_all(engine)
    with session_factory() as session:
        project = Project(title="中断", premise="测试")
        session.add(project)
        session.flush()
        session.add(
            Job(
                project_id=project.id,
                kind="story",
                status="running",
                message="生成中",
            )
        )
        session.add(
            Scene(
                project_id=project.id,
                ordinal=1,
                narration="中断镜头",
                image_prompt="中断画面",
                duration=6,
                status="generating",
            )
        )
        session.commit()

    app = create_app(settings)
    from app.services.jobs import recover_interrupted_jobs

    recover_interrupted_jobs(app.state.session_factory)

    with session_factory() as session:
        job = session.scalar(select(Job))
        assert job is not None
        assert job.status == "failed"
        assert "重试" in job.message
        scene = session.scalar(select(Scene))
        assert scene is not None
        assert scene.status == "failed"
