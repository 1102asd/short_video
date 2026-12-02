from __future__ import annotations

import json
import hashlib
import subprocess
import sys
import threading
from pathlib import Path

from helpers import create_story_project, wait_for_job


def ffprobe(path: Path) -> dict:
    binary = Path(sys.prefix) / "bin" / "ffprobe"
    result = subprocess.run(
        [
            str(binary),
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,width,height",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def test_render_project_creates_vertical_mp4_with_audio(client):
    project = create_story_project(client, scenes=2)
    images_job = client.post(f"/api/projects/{project['id']}/generate/images", json={}).json()
    wait_for_job(client, images_job["id"])
    speech_job = client.post(f"/api/projects/{project['id']}/generate/speech", json={}).json()
    wait_for_job(client, speech_job["id"])

    render_job = client.post(f"/api/projects/{project['id']}/render", json={}).json()
    result = wait_for_job(client, render_job["id"], timeout=30)

    assert result["status"] == "succeeded", result
    rendered = client.get(f"/api/projects/{project['id']}").json()
    assert rendered["status"] == "rendered"
    assert rendered["export_url"].endswith("final.mp4")

    settings = client.app.state.settings
    relative = rendered["export_url"].removeprefix("/media/")
    output = settings.media_dir / relative
    assert output.exists()
    probe = ffprobe(output)
    streams = {stream["codec_type"]: stream for stream in probe["streams"]}
    assert streams["video"]["width"] == 360
    assert streams["video"]["height"] == 640
    assert "audio" in streams

    download = client.get(f"/api/projects/{project['id']}/export")
    assert download.status_code == 200
    assert len(download.content) > 1000
    assert _frame_hash(output, 0.2) != _frame_hash(output, 1.2)


def test_stale_render_is_cancelled_before_publish(client, monkeypatch):
    from app.services import rendering

    project = create_story_project(client, scenes=2)
    images_job = client.post(
        f"/api/projects/{project['id']}/generate/images", json={}
    ).json()
    wait_for_job(client, images_job["id"])
    speech_job = client.post(
        f"/api/projects/{project['id']}/generate/speech", json={}
    ).json()
    wait_for_job(client, speech_job["id"])

    entered = threading.Event()
    release = threading.Event()
    original = rendering._run_ffmpeg

    def blocked_ffmpeg(*args, **kwargs):
        entered.set()
        assert release.wait(10)
        return original(*args, **kwargs)

    monkeypatch.setattr(rendering, "_run_ffmpeg", blocked_ffmpeg)
    render_job = client.post(f"/api/projects/{project['id']}/render", json={}).json()
    assert entered.wait(5)

    current = client.get(f"/api/projects/{project['id']}").json()
    client.patch(
        f"/api/projects/{project['id']}/scenes/{current['scenes'][0]['id']}",
        json={"narration": "新的旁白会让旧渲染失效。"},
    )
    release.set()

    result = wait_for_job(client, render_job["id"], timeout=30)
    assert result["status"] == "cancelled"
    refreshed = client.get(f"/api/projects/{project['id']}").json()
    assert refreshed["export_url"] is None


def test_failed_render_keeps_previous_export(client, monkeypatch):
    from app.adapters.base import ModelRequestError
    from app.services import rendering

    project = create_story_project(client, scenes=1)
    for path in ("generate/images", "generate/speech"):
        job = client.post(f"/api/projects/{project['id']}/{path}", json={}).json()
        wait_for_job(client, job["id"])
    first = client.post(f"/api/projects/{project['id']}/render", json={}).json()
    assert wait_for_job(client, first["id"], timeout=30)["status"] == "succeeded"
    previous = client.get(f"/api/projects/{project['id']}").json()
    previous_export = previous["export_url"]

    def fail_ffmpeg(*args, **kwargs):
        raise ModelRequestError("模拟渲染失败")

    monkeypatch.setattr(rendering, "_run_ffmpeg", fail_ffmpeg)
    second = client.post(f"/api/projects/{project['id']}/render", json={}).json()
    assert wait_for_job(client, second["id"])["status"] == "failed"

    refreshed = client.get(f"/api/projects/{project['id']}").json()
    assert refreshed["export_url"] == previous_export
    settings = client.app.state.settings
    assert (settings.media_dir / previous_export.removeprefix("/media/")).exists()


def test_render_rebuilds_subtitles_from_new_duration(client):
    project = create_story_project(client, scenes=1)
    for path in ("generate/images", "generate/speech"):
        job = client.post(f"/api/projects/{project['id']}/{path}", json={}).json()
        wait_for_job(client, job["id"])
    client.patch(
        f"/api/projects/{project['id']}/scenes/{project['scenes'][0]['id']}",
        json={"duration": 15},
    )

    render_job = client.post(f"/api/projects/{project['id']}/render", json={}).json()
    assert wait_for_job(client, render_job["id"], timeout=30)["status"] == "succeeded"
    rendered = client.get(f"/api/projects/{project['id']}").json()
    settings = client.app.state.settings
    subtitle = settings.media_dir / rendered["subtitle_url"].removeprefix("/media/")
    content = subtitle.read_text(encoding="utf-8")
    assert "00:00:00,000 --> 00:00:15,000" in content


def _frame_hash(video: Path, timestamp: float) -> str:
    ffmpeg = Path(sys.prefix) / "bin" / "ffmpeg"
    result = subprocess.run(
        [
            str(ffmpeg),
            "-v",
            "error",
            "-ss",
            str(timestamp),
            "-i",
            str(video),
            "-frames:v",
            "1",
            "-f",
            "md5",
            "-",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return hashlib.sha256(result.stdout.encode()).hexdigest()
