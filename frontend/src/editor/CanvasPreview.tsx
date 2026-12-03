import { Pause, Play, SkipBack, SkipForward } from "lucide-react";
import { useEffect, useRef } from "react";

import { mediaUrl } from "../api";
import { useEditor } from "./EditorProvider";
import { formatDuration } from "../utils";

export function CanvasPreview() {
  const editor = useEditor();
  const project = editor.project;
  const videoRef = useRef<HTMLVideoElement>(null);
  if (!project) return null;

  const primary = project.clips
    .filter((clip) => clip.track === "primary")
    .sort((a, b) => a.start_time - b.start_time);
  const active =
    primary.find(
      (clip) =>
        editor.playhead >= clip.start_time &&
        editor.playhead < clip.start_time + clip.duration
    ) ?? primary[primary.length - 1] ?? null;
  const activeText = project.clips
    .filter(
      (clip) =>
        clip.track === "text" &&
        editor.playhead >= clip.start_time &&
        editor.playhead < clip.start_time + clip.duration
    )
    .sort((a, b) => a.start_time - b.start_time)
    .map((clip) => clip.text)
    .join("\n");

  useEffect(() => {
    const video = videoRef.current;
    if (!video || !active || active.kind !== "video") return;
    const desired = active.source_in + Math.max(0, editor.playhead - active.start_time);
    if (Math.abs(video.currentTime - desired) > 0.2) {
      video.currentTime = desired;
    }
  }, [active, editor.playhead]);

  const source = mediaUrl(active?.source_url ?? null);
  const aspectRatio =
    project.aspect_ratio === "16:9"
      ? "16 / 9"
      : project.aspect_ratio === "1:1"
        ? "1 / 1"
        : "9 / 16";

  return (
    <section className="canvas-panel" aria-label="画布预览">
      <div className="canvas-toolbar">
        <div>
          <span>画布</span>
          <strong>{project.title}</strong>
        </div>
        <span>{project.width} × {project.height}</span>
      </div>

      <div className="canvas-shell">
        <div className="canvas-frame" style={{ aspectRatio }}>
          {active && source ? (
            active.kind === "video" ? (
              <video
                ref={videoRef}
                src={source}
                width={project.width}
                height={project.height}
                muted
                playsInline
              />
            ) : (
              <img
                src={source}
                alt=""
                width={project.width}
                height={project.height}
              />
            )
          ) : (
            <div className="canvas-empty">
              <Play size={30} strokeWidth={1.3} />
              <span>把素材加入主视频轨</span>
            </div>
          )}
          {activeText ? <p className="canvas-text">{activeText}</p> : null}
        </div>
      </div>

      <div className="playback-bar">
        <button
          className="icon-button"
          type="button"
          title="回到开头"
          aria-label="回到开头"
          onClick={() => editor.setPlayhead(0)}
        >
          <SkipBack size={16} />
        </button>
        <button
          className="play-button"
          type="button"
          title={editor.playing ? "暂停" : "播放"}
          aria-label={editor.playing ? "暂停" : "播放"}
          onClick={() => editor.setPlaying(!editor.playing)}
        >
          {editor.playing ? <Pause size={17} /> : <Play size={17} />}
        </button>
        <button
          className="icon-button"
          type="button"
          title="跳到结尾"
          aria-label="跳到结尾"
          onClick={() => editor.setPlayhead(editor.totalDuration)}
        >
          <SkipForward size={16} />
        </button>
        <span className="timecode">
          {formatDuration(editor.playhead)} / {formatDuration(editor.totalDuration)}
        </span>
        <input
          className="playback-range"
          type="range"
          min={0}
          max={Math.max(0.1, editor.totalDuration)}
          step={0.05}
          value={Math.min(editor.playhead, editor.totalDuration)}
          aria-label="播放位置"
          onChange={(event) => editor.setPlayhead(Number(event.target.value))}
        />
      </div>
    </section>
  );
}
