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
    aspect_ratio: str = Field(default="9:16", max_length=12)
    width: int = Field(default=720, ge=240, le=3840)
    height: int = Field(default=1280, ge=240, le=3840)
    template_id: str = Field(default="blank", max_length=40)


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    premise: str | None = Field(default=None, min_length=1, max_length=4000)
    genre: str | None = Field(default=None, max_length=40)
    tone: str | None = Field(default=None, max_length=80)
    target_duration: int | None = Field(default=None, ge=15, le=600)
    aspect_ratio: str | None = Field(default=None, max_length=12)
    width: int | None = Field(default=None, ge=240, le=3840)
    height: int | None = Field(default=None, ge=240, le=3840)
    template_id: str | None = Field(default=None, max_length=40)


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    premise: str
    genre: str
    tone: str
    target_duration: int
    aspect_ratio: str
    width: int
    height: int
    template_id: str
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
    assets: list["AssetRead"] = []
    clips: list["TimelineClipRead"] = []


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
    payload_json: str = "{}"
    result_count: int = 0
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
    model: str | None = None
    is_default: bool = False


class ProviderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    group_id: str
    capability: str
    vendor: str
    display_name: str
    protocol: str
    base_url: str | None = None
    model: str | None = None
    has_api_key: bool = False
    headers_json: str
    options_json: str
    enabled: bool
    is_default: bool
    created_at: datetime
    updated_at: datetime


class ProviderCreate(BaseModel):
    group_id: str | None = Field(default=None, max_length=80)
    capability: str = Field(max_length=20)
    vendor: str = Field(default="custom", max_length=60)
    display_name: str = Field(min_length=1, max_length=120)
    protocol: str = Field(min_length=1, max_length=80)
    base_url: str | None = Field(default=None, max_length=500)
    model: str | None = Field(default=None, max_length=160)
    api_key: str | None = Field(default=None, max_length=4000)
    headers_json: str = "{}"
    options_json: str = "{}"
    enabled: bool = True
    is_default: bool = False


class ProviderUpdate(BaseModel):
    capability: str | None = Field(default=None, max_length=20)
    vendor: str | None = Field(default=None, max_length=60)
    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    protocol: str | None = Field(default=None, min_length=1, max_length=80)
    base_url: str | None = Field(default=None, max_length=500)
    model: str | None = Field(default=None, max_length=160)
    api_key: str | None = Field(default=None, max_length=4000)
    headers_json: str | None = None
    options_json: str | None = None
    enabled: bool | None = None
    is_default: bool | None = None


class ProviderTestResult(BaseModel):
    ok: bool
    message: str


class ProviderDiscoveryRequest(BaseModel):
    base_url: str = Field(min_length=1, max_length=500)
    protocol: str = Field(min_length=1, max_length=80)
    api_key: str | None = Field(default=None, max_length=4000)
    headers_json: str = "{}"


class AssetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    kind: str
    name: str
    url: str
    mime_type: str | None = None
    size_bytes: int
    duration: float | None = None
    width: int | None = None
    height: int | None = None
    source: str
    prompt: str
    created_at: datetime


class TimelineClipRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    asset_id: str | None = None
    track: str
    kind: str
    name: str
    start_time: float
    duration: float
    source_in: float
    source_url: str | None = None
    text: str
    style_json: str
    volume: float
    opacity: float
    transition: str
    created_at: datetime
    updated_at: datetime


class TimelineClipCreate(BaseModel):
    asset_id: str | None = None
    track: str = Field(default="primary", max_length=20)
    kind: str = Field(default="image", max_length=20)
    name: str = Field(default="", max_length=240)
    start_time: float = Field(default=0, ge=0)
    duration: float = Field(default=5, ge=0.2, le=3600)
    source_in: float = Field(default=0, ge=0)
    source_url: str | None = None
    text: str = Field(default="", max_length=4000)
    style_json: str = "{}"
    volume: float = Field(default=1.0, ge=0, le=2)
    opacity: float = Field(default=1.0, ge=0, le=1)
    transition: str = Field(default="fade", max_length=20)


class TimelineClipUpdate(BaseModel):
    start_time: float | None = Field(default=None, ge=0)
    duration: float | None = Field(default=None, ge=0.2, le=3600)
    source_in: float | None = Field(default=None, ge=0)
    track: str | None = Field(default=None, max_length=20)
    name: str | None = Field(default=None, max_length=240)
    text: str | None = Field(default=None, max_length=4000)
    style_json: str | None = None
    volume: float | None = Field(default=None, ge=0, le=2)
    opacity: float | None = Field(default=None, ge=0, le=1)
    transition: str | None = Field(default=None, max_length=20)


class TimelineSplitRequest(BaseModel):
    at: float = Field(ge=0.1)


class TimelineGenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=4000)
    template_id: str = Field(default="general", max_length=40)
    target_duration: int = Field(default=60, ge=10, le=600)
    text_model_id: str | None = None
    image_model_id: str | None = None
    speech_model_id: str | None = None


class ImageAssetGenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=4000)
    model_id: str = "mock-image"


class SpeechAssetGenerateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    model_id: str = "mock-speech"


class ResearchSearchRequest(BaseModel):
    outline: str = Field(min_length=1, max_length=6000)
    key_people: str = Field(default="", max_length=2000)
    key_events: str = Field(default="", max_length=4000)
    platforms: list[str] = Field(min_length=1)
    max_results: int = Field(default=6, ge=1, le=30)
    replace_existing: bool = False


class ResearchGenerateRequest(BaseModel):
    source_ids: list[str] = Field(min_length=1)
    target_duration: int = Field(default=45, ge=10, le=600)
    text_model_id: str | None = None
    image_model_id: str | None = None
    speech_model_id: str | None = None


class ResearchSourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    job_id: str | None = None
    platform: str
    url: str
    title: str
    summary: str
    author: str
    published_at: str | None = None
    thumbnail_url: str | None = None
    media_url: str | None = None
    media_type: str | None = None
    duration: float | None = None
    transcript: str
    rights_status: str
    selected: bool
    created_at: datetime


class ResearchPlatformStatus(BaseModel):
    id: str
    name: str
    session_ready: bool


class NetworkProxySetting(BaseModel):
    proxy_url: str = ""


ProjectRead.model_rebuild()
