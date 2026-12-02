from __future__ import annotations

from helpers import create_story_project, wait_for_job


def test_generate_images_and_speech(client):
    project = create_story_project(client, scenes=2)

    images_job = client.post(f"/api/projects/{project['id']}/generate/images", json={}).json()
    assert wait_for_job(client, images_job["id"])["status"] == "succeeded"

    after_images = client.get(f"/api/projects/{project['id']}").json()
    assert all(scene["image_url"] for scene in after_images["scenes"])
    assert after_images["status"] == "visuals_ready"

    speech_job = client.post(f"/api/projects/{project['id']}/generate/speech", json={}).json()
    assert wait_for_job(client, speech_job["id"])["status"] == "succeeded"

    after_speech = client.get(f"/api/projects/{project['id']}").json()
    assert all(scene["audio_url"] for scene in after_speech["scenes"])
    assert all(scene["audio_duration"] and scene["audio_duration"] > 0 for scene in after_speech["scenes"])
    assert after_speech["subtitle_url"].endswith("captions.srt")


def test_editing_narration_invalidates_audio_and_export(client):
    project = create_story_project(client, scenes=1)
    scene = project["scenes"][0]
    images_job = client.post(
        f"/api/projects/{project['id']}/generate/images", json={}
    ).json()
    wait_for_job(client, images_job["id"])
    speech_job = client.post(f"/api/projects/{project['id']}/generate/speech", json={}).json()
    wait_for_job(client, speech_job["id"])

    updated = client.patch(
        f"/api/projects/{project['id']}/scenes/{scene['id']}",
        json={"narration": "他忽然明白，船票背面写的不是名字，而是日期。"},
    )

    assert updated.status_code == 200
    payload = updated.json()
    assert payload["revision"] == 3
    assert payload["subtitle_url"] is None
    assert payload["scenes"][0]["audio_url"] is None


def test_single_scene_image_generation_only_changes_selected_scene(client):
    project = create_story_project(client, scenes=2)
    images_job = client.post(
        f"/api/projects/{project['id']}/generate/images", json={}
    ).json()
    wait_for_job(client, images_job["id"])
    before = client.get(f"/api/projects/{project['id']}").json()

    job = client.post(
        f"/api/projects/{project['id']}/scenes/{before['scenes'][0]['id']}/generate/image",
        json={},
    ).json()
    assert wait_for_job(client, job["id"])["status"] == "succeeded"

    after = client.get(f"/api/projects/{project['id']}").json()
    assert after["revision"] == before["revision"] + 1
    assert after["scenes"][0]["image_url"] != before["scenes"][0]["image_url"]
    assert after["scenes"][1]["image_url"] == before["scenes"][1]["image_url"]


def test_private_database_is_not_public_media(client):
    settings = client.app.state.settings
    (settings.storage_dir / "app.db").write_bytes(b"private")

    media_mounts = [
        route for route in client.app.routes if getattr(route, "path", None) == "/media"
    ]
    assert media_mounts
    assert media_mounts[0].app.directory == settings.media_dir
    assert not (settings.media_dir / "app.db").exists()


def test_title_only_update_preserves_ready_media(client):
    project = create_story_project(client, scenes=1)
    for path in ("generate/images", "generate/speech"):
        job = client.post(f"/api/projects/{project['id']}/{path}", json={}).json()
        wait_for_job(client, job["id"])
    ready = client.get(f"/api/projects/{project['id']}").json()

    updated = client.patch(
        f"/api/projects/{project['id']}",
        json={"title": "一个更准确的新标题"},
    ).json()

    assert updated["title"] == "一个更准确的新标题"
    assert updated["status"] == ready["status"]
    assert updated["subtitle_url"] == ready["subtitle_url"]
    assert updated["scenes"][0]["audio_url"] == ready["scenes"][0]["audio_url"]
