from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from sqlalchemy.orm import Session

from app.adapters.base import ModelRequestError
from app.models import Job, Project, utcnow
from app.services.jobs import enqueue_job
from app.services.media import _media_url, write_srt


def start_render(app, project_id: str) -> Job:
    settings = app.state.settings
    return enqueue_job(
        app,
        project_id,
        "render",
        lambda session, project, job: render_project(
            session, project, job, settings
        ),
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

    project_dir = settings.projects_dir / project.id
    export_dir = project_dir / "export"
    clips_dir = project_dir / "render" / "clips"
    padded_dir = project_dir / "render" / "audio"
    for directory in (export_dir, clips_dir, padded_dir):
        directory.mkdir(parents=True, exist_ok=True)

    subtitle_path = project_dir / "captions" / "captions.srt"
    if not subtitle_path.exists():
        write_srt(scenes, subtitle_path)

    video_files: list[Path] = []
    audio_files: list[Path] = []
    total = len(scenes)
    for index, scene in enumerate(scenes, start=1):
        effective = max(scene.duration, (scene.audio_duration or 0) + 0.4)
        image_path = _storage_path(settings, scene.image_url)
        audio_path = _storage_path(settings, scene.audio_url)
        clip_path = clips_dir / f"scene-{scene.ordinal:02d}.mp4"
        padded_path = padded_dir / f"scene-{scene.ordinal:02d}.wav"
        job.progress = max(5, int((index - 1) / total * 80))
        job.message = f"正在合成镜头 {index}/{total}"
        session.commit()

        zoom_step = 0.0010 if scene.transition == "push" else 0.0006
        frame_count = max(1, round(effective * settings.render_fps))
        filters = (
            f"scale={settings.render_width * 1.12:.0f}:{settings.render_height * 1.12:.0f}"
            ":force_original_aspect_ratio=increase,"
            f"crop={settings.render_width}:{settings.render_height},"
            "zoompan="
            f"z='min(zoom+{zoom_step},1.1)':"
            "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d=1:s={settings.render_width}x{settings.render_height}:fps={settings.render_fps}"
        )
        _run_ffmpeg(
            [
                "-y",
                "-loop",
                "1",
                "-i",
                str(image_path),
                "-vf",
                filters,
                "-t",
                f"{effective:.3f}",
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
                str(clip_path),
            ]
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
                str(padded_path),
            ]
        )
        video_files.append(clip_path)
        audio_files.append(padded_path)

    video_list = project_dir / "render" / "videos.txt"
    audio_list = project_dir / "render" / "audios.txt"
    _write_concat(video_list, video_files)
    _write_concat(audio_list, audio_files)

    output = export_dir / "final.mp4"
    font_size = max(22, round(settings.render_width / 14))
    subtitle_filter = (
        f"subtitles=filename='{_escape_filter_path(subtitle_path)}':"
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
            str(video_list),
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(audio_list),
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
            str(output),
        ]
    )
    project.export_url = _media_url(output, settings)
    project.subtitle_url = _media_url(subtitle_path, settings)
    project.status = "rendered"
    project.updated_at = utcnow()
    job.progress = 95
    job.message = "成片已导出"
    return output


def _storage_path(settings, url: str) -> Path:
    if not url.startswith("/media/"):
        raise ModelRequestError(f"无效的媒体地址：{url}")
    relative = url.removeprefix("/media/")
    return settings.storage_dir / relative


def _write_concat(path: Path, files: list[Path]) -> None:
    path.write_text(
        "\n".join(f"file '{file.resolve().as_posix()}'" for file in files) + "\n",
        encoding="utf-8",
    )


def _escape_filter_path(path: Path) -> str:
    return path.resolve().as_posix().replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def _run_ffmpeg(arguments: list[str]) -> None:
    binary = Path(sys.prefix) / "bin" / "ffmpeg"
    result = subprocess.run(
        [str(binary), *arguments],
        capture_output=True,
        text=True,
        timeout=180,
    )
    if result.returncode != 0:
        tail = result.stderr.strip().splitlines()[-8:]
        raise ModelRequestError("FFmpeg 渲染失败：" + " | ".join(tail))
