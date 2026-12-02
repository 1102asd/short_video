from __future__ import annotations

import time


def wait_for_job(client, job_id: str, timeout: float = 8.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = client.get(f"/api/jobs/{job_id}")
        assert response.status_code == 200
        job = response.json()
        if job["status"] in {"succeeded", "failed", "cancelled"}:
            return job
        time.sleep(0.05)
    raise AssertionError(f"job {job_id} did not finish")


def create_story_project(client, scenes: int = 2) -> dict:
    from app.models import Project, Scene

    project = client.post(
        "/api/projects",
        json={
            "title": "最后一班渡船",
            "premise": "摆渡人发现每到午夜，船上都会多出一个不存在的人。",
            "genre": "悬疑",
            "tone": "安静、潮湿",
            "target_duration": 60,
        },
    ).json()
    with client.app.state.session_factory() as session:
        entity = session.get(Project, project["id"])
        entity.status = "story_ready"
        entity.character_bible = "同一位穿蓑衣的中年摆渡人，墨蓝雨夜，暖黄船灯。"
        entity.style_prompt = "电影感国风悬疑插画，冷蓝与暖黄对比，雨雾颗粒。"
        for index in range(1, scenes + 1):
            session.add(
                Scene(
                    project_id=project["id"],
                    ordinal=index,
                    narration=f"第 {index} 个镜头：江面没有风，船上却传来第二个人呼吸的声音。",
                    image_prompt=(
                        f"{entity.style_prompt}；{entity.character_bible}；镜头 {index}，雨夜渡船"
                    ),
                    duration=3.0,
                    transition="push" if index % 2 else "fade",
                )
            )
        session.commit()
    return client.get(f"/api/projects/{project['id']}").json()
