from __future__ import annotations

import json
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ProviderConfig, new_id, utcnow
from app.schemas import (
    ModelRead,
    ProviderCreate,
    ProviderDiscoveryRequest,
    ProviderRead,
    ProviderTestResult,
    ProviderUpdate,
)
from app.security import decrypt_secret, encrypt_secret

BUILTIN_PROVIDERS = [
    {
        "id": "mock-text",
        "capability": "text",
        "vendor": "builtin",
        "display_name": "离线文本引擎",
        "protocol": "mock",
        "is_default": True,
    },
    {
        "id": "mock-image",
        "capability": "image",
        "vendor": "builtin",
        "display_name": "离线画面引擎",
        "protocol": "mock",
        "is_default": True,
    },
    {
        "id": "mock-speech",
        "capability": "speech",
        "vendor": "builtin",
        "display_name": "离线旁白引擎",
        "protocol": "mock",
        "is_default": True,
    },
    {
        "id": "mock-video",
        "capability": "video",
        "vendor": "builtin",
        "display_name": "离线视频占位",
        "protocol": "mock",
        "is_default": True,
    },
    {
        "id": "mock-vision",
        "capability": "vision",
        "vendor": "builtin",
        "display_name": "离线图片识别",
        "protocol": "mock",
        "is_default": True,
    },
]


def ensure_default_providers(session_factory) -> None:
    with session_factory() as session:
        existing_ids = set(session.scalars(select(ProviderConfig.id)).all())
        for item in BUILTIN_PROVIDERS:
            if item["id"] in existing_ids:
                continue
            session.add(
                ProviderConfig(
                    **item,
                    group_id=item["id"],
                    enabled=1,
                    base_url=None,
                    model=None,
                    api_key_encrypted=None,
                )
            )
        session.commit()


def provider_read(provider: ProviderConfig) -> ProviderRead:
    return ProviderRead(
        id=provider.id,
        group_id=provider.group_id or provider.id,
        capability=provider.capability,
        vendor=provider.vendor,
        display_name=provider.display_name,
        protocol=provider.protocol,
        base_url=provider.base_url,
        model=provider.model,
        has_api_key=bool(provider.api_key_encrypted),
        headers_json=provider.headers_json,
        options_json=provider.options_json,
        enabled=bool(provider.enabled),
        is_default=bool(provider.is_default),
        created_at=provider.created_at,
        updated_at=provider.updated_at,
    )


def list_providers(session: Session) -> list[ProviderRead]:
    providers = session.scalars(
        select(ProviderConfig).order_by(
            ProviderConfig.capability,
            ProviderConfig.is_default.desc(),
            ProviderConfig.created_at,
        )
    ).all()
    return [provider_read(provider) for provider in providers]


def list_available_models(session: Session) -> list[ModelRead]:
    providers = session.scalars(
        select(ProviderConfig)
        .where(ProviderConfig.enabled == 1)
        .order_by(
            ProviderConfig.capability,
            ProviderConfig.is_default.desc(),
            ProviderConfig.created_at,
        )
    ).all()
    return [
        ModelRead(
            id=provider.id,
            capability=provider.capability,
            provider=provider.vendor,
            display_name=provider.display_name,
            protocol=provider.protocol,
            available=provider.protocol == "mock"
            or bool(
                provider.api_key_encrypted
                and provider.base_url
                and provider.model
            ),
            model=provider.model,
            is_default=bool(provider.is_default),
        )
        for provider in providers
    ]


