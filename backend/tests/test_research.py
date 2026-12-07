from __future__ import annotations

from helpers import wait_for_job


def test_research_mock_pipeline_creates_sources_and_timeline(client):
    project = client.post(
        "/api/projects",
        json={
            "title": "研究速览",
            "premise": "整理关键人物和事件并生成短视频",
            "target_duration": 30,
            "width": 360,
            "height": 640,
        },
    ).json()

    platforms = client.get("/api/research/platforms").json()
    assert any(item["id"] == "mock" for item in platforms)

    search_job = client.post(
        f"/api/projects/{project['id']}/research/search",
        json={
            "outline": "一场改变城市交通规划的事件",
            "key_people": "规划师、通勤者",
            "key_events": "地铁新线开通",
            "platforms": ["mock"],
            "max_results": 3,
        },
    ).json()
    assert wait_for_job(client, search_job["id"])["status"] == "succeeded"

    sources = client.get(
        f"/api/projects/{project['id']}/research/sources"
    ).json()
    assert len(sources) == 3
    assert all(source["platform"] == "mock" for source in sources)

    generate_job = client.post(
        f"/api/projects/{project['id']}/research/generate",
        json={
            "source_ids": [source["id"] for source in sources],
            "target_duration": 24,
        },
    ).json()
    assert wait_for_job(client, generate_job["id"], timeout=30)["status"] == "succeeded"

    refreshed = client.get(f"/api/projects/{project['id']}").json()
    assert len(refreshed["clips"]) >= 6
    assert any(clip["track"] == "primary" for clip in refreshed["clips"])
    assert any(clip["track"] == "text" for clip in refreshed["clips"])


def test_browser_session_state_can_be_saved(client):
    saved = client.post(
        "/api/research/platforms/youtube/session",
        json=[{"name": "SID", "value": "demo", "domain": ".youtube.com", "path": "/"}],
    )
    assert saved.status_code == 204

    statuses = client.get("/api/research/platforms").json()
    youtube = next(item for item in statuses if item["id"] == "youtube")
    assert youtube["session_ready"] is True

    removed = client.delete("/api/research/platforms/youtube/session")
    assert removed.status_code == 204


def test_bulk_cookies_are_distributed_by_domain(client):
    result = client.post(
        "/api/research/platforms/sessions/bulk",
        json={
            "cookies": [
                {
                    "name": "SID",
                    "value": "demo",
                    "domain": ".youtube.com",
                    "path": "/",
                },
                {
                    "name": "sessionid",
                    "value": "demo",
                    "domain": ".tiktok.com",
                    "path": "/",
                },
            ],
            "origins": [],
        },
    )
    assert result.status_code == 200
    assert result.json() == {"youtube": 1, "tiktok": 1}

    youtube = client.get("/api/research/platforms/youtube/session").json()
    assert youtube["cookies"][0]["domain"] == ".youtube.com"
    tiktok = client.get("/api/research/platforms/tiktok/session").json()
    assert tiktok["cookies"][0]["domain"] == ".tiktok.com"


def test_network_proxy_setting_roundtrip(client):
    updated = client.put(
        "/api/settings/network",
        json={"proxy_url": "http://127.0.0.1:7899"},
    )
    assert updated.status_code == 200
    loaded = client.get("/api/settings/network").json()
    assert loaded["proxy_url"] == "http://127.0.0.1:7899"
