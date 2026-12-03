from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from sqlalchemy.orm import Session

from app.adapters.base import ModelRequestError
from app.models import Job, Project, TimelineClip, utcnow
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
    if project.clips:
        return _render_timeline_project(session, project, job, settings)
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


def _render_timeline_project(
    session: Session,
    project: Project,
    job: Job,
    settings,
) -> Path:
    clips = list(project.clips)
    if any(clip.track == "overlay" for clip in clips):
        raise ModelRequestError("首版暂不支持叠加轨渲染")
    primary = sorted(
        [clip for clip in clips if clip.track == "primary"],
        key=lambda item: item.start_time,
    )
    if not primary:
        raise ModelRequestError("主视频轨还没有片段")
    audio_clips = sorted(
        [clip for clip in clips if clip.track == "audio"],
        key=lambda item: item.start_time,
    )
    text_clips = sorted(
        [clip for clip in clips if clip.track == "text"],
        key=lambda item: item.start_time,
    )
    total_duration = max(
        [
            clip.start_time + clip.duration
            for clip in primary + audio_clips + text_clips
        ]
        or [0]
    )
    if total_duration <= 0:
        raise ModelRequestError("时间轴没有有效时长")

    job_work = settings.work_dir / "render" / project.id / job.id
    segments_dir = job_work / "segments"
    segments_dir.mkdir(parents=True, exist_ok=True)
    segment_names: list[str] = []
    cursor = 0.0

    for index, clip in enumerate(primary, start=1):
        if clip.start_time > cursor + 0.02:
            gap_name = f"segments/gap-{index:02d}.mp4"
            _render_black_segment(
                job_work, gap_name, settings, clip.start_time - cursor
            )
            segment_names.append(gap_name)
            cursor = clip.start_time
        job.progress = max(5, int(index / len(primary) * 70))
        job.message = f"正在合成视频轨 {index}/{len(primary)}"
        session.commit()
        segment_name = f"segments/video-{index:02d}.mp4"
        source = _storage_path(settings, clip.source_url or "")
        filters = (
            f"scale={settings.render_width}:{settings.render_height}:"
            "force_original_aspect_ratio=increase,"
            f"crop={settings.render_width}:{settings.render_height},"
            "setsar=1"
        )
        if clip.transition == "fade":
            filters += (
                ",fade=t=in:st=0:d=0.25,"
                f"fade=t=out:st={max(0.05, clip.duration - 0.25):.3f}:d=0.25"
            )
        if clip.kind == "video":
            arguments = [
                "-y",
                "-ss",
                f"{clip.source_in:.3f}",
                "-i",
                str(source),
                "-t",
                f"{clip.duration:.3f}",
                "-vf",
                filters,
                "-an",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-pix_fmt",
                "yuv420p",
                segment_name,
            ]
        else:
            frame_count = max(1, round(clip.duration * settings.render_fps))
            arguments = [
                "-y",
                "-loop",
                "1",
                "-i",
                str(source),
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
                segment_name,
            ]
        _run_ffmpeg(arguments, cwd=job_work)
        segment_names.append(segment_name)
        cursor = clip.start_time + clip.duration

    if total_duration > cursor + 0.02:
        gap_name = "segments/tail.mp4"
        _render_black_segment(job_work, gap_name, settings, total_duration - cursor)
        segment_names.append(gap_name)

    _write_concat(job_work / "segments.txt", segment_names)
    audio_path = job_work / "mix.wav"
    _render_timeline_audio(job_work, audio_path, audio_clips, settings, total_duration)
    subtitle_path = job_work / "captions.ass"
    has_subtitles = bool(text_clips)
    if has_subtitles:
        _write_ass(text_clips, subtitle_path, settings)

    output_name = "final.mp4"
    arguments = [
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        "segments.txt",
        "-i",
        str(audio_path),
    ]
    if has_subtitles:
        arguments.extend(["-vf", "subtitles=filename='captions.ass'"])
    arguments.extend(
        [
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
            output_name,
        ]
    )
    _run_ffmpeg(arguments, cwd=job_work)
    ensure_current_revision(session, project, job)

    published_dir = settings.projects_dir / project.id / "export" / job.id
    published_dir.mkdir(parents=True, exist_ok=True)
    output = published_dir / "final.mp4"
    os.replace(job_work / output_name, output)
    project.export_url = _media_url(output, settings)
    if has_subtitles:
        shutil.copy2(subtitle_path, published_dir / "captions.ass")
        project.subtitle_url = _media_url(published_dir / "captions.ass", settings)
    else:
        project.subtitle_url = None
    project.status = "rendered"
    project.revision += 1
    project.updated_at = utcnow()
    job.progress = 95
    job.message = "成片已导出"
    return output


def _render_black_segment(
    work_dir: Path,
    name: str,
    settings,
    duration: float,
) -> None:
    if duration <= 0.02:
        return
    _run_ffmpeg(
        [
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c=black:s={settings.render_width}x{settings.render_height}:"
            f"r={settings.render_fps}:d={duration:.3f}",
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            name,
        ],
        cwd=work_dir,
    )


def _render_timeline_audio(
    work_dir: Path,
    output: Path,
    clips: list[TimelineClip],
    settings,
    total_duration: float,
) -> None:
    if not clips:
        _run_ffmpeg(
            [
                "-y",
                "-f",
                "lavfi",
                "-i",
                "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-t",
                f"{total_duration:.3f}",
                "-c:a",
                "pcm_s16le",
                str(output.name),
            ],
            cwd=work_dir,
        )
        return
    arguments: list[str] = ["-y"]
    filters: list[str] = []
    labels: list[str] = []
    for index, clip in enumerate(clips):
        source = _storage_path(settings, clip.source_url or "")
        arguments.extend(
            [
                "-ss",
                f"{clip.source_in:.3f}",
                "-t",
                f"{clip.duration:.3f}",
                "-i",
                str(source),
            ]
        )
        delay = round(clip.start_time * 1000)
        filters.append(
            f"[{index}:a]volume={clip.volume:.2f},"
            f"adelay={delay}|{delay}[a{index}]"
        )
        labels.append(f"[a{index}]")
    filters.append(
        "".join(labels)
        + f"amix=inputs={len(labels)}:duration=longest:normalize=0,"
        f"apad=whole_dur={total_duration:.3f}[aout]"
    )
    arguments.extend(
        [
            "-filter_complex",
            ";".join(filters),
            "-map",
            "[aout]",
            "-t",
            f"{total_duration:.3f}",
            "-c:a",
            "pcm_s16le",
            str(output.name),
        ]
    )
    _run_ffmpeg(arguments, cwd=work_dir)


def _write_ass(clips: list[TimelineClip], path: Path, settings) -> None:
    font_size = max(22, round(settings.render_width / 14))
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {settings.render_width}
PlayResY: {settings.render_height}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Italic, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Noto Sans CJK SC,{font_size},&H00FFFFFF,&H00101820,&H00000000,0,0,3,2,0,2,48,48,48,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines: list[str] = []
    for clip in clips:
        text = clip.text.replace("{", "\\{").replace("}", "\\}").replace("\n", "\\N")
        lines.append(
            f"Dialogue: 0,{_ass_time(clip.start_time)},"
            f"{_ass_time(clip.start_time + clip.duration)},Default,,0,0,0,,{text}"
        )
    path.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")


def _ass_time(seconds: float) -> str:
    centiseconds = int(round(seconds * 100))
    hours, remainder = divmod(centiseconds, 360000)
    minutes, remainder = divmod(remainder, 6000)
    secs, centis = divmod(remainder, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{centis:02d}"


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