def create_provider(
    session: Session,
    payload: ProviderCreate,
    settings,
) -> ProviderRead:
    if payload.group_id:
        existing_route = session.scalar(
            select(ProviderConfig).where(
                ProviderConfig.group_id == payload.group_id,
                ProviderConfig.capability == payload.capability,
            )
        )
        if existing_route is not None:
            update_payload = ProviderUpdate(
                **payload.model_dump(exclude={"group_id"})
            )
            return update_provider(
                session,
                existing_route,
                update_payload,
                settings,
            )
    if payload.is_default:
        _clear_default(session, payload.capability)
    api_key_encrypted = (
        encrypt_secret(payload.api_key, settings)
        if payload.api_key
        else None
    )
    if api_key_encrypted is None and payload.group_id:
        keyed_sibling = session.scalar(
            select(ProviderConfig)
            .where(
                ProviderConfig.group_id == payload.group_id,
                ProviderConfig.api_key_encrypted.is_not(None),
            )
            .order_by(ProviderConfig.created_at)
        )
        if keyed_sibling is not None:
            api_key_encrypted = keyed_sibling.api_key_encrypted
    provider = ProviderConfig(
        group_id=payload.group_id or new_id(),
        capability=payload.capability,
        vendor=payload.vendor,
        display_name=payload.display_name,
        protocol=payload.protocol,
        base_url=payload.base_url,
        model=payload.model,
        api_key_encrypted=api_key_encrypted,
        headers_json=payload.headers_json,
        options_json=payload.options_json,
        enabled=1 if payload.enabled else 0,
        is_default=1 if payload.is_default else 0,
    )
    session.add(provider)
    session.commit()
    session.refresh(provider)
    _ensure_default(session, payload.capability)
    session.refresh(provider)
    return provider_read(provider)


def update_provider(
    session: Session,
    provider: ProviderConfig,
    payload: ProviderUpdate,
    settings,
) -> ProviderRead:
    changes = payload.model_dump(exclude_unset=True)
    old_capability = provider.capability
    new_capability = changes.get("capability", provider.capability)
    if changes.pop("is_default", False):
        _clear_default(session, new_capability)
        provider.is_default = 1
    elif "is_default" in payload.model_fields_set:
        provider.is_default = 0
    for field in (
        "capability",
        "vendor",
        "display_name",
        "protocol",
        "base_url",
        "model",
        "headers_json",
        "options_json",
    ):
        if field in changes:
            setattr(provider, field, changes[field])
    if "enabled" in changes:
        provider.enabled = 1 if changes["enabled"] else 0
    if "api_key" in changes:
        api_key = changes["api_key"]
        if api_key:
            provider.api_key_encrypted = encrypt_secret(api_key, settings)
    provider.updated_at = utcnow()
    session.commit()
    _ensure_default(session, old_capability)
    _ensure_default(session, new_capability)
    session.refresh(provider)
    return provider_read(provider)


def delete_provider(session: Session, provider: ProviderConfig) -> None:
    capability = provider.capability
    session.delete(provider)
    session.commit()
    _ensure_default(session, capability)


def resolve_provider(
    session: Session,
    provider_id: str | None,
    capability: str,
) -> ProviderConfig:
    if provider_id:
        provider = session.get(ProviderConfig, provider_id)
    else:
        provider = session.scalar(
            select(ProviderConfig).where(
                ProviderConfig.capability == capability,
                ProviderConfig.enabled == 1,
                ProviderConfig.is_default == 1,
            )
        )
    if provider is None:
        raise ValueError(f"没有可用的{capability}模型")
    if provider.capability != capability:
        raise ValueError("模型能力不匹配")
    if not provider.enabled:
        raise ValueError("模型已停用")
    return provider


def provider_credentials(provider: ProviderConfig, settings) -> tuple[str, dict[str, str], dict[str, Any]]:
    api_key = decrypt_secret(provider.api_key_encrypted, settings)
    try:
        headers = json.loads(provider.headers_json or "{}")
    except json.JSONDecodeError as exc:
        raise ValueError("请求头 JSON 格式不正确") from exc
    try:
        options = json.loads(provider.options_json or "{}")
    except json.JSONDecodeError as exc:
        raise ValueError("扩展参数 JSON 格式不正确") from exc
    return api_key, {str(k): str(v) for k, v in headers.items()}, options


