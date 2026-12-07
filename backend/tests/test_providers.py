from __future__ import annotations

from sqlalchemy import select


def test_builtin_model_providers_are_seeded(client):
    providers = client.get("/api/providers").json()

    assert any(item["id"] == "mock-text" and item["is_default"] for item in providers)
    assert any(item["id"] == "mock-image" for item in providers)
    assert any(item["id"] == "mock-speech" for item in providers)


def test_provider_crud_stores_encrypted_key_and_default(client):
    created = client.post(
        "/api/providers",
        json={
            "capability": "text",
            "vendor": "deepseek",
            "display_name": "DeepSeek 文本",
            "protocol": "openai_chat",
            "base_url": "https://api.deepseek.com/v1",
            "model": "deepseek-chat",
            "api_key": "sk-test-secret",
            "headers_json": "{}",
            "options_json": "{\"temperature\":0.5}",
            "enabled": True,
            "is_default": True,
        },
    )

    assert created.status_code == 201
    provider = created.json()
    assert provider["has_api_key"] is True
    assert "api_key" not in provider

    from app.models import ProviderConfig

    with client.app.state.session_factory() as session:
        row = session.get(ProviderConfig, provider["id"])
        assert row is not None
        assert row.api_key_encrypted
        assert "sk-test-secret" not in row.api_key_encrypted

    models = client.get("/api/models").json()
    selected = next(item for item in models if item["id"] == provider["id"])
    assert selected["available"] is True
    assert selected["is_default"] is True
    old_mock = next(item for item in models if item["id"] == "mock-text")
    assert old_mock["is_default"] is False

    updated = client.patch(
        f"/api/providers/{provider['id']}",
        json={"display_name": "DeepSeek Chat", "model": "deepseek-reasoner"},
    ).json()
    assert updated["display_name"] == "DeepSeek Chat"
    assert updated["has_api_key"] is True

    deleted = client.delete(f"/api/providers/{provider['id']}")
    assert deleted.status_code == 204
    providers = client.get("/api/providers").json()
    assert not any(item["id"] == provider["id"] for item in providers)
    assert any(item["id"] == "mock-text" and item["is_default"] for item in providers)


def test_mock_provider_connection_check(client):
    response = client.post("/api/providers/mock-text/test")

    assert response.status_code == 200
    assert response.json()["ok"] is True


def test_provider_routes_can_share_one_supplier_group(client):
    group_id = "openai-compatible-group"
    text = client.post(
        "/api/providers",
        json={
            "group_id": group_id,
            "capability": "text",
            "vendor": "openai-compatible",
            "display_name": "OpenAI 兼容网关",
            "protocol": "openai_chat",
            "base_url": "https://gateway.example.com/v1",
            "model": "chat-model",
            "api_key": "sk-group-test",
            "headers_json": "{}",
            "options_json": "{}",
            "enabled": True,
            "is_default": True,
        },
    )
    image = client.post(
        "/api/providers",
        json={
            "group_id": group_id,
            "capability": "image",
            "vendor": "openai-compatible",
            "display_name": "OpenAI 兼容网关",
            "protocol": "openai_images",
            "base_url": "https://gateway.example.com/v1",
            "model": "image-model",
            "api_key": "sk-group-test",
            "headers_json": "{}",
            "options_json": "{}",
            "enabled": True,
            "is_default": False,
        },
    )

    assert text.status_code == 201
    assert image.status_code == 201
    assert text.json()["group_id"] == group_id
    assert image.json()["group_id"] == group_id

    providers = client.get("/api/providers").json()
    routes = [item for item in providers if item["group_id"] == group_id]
    assert {item["capability"] for item in routes} == {"text", "image"}

    models = client.get("/api/models").json()
    grouped_models = [
        item for item in models if item["id"] in {text.json()["id"], image.json()["id"]}
    ]
    assert {item["capability"] for item in grouped_models} == {"text", "image"}


def test_new_group_route_inherits_existing_supplier_key(client):
    group_id = "keyed-supplier-group"
    text = client.post(
        "/api/providers",
        json={
            "group_id": group_id,
            "capability": "text",
            "vendor": "openai",
            "display_name": "OpenAI",
            "protocol": "openai_chat",
            "base_url": "https://api.openai.com/v1",
            "model": "gpt-4.1",
            "api_key": "sk-shared-group-key",
            "headers_json": "{}",
            "options_json": "{}",
            "enabled": True,
            "is_default": False,
        },
    )
    image = client.post(
        "/api/providers",
        json={
            "group_id": group_id,
            "capability": "image",
            "vendor": "openai",
            "display_name": "OpenAI",
            "protocol": "openai_images",
            "base_url": "https://api.openai.com/v1",
            "model": "gpt-image-1",
            "headers_json": "{}",
            "options_json": "{}",
            "enabled": True,
            "is_default": False,
        },
    )

    assert text.status_code == 201
    assert image.status_code == 201
    assert image.json()["has_api_key"] is True
    models = client.get("/api/models").json()
    image_model = next(item for item in models if item["id"] == image.json()["id"])
    assert image_model["available"] is True


def test_create_route_is_idempotent_per_group_and_capability(client):
    group_id = "retry-safe-group"
    first = client.post(
        "/api/providers",
        json={
            "group_id": group_id,
            "capability": "text",
            "vendor": "custom",
            "display_name": "Retry Safe",
            "protocol": "openai_chat",
            "base_url": "https://gateway.example.com/v1",
            "model": "first-model",
            "api_key": "sk-retry-key",
            "headers_json": "{}",
            "options_json": "{}",
            "enabled": True,
            "is_default": False,
        },
    )
    retried = client.post(
        "/api/providers",
        json={
            "group_id": group_id,
            "capability": "text",
            "vendor": "custom",
            "display_name": "Retry Safe",
            "protocol": "openai_chat",
            "base_url": "https://gateway.example.com/v1",
            "model": "retried-model",
            "headers_json": "{}",
            "options_json": "{}",
            "enabled": True,
            "is_default": False,
        },
    )

    assert first.status_code == 201
    assert retried.status_code == 201
    assert retried.json()["id"] == first.json()["id"]
    assert retried.json()["model"] == "retried-model"
    routes = [
        item
        for item in client.get("/api/providers").json()
        if item["group_id"] == group_id and item["capability"] == "text"
    ]
    assert len(routes) == 1


def test_delete_missing_provider_route_is_idempotent(client):
    response = client.delete("/api/providers/missing-provider-route")

    assert response.status_code == 204
