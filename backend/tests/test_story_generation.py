from __future__ import annotations

import time


def wait_for_job(client, job_id: str, timeout: float = 3.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = client.get(f"/api/jobs/{job_id}")
        assert response.status_code == 200
        job = response.json()
        if job["status"] in {"succeeded", "failed"}:
            return job
        time.sleep(0.05)
    raise AssertionError(f"job {job_id} did not finish")


def test_models_expose_available_mock_text_adapter(client):
    response = client.get("/api/models")

    assert response.status_code == 200
    models = response.json()
    mock_text = next(model for model in models if model["id"] == "mock-text")
    assert mock_text["capability"] == "text"
    assert mock_text["available"] is True


def test_generate_story_creates_ordered_scenes(client):
    project = client.post(
        "/api/projects",
        json={
            "title": "山神借灯",
            "premise": "山村少年在暴雨夜向山神借一盏灯，却必须用自己的记忆偿还。",
            "genre": "民间故事",
            "tone": "神秘、温柔",
            "target_duration": 96,
        },
    ).json()

    started = client.post(
        f"/api/projects/{project['id']}/generate/story",
        json={"model_id": "mock-text"},
    )

    assert started.status_code == 202
    job = wait_for_job(client, started.json()["id"])
    assert job["status"] == "succeeded"

    generated = client.get(f"/api/projects/{project['id']}").json()
    assert generated["status"] == "story_ready"
    assert generated["revision"] == 1
    assert 6 <= len(generated["scenes"]) <= 12
    assert [scene["ordinal"] for scene in generated["scenes"]] == list(
        range(1, len(generated["scenes"]) + 1)
    )
    assert all(scene["narration"] for scene in generated["scenes"])
    assert all(scene["image_prompt"] for scene in generated["scenes"])
    assert 80 <= sum(scene["duration"] for scene in generated["scenes"]) <= 120
    assert generated["character_bible"]
    assert generated["style_prompt"]

    jobs = client.get(f"/api/projects/{project['id']}/jobs?limit=1").json()
    assert jobs[0]["id"] == started.json()["id"]


def test_unknown_story_model_returns_400(client):
    project = client.post(
        "/api/projects",
        json={"title": "测试", "premise": "一场没有发生过的雨。"},
    ).json()

    response = client.post(
        f"/api/projects/{project['id']}/generate/story",
        json={"model_id": "missing-model"},
    )

    assert response.status_code == 400
    assert "模型" in response.json()["detail"]
