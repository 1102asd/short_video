import { Film, Image as ImageIcon, Play } from "lucide-react";
import { useEffect, useState } from "react";

import { mediaUrl } from "../api";
import type { Project, Scene } from "../types";
import { formatDuration } from "../utils";

interface VideoStageProps {
  project: Project;
  scene: Scene | null;
}

export function VideoStage({ project, scene }: VideoStageProps) {
  const [mode, setMode] = useState<"final" | "storyboard">("final");

  useEffect(() => {
    setMode(project.export_url ? "final" : "storyboard");
  }, [project.id, project.export_url]);

  const poster = mediaUrl(scene?.image_url ?? null);
  const finalVideo = mediaUrl(project.export_url);

  return (
    <section className="video-stage-panel" aria-label="视频预览">
      <div className="stage-toolbar">
        <div>
          <span className="stage-kicker">竖屏预览</span>
          <strong>{project.title}</strong>
        </div>
        <div className="segmented" aria-label="预览模式">
          <button
            type="button"
            className={mode === "final" ? "is-active" : ""}
            disabled={!project.export_url}
            onClick={() => setMode("final")}
          >
            <Film size={14} />
            成片
          </button>
          <button
            type="button"
            className={mode === "storyboard" ? "is-active" : ""}
            onClick={() => setMode("storyboard")}
          >
            <ImageIcon size={14} />
            分镜
          </button>
        </div>
      </div>

      <div className="stage-shell">
        <div className="stage-frame">
          {mode === "final" && finalVideo ? (
            <video
              key={finalVideo}
              src={finalVideo}
              poster={poster}
              width={720}
              height={1280}
              controls
              playsInline
            />
          ) : poster ? (
            <img
              key={scene?.id}
              className={`stage-image transition-${scene?.transition ?? "push"}`}
              src={poster}
              alt={scene ? `镜头 ${scene.ordinal} 画面` : "故事画面"}
              width={720}
              height={1280}
            />
          ) : (
            <div className="stage-empty">
              <Play size={34} strokeWidth={1.3} />
              <span>生成故事后，画面会出现在这里</span>
            </div>
          )}

          {scene ? (
            <>
              <span className="scene-badge">
                {String(scene.ordinal).padStart(2, "0")} / {formatDuration(scene.duration)}
              </span>
              {mode === "storyboard" ? <p className="stage-caption">{scene.narration}</p> : null}
            </>
          ) : null}
        </div>
      </div>
    </section>
  );
}
