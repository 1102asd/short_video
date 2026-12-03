from __future__ import annotations

import io
import subprocess
import sys
from pathlib import Path

from PIL import Image

from helpers import wait_for_job


def make_png(color: tuple[int, int, int] = (30, 90, 130)) -> bytes:
    image = Image.new("RGB", (64, 96), color)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def test_general_project_upload_and_timeline_clip_crud(client):
    project = client.post(
        "/api/projects",
        json={
            "title": "通用项目",
            "premise": "任意主题都可以从空白时间轴开始。",
            "aspect_ratio": "9:16",
            "width": 360,
            "height": 640,
            "template_id": "blank",
        },
    ).json()
    assert project["assets"] == []
    assert project["clips"] == []

    upload = client.post(
        f"/api/projects/{project['id']}/assets/upload",
        files={"file": ("cover.png", make_png(), "image/png")},
    )
    assert upload.status_code == 201
    asset = upload.json()
    assert asset["kind"] == "image"
    assert asset["source"] == "upload"

    created = client.post(
        f"/api/projects/{project['id']}/clips",
        json={
            "asset_id": asset["id"],
            "track": "primary",
            "kind": "image",
            "name": "封面",
            "start_time": 0,
            "duration": 5,
        },
    )
    assert created.status_code == 201
    clip = created.json()
    assert clip["source_url"] == asset["url"]

    updated = client.patch(
        f"/api/projects/{project['id']}/clips/{clip['id']}",
        json={"start_time": 2, "duration": 8, "transition": "slide"},
    ).json()
    assert updated["start_time"] == 2
    assert updated["duration"] == 8

    split = client.post(
        f"/api/projects/{project['id']}/clips/{clip['id']}/split",
        json={"at": 3},
    )
    assert split.status_code == 200
    assert len(split.json()) == 2

    second = split.json()[1]
    deleted = client.delete(
        f"/api/projects/{project['id']}/clips/{second['id']}"
    )
    assert deleted.status_code == 204


def test_generate_general_first_cut_and_render(client):
    project = client.post(
        "/api/projects",
        json={
            "title": "城市夜行",
            "premise": "雨夜的霓虹、地铁和便利店构成一段没有台词的都市观察。",
            "target_duration": 30,
            "width": 360,
            "height": 640,
        },
    ).json()
    job = client.post(
        f"/api/projects/{project['id']}/generate/timeline",
        json={
            "prompt": "雨夜霓虹与地铁，一段没有台词的都市观察。",
            "template_id": "general",
            "target_duration": 30,
        },
    ).json()
    assert wait_for_job(client, job["id"], timeout=30)["status"] == "succeeded"

    generated = client.get(f"/api/projects/{project['id']}").json()
    assert generated["status"] == "timeline_ready"
    assert len(generated["assets"]) >= 3
    assert any(clip["track"] == "primary" for clip in generated["clips"])
    assert any(clip["track"] == "text" for clip in generated["clips"])
    assert any(clip["track"] == "audio" for clip in generated["clips"])

    render_job = client.post(f"/api/projects/{project['id']}/render", json={}).json()
    result = wait_for_job(client, render_job["id"], timeout=60)
    assert result["status"] == "succeeded", result
    rendered = client.get(f"/api/projects/{project['id']}").json()
    output = client.app.state.settings.media_dir / rendered["export_url"].removeprefix(
        "/media/"
    )
    assert output.exists()
    ffprobe = Path(sys.prefix) / "bin" / "ffprobe"
    probe = subprocess.run(
        [
            str(ffprobe),
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,width,height",
            "-of",
            "json",
            str(output),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert '"video"' in probe.stdout
    assert '"audio"' in probe.stdout
