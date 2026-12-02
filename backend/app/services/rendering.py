from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from sqlalchemy.orm import Session

from app.adapters.base import ModelRequestError
from app.models import Job, Project, utcnow
from app.services.jobs import enqueue_job, ensure_current_revision
from app.services.media import _media_url, write_srt


def start_render(app, project_id: str) -> Job:
    settings = app.state.settings
    return enqueue_job(
        app,
        project_id,
        "render",
        lambda session, project, job: render_project(session, project, job, settings),
    )


def render_project(session: Session, project: Project, job: Job, settings) -> Path:
    scenes = list(project.scenes)
    if not scenes:
        raise ModelRequestError("项目还没有镜头")
    missing_images = [scene.ordinal for scene in scenes if not scene.image_url]
    if missing_images:
        raise ModelRequestError(f"镜头 {missing_images} 还没有画面")
    missing_audio = [scene.ordinal for scene in scenes if not scene.audio_url]
    if missing_audio:
        raise ModelRequestError(f"镜头 {missing_audio} 还没有旁白")

    job_work = settings.work_dir / "render" / project.id / job.id
    clips_dir = job_work / "clips"
    padded_dir = job_work / "audio"
    clips_dir.mkdir(parents=True, exist_ok=True)
    padded_dir.mkdir(parents=True, exist_ok=True)
    subtitle_path = job_work / "captions.srt"
    write_srt(scenes, subtitle_path)

    clip_names: list[str] = []
    audio_names: list[str] = []
    total = len(scenes)
    for index, scene in enumerate(scenes, start=1):
        effective = max(scene.duration, (scene.audio_duration or 0) + 0.4)
        image_path = _storage_path(settings, scene.image_url)
        audio_path = _storage_path(settings, scene.audio_url)
        clip_name = f"clips/scene-{scene.ordinal:02d}.mp4"
        padded_name = f"audio/scene-{scene.ordinal:02d}.wav"
        job.progress = max(5, int((index - 1) / total * 80))
        job.message = f"正在合成镜头 {index}/{total}"
        session.commit()

        frame_count = max(1, round(effective * settings.render_fps))
        filters = _scene_filters(settings, scene.transition, frame_count, effective)
        _run_ffmpeg(
            [
                "-y",
                "-loop",
                "1",
                "-i",
                str(image_path),
                "-vf",
                filters,
                "-frames:v",
                str(frame_count),
                "-r",
                str(settings.render_fps),
                "-an",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-pix_fmt",
                "yuv420p",
                clip_name,
            ],
            cwd=job_work,
        )
        _run_ffmpeg(
            [
                "-y",
                "-i",
                str(audio_path),
                "-af",
                f"apad=whole_dur={effective:.3f}",
                "-t",
                f"{effective:.3f}",
                "-ar",
                "44100",
                "-ac",
                "2",
                "-c:a",
                "pcm_s16le",
                padded_name,
            ],
            cwd=job_work,
        )
        clip_names.append(clip_name)
        audio_names.append(padded_name)

    _write_concat(job_work / "videos.txt", clip_names)
    _write_concat(job_work / "audios.txt", audio_names)

    font_size = max(22, round(settings.render_width / 14))
    subtitle_filter = (
        "subtitles=filename='captions.srt':"
        "force_style='FontName=Noto Sans CJK SC,"
        f"FontSize={font_size},PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H00101820,BorderStyle=3,Outline=2,Shadow=0,MarginV=48'"
    )
    _run_ffmpeg(
        [
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            "videos.txt",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            "audios.txt",
            "-vf",
            subtitle_filter,
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "22",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-shortest",
            "-movflags",
            "+faststart",
            "final.mp4",
        ],
        cwd=job_work,
    )

    ensure_current_revision(session, project, job)
    published_dir = settings.projects_dir / project.id / "export" / job.id
    published_dir.mkdir(parents=True, exist_ok=True)
    output = published_dir / "final.mp4"
    os.replace(job_work / "final.mp4", output)
    shutil.copy2(subtitle_path, published_dir / "captions.srt")
    project.export_url = _media_url(output, settings)
    project.subtitle_url = _media_url(published_dir / "captions.srt", settings)
    project.status = "rendered"
    project.revision += 1
    project.updated_at = utcnow()
    job.progress = 95
    job.message = "成片已导出"
    return output


def _scene_filters(settings, transition: str, frame_count: int, duration: float) -> str:
    scale = (
        f"scale={settings.render_width * 1.16:.0f}:{settings.render_height * 1.16:.0f}"
        ":force_original_aspect_ratio=increase,"
    )
    if transition == "fade":
        fade_out = max(0.05, duration - 0.35)
        return (
            f"{scale}crop={settings.render_width}:{settings.render_height},"
            "fade=t=in:st=0:d=0.35,"
            f"fade=t=out:st={fade_out:.3f}:d=0.35"
        )
    if transition == "slide":
        return (
            f"{scale}"
            f"crop={settings.render_width}:{settings.render_height}:"
            f"x='(iw-ow)*n/{max(1, frame_count - 1)}':y='(ih-oh)/2'"
        )
    return (
        f"{scale}"
        f"crop={settings.render_width}:{settings.render_height},"
        "zoompan="
        f"z='min(1+0.08*on/{max(1, frame_count - 1)},1.08)':"
        "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d=1:s={settings.render_width}x{settings.render_height}:fps={settings.render_fps}"
    )


def _storage_path(settings, url: str) -> Path:
    if not url.startswith("/media/"):
        raise ModelRequestError(f"无效的媒体地址：{url}")
    relative = url.removeprefix("/media/")
    path = (settings.media_dir / relative).resolve()
    try:
        path.relative_to(settings.media_dir.resolve())
    except ValueError as exc:
        raise ModelRequestError("媒体路径越界") from exc
    return path


def _write_concat(path: Path, files: list[str]) -> None:
    path.write_text("\n".join(f"file '{file}'" for file in files) + "\n", encoding="utf-8")


def _run_ffmpeg(arguments: list[str], cwd: Path | None = None) -> None:
    binary = Path(sys.prefix) / "bin" / "ffmpeg"
    try:
        result = subprocess.run(
            [str(binary), *arguments],
            capture_output=True,
            text=True,
            timeout=180,
            cwd=cwd,
        )
    except subprocess.TimeoutExpired as exc:
        raise ModelRequestError("FFmpeg 渲染超时") from exc
    if result.returncode != 0:
        tail = result.stderr.strip().splitlines()[-8:]
        raise ModelRequestError("FFmpeg 渲染失败：" + " | ".join(tail))
