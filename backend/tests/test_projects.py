from __future__ import annotations


def test_health_reports_service_ready(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["service"] == "mujian"


def test_create_and_read_project(client):
    created = client.post(
        "/api/projects",
        json={
            "title": "雾海灯塔",
            "premise": "守灯人发现灯塔照亮的不是海面，而是失踪多年的记忆。",
            "genre": "悬疑",
            "tone": "克制、神秘",
            "target_duration": 90,
        },
    )

    assert created.status_code == 201
    project = created.json()
    assert project["title"] == "雾海灯塔"
    assert project["revision"] == 0
    assert project["scenes"] == []

    fetched = client.get(f"/api/projects/{project['id']}")

    assert fetched.status_code == 200
    assert fetched.json()["premise"].startswith("守灯人")


def test_update_project_increments_revision(client):
    project = client.post(
        "/api/projects",
        json={
            "title": "未命名故事",
            "premise": "一个关于回声的故事。",
        },
    ).json()

    updated = client.patch(
        f"/api/projects/{project['id']}",
        json={"title": "回声谷", "target_duration": 120},
    )

    assert updated.status_code == 200
    assert updated.json()["title"] == "回声谷"
    assert updated.json()["revision"] == 1


def test_missing_project_returns_404(client):
    response = client.get("/api/projects/not-a-project")

    assert response.status_code == 404
    assert "不存在" in response.json()["detail"]
