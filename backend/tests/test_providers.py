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
