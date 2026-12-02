from __future__ import annotations

import json
import subprocess
import sys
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
    output = settings.storage_dir / "projects" / project["id"] / "export" / "final.mp4"
    assert output.exists()
    probe = ffprobe(output)
    streams = {stream["codec_type"]: stream for stream in probe["streams"]}
    assert streams["video"]["width"] == 360
    assert streams["video"]["height"] == 640
    assert "audio" in streams

    download = client.get(f"/api/projects/{project['id']}/export")
    assert download.status_code == 200
    assert len(download.content) > 1000
