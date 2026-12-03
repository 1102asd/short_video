import {
  Copy,
  Save,
  Scissors,
  Trash2
} from "lucide-react";
import { useEffect, useState } from "react";

import { useEditor } from "./EditorProvider";

const RATIO_PRESETS: Record<string, [number, number]> = {
  "9:16": [720, 1280],
  "16:9": [1280, 720],
  "1:1": [1080, 1080]
};

export function InspectorPanel() {
  const editor = useEditor();
  const clip = editor.selectedClip;
  const project = editor.project;
  const [tab, setTab] = useState<"clip" | "project">("clip");
  const [name, setName] = useState(clip?.name ?? "");
  const [start, setStart] = useState(clip?.start_time ?? 0);
  const [duration, setDuration] = useState(clip?.duration ?? 5);
  const [sourceIn, setSourceIn] = useState(clip?.source_in ?? 0);
  const [text, setText] = useState(clip?.text ?? "");
  const [volume, setVolume] = useState(clip?.volume ?? 1);
  const [transition, setTransition] = useState(clip?.transition ?? "fade");
  const [title, setTitle] = useState(project?.title ?? "");
  const [brief, setBrief] = useState(project?.premise ?? "");
  const [ratio, setRatio] = useState(project?.aspect_ratio ?? "9:16");

  useEffect(() => {
    setName(clip?.name ?? "");
    setStart(clip?.start_time ?? 0);
    setDuration(clip?.duration ?? 5);
    setSourceIn(clip?.source_in ?? 0);
    setText(clip?.text ?? "");
    setVolume(clip?.volume ?? 1);
    setTransition(clip?.transition ?? "fade");
  }, [clip?.id, clip?.name, clip?.start_time, clip?.duration, clip?.source_in, clip?.text, clip?.volume, clip?.transition]);

  useEffect(() => {
    setTitle(project?.title ?? "");
    setBrief(project?.premise ?? "");
    setRatio(project?.aspect_ratio ?? "9:16");
  }, [project?.id, project?.title, project?.premise, project?.aspect_ratio]);

  if (!project) return null;

  async function saveClip() {
    if (!clip) return;
    const patch: Record<string, unknown> = {};
    if (name !== clip.name) patch.name = name;
    if (start !== clip.start_time) patch.start_time = start;
    if (duration !== clip.duration) patch.duration = duration;
    if (sourceIn !== clip.source_in) patch.source_in = sourceIn;
    if (text !== clip.text) patch.text = text;
    if (volume !== clip.volume) patch.volume = volume;
    if (transition !== clip.transition) patch.transition = transition;
    await editor.updateClip(clip.id, patch);
  }

  async function saveProject() {
    const [width, height] = RATIO_PRESETS[ratio] ?? RATIO_PRESETS["9:16"];
    await editor.saveProject({
      title: title.trim(),
      premise: brief.trim(),
      aspect_ratio: ratio,
      width,
      height
    });
  }

  return (
    <aside className="editor-right">
      <div className="inspector-tabs">
        <button
          type="button"
          className={tab === "clip" ? "is-active" : ""}
          onClick={() => setTab("clip")}
        >
          片段
        </button>
        <button
          type="button"
          className={tab === "project" ? "is-active" : ""}
          onClick={() => setTab("project")}
        >
          项目
        </button>
      </div>

      {tab === "project" ? (
        <div className="inspector-body">
          <div className="field-group">
            <label htmlFor="editor-project-title">项目名称</label>
            <input
              id="editor-project-title"
              value={title}
              onChange={(event) => setTitle(event.target.value)}
            />
          </div>
          <div className="field-group">
            <label htmlFor="editor-project-brief">创作说明</label>
            <textarea
              id="editor-project-brief"
              rows={5}
              value={brief}
              onChange={(event) => setBrief(event.target.value)}
            />
          </div>
          <div className="field-group">
            <label htmlFor="editor-ratio">画布比例</label>
            <select
              id="editor-ratio"
              value={ratio}
              onChange={(event) => setRatio(event.target.value)}
            >
              <option value="9:16">9:16 竖屏</option>
              <option value="16:9">16:9 横屏</option>
              <option value="1:1">1:1 方形</option>
            </select>
          </div>
          <button
            className="button button-primary inspector-save"
            type="button"
            disabled={editor.busy}
            onClick={() => void saveProject()}
          >
            <Save size={15} />
            保存项目
          </button>
        </div>
      ) : !clip ? (
        <div className="inspector-empty">选择时间轴片段后编辑属性</div>
      ) : (
        <div className="inspector-body">
          <div className="inspector-clip-title">
            <strong>{clip.track === "text" ? "文字片段" : clip.kind}</strong>
            <span>{clip.track}</span>
          </div>
          <div className="field-group">
            <label htmlFor="clip-name">名称</label>
            <input
              id="clip-name"
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
          </div>

          {clip.track === "text" ? (
            <div className="field-group">
              <label htmlFor="clip-text">文字</label>
              <textarea
                id="clip-text"
                rows={5}
                value={text}
                onChange={(event) => setText(event.target.value)}
              />
            </div>
          ) : null}

          <div className="inspector-grid">
            <NumberField
              label="开始"
              value={start}
              step={0.1}
              onChange={setStart}
            />
            <NumberField
              label="时长"
              value={duration}
              step={0.1}
              onChange={(value) => setDuration(Math.max(0.2, value))}
            />
          </div>

          {clip.kind === "video" || clip.kind === "audio" ? (
            <NumberField
              label="素材入点"
              value={sourceIn}
              step={0.1}
              onChange={setSourceIn}
            />
          ) : null}

          {clip.kind === "audio" ? (
            <div className="field-group">
              <div className="field-label-line">
                <label htmlFor="clip-volume">音量</label>
                <strong>{Math.round(volume * 100)}%</strong>
              </div>
              <input
                id="clip-volume"
                type="range"
                min={0}
                max={2}
                step={0.05}
                value={volume}
                onChange={(event) => setVolume(Number(event.target.value))}
              />
            </div>
          ) : null}

          {clip.track === "primary" ? (
            <div className="field-group">
              <label htmlFor="clip-transition">转场</label>
              <select
                id="clip-transition"
                value={transition}
                onChange={(event) => setTransition(event.target.value)}
              >
                <option value="fade">淡入淡出</option>
                <option value="none">无</option>
              </select>
            </div>
          ) : null}

          <button
            className="button button-primary inspector-save"
            type="button"
            disabled={editor.busy}
            onClick={() => void saveClip()}
          >
            <Save size={15} />
            保存片段
          </button>

          <div className="inspector-actions">
            <button
              className="button button-quiet"
              type="button"
              disabled={editor.busy}
              onClick={() =>
                void editor.splitClip(clip.id, editor.playhead - clip.start_time)
              }
            >
              <Scissors size={15} />
              分割
            </button>
            <button
              className="button button-quiet"
              type="button"
              disabled={editor.busy}
              onClick={() => void editor.duplicateClip(clip.id)}
            >
              <Copy size={15} />
              复制
            </button>
            <button
              className="button button-danger"
              type="button"
              disabled={editor.busy}
              onClick={() => void editor.deleteClip(clip.id)}
            >
              <Trash2 size={15} />
              删除
            </button>
          </div>
        </div>
      )}
    </aside>
  );
}

function NumberField({
  label,
  value,
  step,
  onChange
}: {
  label: string;
  value: number;
  step: number;
  onChange: (value: number) => void;
}) {
  return (
    <div className="field-group">
      <label>{label}</label>
      <input
        type="number"
        min={0}
        step={step}
        value={Number(value.toFixed(2))}
        onChange={(event) => onChange(Number(event.target.value))}
      />
    </div>
  );
}
