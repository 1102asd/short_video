from __future__ import annotations

import json
import mimetypes
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.adapters.media import ImageRequest, MediaResult, SpeechRequest, probe_duration
from app.adapters.registry import resolve_image_model, resolve_speech_model
from app.models import Asset, Project, utcnow
from app.services.media import _media_url

ALLOWED_EXTENSIONS = {
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".webp": "image",
    ".mp4": "video",
    ".mov": "video",
    ".webm": "video",
    ".mp3": "audio",
    ".wav": "audio",
    ".m4a": "audio",
    ".aac": "audio",
}
MAX_UPLOAD_BYTES = 300 * 1024 * 1024


def upload_asset(
    session: Session,
    project: Project,
    upload: UploadFile,
    settings,
) -> Asset:
    suffix = Path(upload.filename or "").suffix.lower()
    kind = ALLOWED_EXTENSIONS.get(suffix)
    if kind is None:
        raise HTTPException(status_code=400, detail="不支持该文件类型")

    asset_id = str(uuid.uuid4())
    target = (
        settings.projects_dir
        / project.id
        / "assets"
        / "uploads"
        / f"{asset_id}{suffix}"
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    size = 0
    upload.file.seek(0)
    with target.open("wb") as output:
        while chunk := upload.file.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_UPLOAD_BYTES:
                output.close()
                target.unlink(missing_ok=True)
                raise HTTPException(status_code=413, detail="文件超过 300 MB")
            output.write(chunk)

    duration, width, height = probe_media(target, kind)
    asset = Asset(
        id=asset_id,
        project_id=project.id,
        kind=kind,
        name=upload.filename or target.name,
        url=_media_url(target, settings),
        mime_type=upload.content_type or mimetypes.guess_type(target.name)[0],
        size_bytes=size,
        duration=duration,
        width=width,
        height=height,
        source="upload",
    )
    session.add(asset)
    project.revision += 1
    project.updated_at = utcnow()
    session.commit()
    session.refresh(asset)
    return asset


def generate_image_asset(
    session: Session,
    project: Project,
    prompt: str,
    model_id: str,
    settings,
) -> Asset:
    model = resolve_image_model(session, model_id, settings)
    asset_id = str(uuid.uuid4())
    target = (
        settings.projects_dir
        / project.id
        / "assets"
        / "generated"
        / f"{asset_id}.png"
    )
    result = model.generate_image(
        ImageRequest(
            prompt=prompt,
            output_path=target,
            width=project.width,
            height=project.height,
            ordinal=1,
        )
    )
    asset = Asset(
        id=asset_id,
        project_id=project.id,
        kind="image",
        name="AI 图片",
        url=_media_url(result.path, settings),
        mime_type="image/png",
        size_bytes=result.path.stat().st_size,
        width=project.width,
        height=project.height,
        source="generated",
        prompt=prompt,
    )
    session.add(asset)
    project.revision += 1
    project.updated_at = utcnow()
    session.commit()
    session.refresh(asset)
    return asset


def generate_speech_asset(
    session: Session,
    project: Project,
    text: str,
    model_id: str,
    settings,
) -> Asset:
    model = resolve_speech_model(session, model_id, settings)
    asset_id = str(uuid.uuid4())
    extension = ".wav" if model.__class__.__name__ == "MockSpeechModel" else ".mp3"
    target = (
        settings.projects_dir
        / project.id
        / "assets"
        / "generated"
        / f"{asset_id}{extension}"
    )
    result = model.synthesize(SpeechRequest(text=text, output_path=target))
    asset = Asset(
        id=asset_id,
        project_id=project.id,
        kind="audio",
        name="AI 旁白",
        url=_media_url(result.path, settings),
        mime_type="audio/wav" if extension == ".wav" else "audio/mpeg",
        size_bytes=result.path.stat().st_size,
        duration=result.duration,
        source="generated",
        prompt=text,
    )
    session.add(asset)
    project.revision += 1
    project.updated_at = utcnow()
    session.commit()
    session.refresh(asset)
    return asset


def probe_media(path: Path, kind: str) -> tuple[float | None, int | None, int | None]:
    if kind == "image":
        from PIL import Image

        with Image.open(path) as image:
            return None, image.width, image.height
    ffprobe = Path(sys.prefix) / "bin" / "ffprobe"
    result = subprocess.run(
        [
            str(ffprobe),
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=width,height",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    duration = float(payload.get("format", {}).get("duration", 0) or 0)
    stream = next(iter(payload.get("streams", [])), {})
    return duration or None, stream.get("width"), stream.get("height")
