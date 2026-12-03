from __future__ import annotations


def test_seed_creates_playable_demo_project(tmp_path):
    from app.config import Settings
    from app.db import Base, create_engine_and_session
    from app.seed import ensure_demo_project

    settings = Settings(
        storage_dir=tmp_path / "storage",
        database_url=f"sqlite:///{tmp_path / 'seed.db'}",
        seed_demo=False,
        render_width=360,
        render_height=640,
        render_fps=12,
    )
    engine, session_factory = create_engine_and_session(settings)
    Base.metadata.create_all(engine)

    project = ensure_demo_project(session_factory, settings)

    assert project is not None
    assert project.status == "timeline_ready"
    assert len(project.assets) >= 6
    assert len(project.clips) >= 9
    assert any(clip.track == "primary" for clip in project.clips)

    second = ensure_demo_project(session_factory, settings)
    assert second is None
