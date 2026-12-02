from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class Settings:
    storage_dir: Path
    database_url: str | None = None
    seed_demo: bool = True
    render_width: int = 720
    render_height: int = 1280
    render_fps: int = 24
    cors_origins: tuple[str, ...] = (
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    )

    def __post_init__(self) -> None:
        self.storage_dir = Path(self.storage_dir).resolve()
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        if self.database_url is None:
            self.database_url = f"sqlite:///{self.storage_dir / 'app.db'}"
        self.media_dir.mkdir(parents=True, exist_ok=True)
        self.projects_dir.mkdir(parents=True, exist_ok=True)
        self.work_dir.mkdir(parents=True, exist_ok=True)

    @property
    def projects_dir(self) -> Path:
        return self.media_dir / "projects"

    @property
    def media_dir(self) -> Path:
        return self.storage_dir / "media"

    @property
    def work_dir(self) -> Path:
        return self.storage_dir / "work"

    @property
    def export_width(self) -> int:
        return self.render_width

    @property
    def export_height(self) -> int:
        return self.render_height


def default_settings() -> Settings:
    import os

    storage = Path(os.getenv("SHORT_VIDEO_STORAGE", "storage"))
    return Settings(
        storage_dir=storage,
        database_url=os.getenv("SHORT_VIDEO_DATABASE_URL"),
        seed_demo=os.getenv("SHORT_VIDEO_SEED_DEMO", "1") != "0",
        render_width=int(os.getenv("SHORT_VIDEO_RENDER_WIDTH", "720")),
        render_height=int(os.getenv("SHORT_VIDEO_RENDER_HEIGHT", "1280")),
        render_fps=int(os.getenv("SHORT_VIDEO_RENDER_FPS", "24")),
    )
