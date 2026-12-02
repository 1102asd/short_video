import { Image as ImageIcon } from "lucide-react";

import { mediaUrl } from "../api";
import type { Scene } from "../types";
import { formatDuration } from "../utils";

interface SceneStripProps {
  scenes: Scene[];
  selectedSceneId: string | null;
  onSelectScene: (sceneId: string) => void;
}

export function SceneStrip({
  scenes,
  selectedSceneId,
  onSelectScene
}: SceneStripProps) {
  return (
    <section className="scene-strip" aria-label="镜头列表">
      <div className="scene-strip-heading">
        <h2>镜头</h2>
        <span>{scenes.length} 个分镜</span>
      </div>
      <div className="scene-track">
        {scenes.map((scene) => {
          const image = mediaUrl(scene.image_url);
          const active = scene.id === selectedSceneId;
          return (
            <button
              key={scene.id}
              type="button"
              className={`scene-thumb ${active ? "is-active" : ""}`}
              aria-pressed={active}
              aria-label={`镜头 ${scene.ordinal}`}
              onClick={() => onSelectScene(scene.id)}
            >
              <span className="thumb-image">
                {image ? (
                  <img src={image} alt="" width={160} height={100} loading="lazy" />
                ) : (
                  <ImageIcon size={18} strokeWidth={1.4} />
                )}
              </span>
              <span className="thumb-meta">
                <strong>{String(scene.ordinal).padStart(2, "0")}</strong>
                <span>{formatDuration(scene.duration)}</span>
              </span>
            </button>
          );
        })}
        {scenes.length === 0 ? (
          <div className="scene-strip-empty">生成故事后会得到 8 到 12 个镜头</div>
        ) : null}
      </div>
    </section>
  );
}
