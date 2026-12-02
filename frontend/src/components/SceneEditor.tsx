import {
  AudioLines,
  Image as ImageIcon,
  Minus,
  MoveRight,
  Plus,
  Save,
  Sparkles
} from "lucide-react";
import { useEffect, useState } from "react";

import { mediaUrl } from "../api";
import type { Scene } from "../types";

interface SceneEditorProps {
  scene: Scene | null;
  busy: boolean;
  onSave: (
    sceneId: string,
    patch: {
      narration?: string;
      image_prompt?: string;
      duration?: number;
      transition?: string;
    }
  ) => Promise<void>;
  onRegenerateImages: (sceneId: string) => void;
}

const TRANSITIONS = [
  { id: "push", label: "推近" },
  { id: "fade", label: "淡入" },
  { id: "slide", label: "横移" }
];

const SCENE_STATUS_LABELS: Record<string, string> = {
  pending: "等待生成",
  generating: "生成中",
  ready: "已生成",
  failed: "生成失败"
};

export function SceneEditor({
  scene,
  busy,
  onSave,
  onRegenerateImages
}: SceneEditorProps) {
  const [narration, setNarration] = useState(scene?.narration ?? "");
  const [prompt, setPrompt] = useState(scene?.image_prompt ?? "");
  const [duration, setDuration] = useState(scene?.duration ?? 6);
  const [transition, setTransition] = useState(scene?.transition ?? "push");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setNarration(scene?.narration ?? "");
    setPrompt(scene?.image_prompt ?? "");
    setDuration(scene?.duration ?? 6);
    setTransition(scene?.transition ?? "push");
  }, [scene?.id, scene?.narration, scene?.image_prompt, scene?.duration, scene?.transition]);

  if (!scene) {
    return (
      <section className="side-panel scene-editor" aria-label="镜头编辑">
        <div className="editor-empty">
          <ImageIcon size={28} strokeWidth={1.2} />
          <p>先生成故事，再选择镜头修改旁白和画面。</p>
        </div>
      </section>
    );
  }

  const dirty =
    narration !== scene.narration ||
    prompt !== scene.image_prompt ||
    duration !== scene.duration ||
    transition !== scene.transition;
  const audio = mediaUrl(scene.audio_url);
  const sceneId = scene.id;
  const sceneSnapshot = scene;

  async function handleSave() {
    setSaving(true);
    const patch: {
      narration?: string;
      image_prompt?: string;
      duration?: number;
      transition?: string;
    } = {};
    if (narration.trim() !== sceneSnapshot.narration) patch.narration = narration.trim();
    if (prompt.trim() !== sceneSnapshot.image_prompt) patch.image_prompt = prompt.trim();
    if (duration !== sceneSnapshot.duration) patch.duration = duration;
    if (transition !== sceneSnapshot.transition) patch.transition = transition;
    try {
      await onSave(sceneId, patch);
    } finally {
      setSaving(false);
    }
  }

  function adjustDuration(delta: number) {
    setDuration((current) => Math.max(2, Math.min(30, current + delta)));
  }

  return (
    <section className="side-panel scene-editor" aria-label="镜头编辑">
      <div className="panel-heading">
        <div>
          <h2>镜头 {String(scene.ordinal).padStart(2, "0")}</h2>
          <p>{scene.status === "ready" ? "素材已生成" : "等待生成素材"}</p>
        </div>
        <span className={`scene-state scene-state-${scene.status}`}>
          {SCENE_STATUS_LABELS[scene.status] ?? "处理中"}
        </span>
      </div>

      <div className="field-group grow-field">
        <label htmlFor="scene-narration">旁白</label>
        <textarea
          id="scene-narration"
          name="narration"
          autoComplete="off"
          rows={5}
          value={narration}
          onChange={(event) => setNarration(event.target.value)}
        />
      </div>

      <div className="field-group grow-field">
        <label htmlFor="scene-prompt">画面提示词</label>
        <textarea
          id="scene-prompt"
          name="image_prompt"
          autoComplete="off"
          rows={7}
          value={prompt}
          onChange={(event) => setPrompt(event.target.value)}
        />
      </div>

      <div className="scene-control-row">
        <div className="field-group compact-field">
          <span className="control-label">镜头时长</span>
          <div className="stepper">
            <button
              type="button"
              title="减少一秒"
              aria-label="减少一秒"
              onClick={() => adjustDuration(-1)}
            >
              <Minus size={14} />
            </button>
            <strong>{duration.toFixed(1)}s</strong>
            <button
              type="button"
              title="增加一秒"
              aria-label="增加一秒"
              onClick={() => adjustDuration(1)}
            >
              <Plus size={14} />
            </button>
          </div>
        </div>

        <div className="field-group compact-field">
          <span className="control-label">镜头运动</span>
          <div className="segmented">
            {TRANSITIONS.map((item) => (
              <button
                key={item.id}
                type="button"
                className={transition === item.id ? "is-active" : ""}
                onClick={() => setTransition(item.id)}
              >
                <MoveRight size={13} />
                {item.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {audio ? (
        <div className="audio-preview">
          <div>
            <AudioLines size={16} />
            <span>{scene.audio_duration ? `${scene.audio_duration.toFixed(1)} 秒旁白` : "旁白音轨"}</span>
          </div>
          <audio src={audio} controls preload="none" />
        </div>
      ) : null}

      <div className="editor-actions">
        <button
          className="button button-quiet"
          type="button"
          disabled={busy}
          onClick={() => onRegenerateImages(sceneId)}
        >
          <Sparkles size={15} />
          重生成画面
        </button>
        <button
          className="button button-primary"
          type="button"
          disabled={!dirty || saving || busy}
          onClick={handleSave}
        >
          <Save size={15} />
          保存镜头
        </button>
      </div>
    </section>
  );
}