def test_provider(provider: ProviderConfig, settings) -> ProviderTestResult:
    if provider.protocol == "mock":
        return ProviderTestResult(ok=True, message="本地 Mock 模型可用")
    if not provider.base_url:
        return ProviderTestResult(ok=False, message="缺少 Base URL")
    api_key, extra_headers, _ = provider_credentials(provider, settings)
    if not api_key:
        return ProviderTestResult(ok=False, message="缺少 API Key")
    base = provider.base_url.rstrip("/")
    try:
        with httpx.Client(timeout=20) as client:
            if provider.protocol == "openai_chat":
                headers = {"Authorization": f"Bearer {api_key}", **extra_headers}
                response = client.post(
                    f"{base}/chat/completions",
                    headers=headers,
                    json={
                        "model": provider.model,
                        "messages": [{"role": "user", "content": "ping"}],
                        "max_tokens": 1,
                    },
                )
            elif provider.protocol == "anthropic_messages":
                headers = {
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    **extra_headers,
                }
                response = client.post(
                    f"{base}/messages",
                    headers=headers,
                    json={
                        "model": provider.model,
                        "max_tokens": 1,
                        "messages": [{"role": "user", "content": "ping"}],
                    },
                )
            elif provider.protocol == "gemini_generate_content":
                response = client.post(
                    f"{base}/models/{provider.model}:generateContent",
                    params={"key": api_key},
                    headers=extra_headers,
                    json={"contents": [{"parts": [{"text": "ping"}]}]},
                )
            else:
                response = client.get(
                    f"{base}/models",
                    headers={"Authorization": f"Bearer {api_key}", **extra_headers},
                )
            response.raise_for_status()
    except httpx.HTTPError as exc:
        return ProviderTestResult(ok=False, message=f"连接失败：{exc}")
    return ProviderTestResult(ok=True, message="连接成功")


def discover_models(payload: ProviderDiscoveryRequest) -> list[str]:
    return _fetch_model_ids(
        payload.base_url,
        payload.protocol,
        payload.api_key or "",
        _parse_headers(payload.headers_json),
    )


def discover_provider_models(
    provider: ProviderConfig,
    settings,
) -> list[str]:
    api_key, headers, _ = provider_credentials(provider, settings)
    return _fetch_model_ids(
        provider.base_url or "",
        provider.protocol,
        api_key,
        headers,
    )


def _fetch_model_ids(
    base_url: str,
    protocol: str,
    api_key: str,
    headers: dict[str, str],
) -> list[str]:
    if protocol == "mock":
        return []
    if not base_url or not api_key:
        raise ValueError("先填写 Base URL 和 API Key")
    base = base_url.rstrip("/")
    try:
        with httpx.Client(timeout=15) as client:
            if protocol in {"openai_chat", "openai_vision", "openai_images", "openai_speech"}:
                response = client.get(
                    f"{base}/models",
                    headers={"Authorization": f"Bearer {api_key}", **headers},
                )
            elif protocol == "anthropic_messages":
                response = client.get(
                    f"{base}/models",
                    headers={
                        "x-api-key": api_key,
                        "anthropic-version": "2023-06-01",
                        **headers,
                    },
                )
            elif protocol == "gemini_generate_content":
                response = client.get(
                    f"{base}/models",
                    params={"key": api_key},
                    headers=headers,
                )
            else:
                raise ValueError("该协议暂不支持自动获取模型列表")
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise ValueError(f"获取模型列表失败：{exc}") from exc
    payload = response.json()
    if isinstance(payload, dict):
        items = payload.get("data") or payload.get("models") or []
    else:
        items = payload
    models: list[str] = []
    for item in items:
        if isinstance(item, str):
            value = item
        elif isinstance(item, dict):
            value = item.get("id") or item.get("name") or ""
        else:
            continue
        value = str(value).removeprefix("models/")
        if value and value not in models:
            models.append(value)
    return models


def _parse_headers(value: str) -> dict[str, str]:
    try:
        data = json.loads(value or "{}")
    except json.JSONDecodeError as exc:
        raise ValueError("请求头 JSON 格式不正确") from exc
    return {str(key): str(item) for key, item in data.items()}


def _clear_default(session: Session, capability: str) -> None:
    for provider in session.scalars(
        select(ProviderConfig).where(
            ProviderConfig.capability == capability,
            ProviderConfig.is_default == 1,
        )
    ).all():
        provider.is_default = 0


def _ensure_default(session: Session, capability: str) -> None:
    current = session.scalar(
        select(ProviderConfig).where(
            ProviderConfig.capability == capability,
            ProviderConfig.enabled == 1,
            ProviderConfig.is_default == 1,
        )
    )
    if current is not None:
        return
    fallback = session.scalar(
        select(ProviderConfig)
        .where(
            ProviderConfig.capability == capability,
            ProviderConfig.enabled == 1,
        )
        .order_by(ProviderConfig.protocol.desc(), ProviderConfig.created_at)
    )
    if fallback is not None:
        fallback.is_default = 1
    session.commit()
