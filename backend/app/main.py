from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.api.routes import router
from app.config import Settings, default_settings
from app.db import Base, create_engine_and_session, ensure_runtime_schema


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or default_settings()
    engine, session_factory = create_engine_and_session(settings)
    Base.metadata.create_all(engine)
    ensure_runtime_schema(engine)
    from app.services.providers import ensure_default_providers

    ensure_default_providers(session_factory)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        from app.services.jobs import recover_interrupted_jobs
        from app.services.research import cleanup_mock_research_sources

        recover_interrupted_jobs(session_factory)
        cleanup_mock_research_sources(session_factory, settings)
        if settings.seed_demo:
            from app.seed import ensure_demo_project

            ensure_demo_project(session_factory, settings)
        yield

    app = FastAPI(title="幕间 · AI 故事短视频", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    app.mount("/media", StaticFiles(directory=settings.media_dir), name="media")
    return app


app = create_app()
