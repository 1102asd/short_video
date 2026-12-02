from __future__ import annotations

import os

from app.adapters.base import StoryModel
from app.adapters.media import (
    MockImageModel,
    MockSpeechModel,
    OpenAICompatibleImageModel,
    OpenAICompatibleSpeechModel,
)
from app.adapters.mock import MockTextModel
from app.adapters.openai_compatible import OpenAICompatibleTextModel
from app.schemas import ModelRead


def list_models() -> list[ModelRead]:
    has_openai = bool(os.getenv("OPENAI_API_KEY"))
    has_video = bool(os.getenv("VIDEO_API_BASE_URL"))
    return [
        ModelRead(
            id="mock-text",
            capability="text",
            provider="mock",
            display_name="离线故事引擎",
            protocol="local",
            available=True,
        ),
        ModelRead(
            id="openai-compatible-text",
            capability="text",
            provider="openai_compatible",
            display_name="OpenAI 兼容文本",
            protocol="chat_completions",
            available=has_openai,
        ),
        ModelRead(
            id="mock-image",
            capability="image",
            provider="mock",
            display_name="离线画面引擎",
            protocol="local",
            available=True,
        ),
        ModelRead(
            id="openai-compatible-image",
            capability="image",
            provider="openai_compatible",
            display_name="OpenAI 兼容图片",
            protocol="images",
            available=has_openai,
        ),
        ModelRead(
            id="mock-speech",
            capability="speech",
            provider="mock",
            display_name="离线旁白轨",
            protocol="local",
            available=True,
        ),
        ModelRead(
            id="openai-compatible-speech",
            capability="speech",
            provider="openai_compatible",
            display_name="OpenAI 兼容配音",
            protocol="audio_speech",
            available=has_openai,
        ),
        ModelRead(
            id="custom-video",
            capability="video",
            provider="custom",
            display_name="自定义视频协议",
            protocol="async_task",
            available=has_video,
        ),
    ]


def resolve_story_model(model_id: str) -> StoryModel:
    if model_id == "mock-text":
        return MockTextModel()
    if model_id == "openai-compatible-text":
        model = OpenAICompatibleTextModel()
        if not model.available:
            raise ValueError("文本模型未配置 OPENAI_API_KEY")
        return model
    raise ValueError(f"模型不存在或未启用：{model_id}")


def resolve_image_model(model_id: str):
    if model_id == "mock-image":
        return MockImageModel()
    if model_id == "openai-compatible-image":
        model = OpenAICompatibleImageModel()
        if not model.available:
            raise ValueError("图片模型未配置 OPENAI_API_KEY")
        return model
    raise ValueError(f"图片模型不存在或未启用：{model_id}")


def resolve_speech_model(model_id: str):
    if model_id == "mock-speech":
        return MockSpeechModel()
    if model_id == "openai-compatible-speech":
        model = OpenAICompatibleSpeechModel()
        if not model.available:
            raise ValueError("配音模型未配置 OPENAI_API_KEY")
        return model
    raise ValueError(f"配音模型不存在或未启用：{model_id}")
