from __future__ import annotations

from sqlalchemy.orm import Session

from app.adapters.base import StoryModel
from app.adapters.media import (
    MockImageModel,
    MockSpeechModel,
    OpenAICompatibleImageModel,
    OpenAICompatibleSpeechModel,
)
from app.adapters.mock import MockTextModel
from app.adapters.openai_compatible import OpenAICompatibleTextModel
from app.adapters.vendors import AnthropicTextModel, GeminiTextModel
from app.models import ProviderConfig
from app.services.providers import (
    list_available_models,
    provider_credentials,
    resolve_provider,
)


def list_models(session: Session):
    return list_available_models(session)


def resolve_story_model(
    session: Session,
    provider_id: str | None,
    settings,
) -> StoryModel:
    provider = resolve_provider(session, provider_id, "text")
    return build_story_model(provider, settings)


def resolve_image_model(
    session: Session,
    provider_id: str | None,
    settings,
):
    provider = resolve_provider(session, provider_id, "image")
    return build_image_model(provider, settings)


def resolve_speech_model(
    session: Session,
    provider_id: str | None,
    settings,
):
    provider = resolve_provider(session, provider_id, "speech")
    return build_speech_model(provider, settings)


def build_story_model(provider: ProviderConfig, settings) -> StoryModel:
    if provider.protocol == "mock":
        return MockTextModel()
    api_key, headers, options = provider_credentials(provider, settings)
    if provider.protocol == "openai_chat":
        return OpenAICompatibleTextModel(
            provider.base_url or "",
            api_key,
            provider.model or "",
            headers,
            options,
        )
    if provider.protocol == "anthropic_messages":
        return AnthropicTextModel(
            provider.base_url or "",
            api_key,
            provider.model or "",
            headers,
            options,
        )
    if provider.protocol == "gemini_generate_content":
        return GeminiTextModel(
            provider.base_url or "",
            api_key,
            provider.model or "",
            headers,
            options,
        )
    raise ValueError(f"不支持的文本协议：{provider.protocol}")


def build_image_model(provider: ProviderConfig, settings):
    if provider.protocol == "mock":
        return MockImageModel()
    api_key, headers, options = provider_credentials(provider, settings)
    if provider.protocol == "openai_images":
        return OpenAICompatibleImageModel(
            provider.base_url or "",
            api_key,
            provider.model or "",
            headers,
            options,
        )
    raise ValueError(f"不支持的图片协议：{provider.protocol}")


def build_speech_model(provider: ProviderConfig, settings):
    if provider.protocol == "mock":
        return MockSpeechModel()
    api_key, headers, options = provider_credentials(provider, settings)
    if provider.protocol == "openai_speech":
        return OpenAICompatibleSpeechModel(
            provider.base_url or "",
            api_key,
            provider.model or "",
            headers,
            options,
        )
    raise ValueError(f"不支持的配音协议：{provider.protocol}")
