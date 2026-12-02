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
    client.post(f"/api/projects/{project['id']}/generate/images", json={})
    speech_job = client.post(f"/api/projects/{project['id']}/generate/speech", json={}).json()
    wait_for_job(client, speech_job["id"])

    updated = client.patch(
        f"/api/projects/{project['id']}/scenes/{scene['id']}",
        json={"narration": "他忽然明白，船票背面写的不是名字，而是日期。"},
    )

    assert updated.status_code == 200
    payload = updated.json()
    assert payload["revision"] == 1
    assert payload["subtitle_url"] is None
    assert payload["scenes"][0]["audio_url"] is None
