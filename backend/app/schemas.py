from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class SceneRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    ordinal: int
    narration: str
    image_prompt: str
    duration: float
    transition: str
    image_url: str | None = None
    audio_url: str | None = None
    audio_duration: float | None = None
    video_url: str | None = None
    status: str
    error_message: str | None = None


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    premise: str = Field(min_length=1, max_length=4000)
    genre: str = Field(default="悬疑", max_length=40)
    tone: str = Field(default="克制、有画面感", max_length=80)
    target_duration: int = Field(default=90, ge=15, le=600)


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    premise: str | None = Field(default=None, min_length=1, max_length=4000)
    genre: str | None = Field(default=None, max_length=40)
    tone: str | None = Field(default=None, max_length=80)
    target_duration: int | None = Field(default=None, ge=15, le=600)


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    premise: str
    genre: str
    tone: str
    target_duration: int
    status: str
    revision: int
    summary: str
    character_bible: str
    style_prompt: str
    export_url: str | None = None
    subtitle_url: str | None = None
    created_at: datetime
    updated_at: datetime
    scenes: list[SceneRead] = []


class SceneUpdate(BaseModel):
    narration: str | None = Field(default=None, min_length=1, max_length=2000)
    image_prompt: str | None = Field(default=None, min_length=1, max_length=4000)
    duration: float | None = Field(default=None, ge=2, le=30)
    transition: str | None = Field(default=None, max_length=20)


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    kind: str
    status: str
    progress: int
    message: str
    error_message: str | None = None
    revision: int
    created_at: datetime
    updated_at: datetime


class StoryGenerateRequest(BaseModel):
    model_id: str = "mock-text"


class ImageGenerateRequest(BaseModel):
    model_id: str = "mock-image"


class SpeechGenerateRequest(BaseModel):
    model_id: str = "mock-speech"


class ModelRead(BaseModel):
    id: str
    capability: str
    provider: str
    display_name: str
    protocol: str
    available: bool
