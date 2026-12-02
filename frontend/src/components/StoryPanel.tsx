import { Check, Circle, Loader2, Save, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";

import type { Project } from "../types";

interface StoryPanelProps {
  project: Project;
  busy: boolean;
  onSave: (settings: {
    title: string;
    premise: string;
    genre: string;
    tone: string;
    target_duration: number;
  }) => Promise<void>;
  onGenerateStory: () => void;
}

const GENRES = ["悬疑", "民间故事", "历史", "情感", "奇幻", "都市"];

export function StoryPanel({
  project,
  busy,
  onSave,
  onGenerateStory
}: StoryPanelProps) {
  const [title, setTitle] = useState(project.title);
  const [premise, setPremise] = useState(project.premise);
  const [genre, setGenre] = useState(project.genre);
  const [tone, setTone] = useState(project.tone);
  const [duration, setDuration] = useState(project.target_duration);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setTitle(project.title);
    setPremise(project.premise);
    setGenre(project.genre);
    setTone(project.tone);
    setDuration(project.target_duration);
  }, [project.id, project.revision]);

  const dirty =
    title !== project.title ||
    premise !== project.premise ||
    genre !== project.genre ||
    tone !== project.tone ||
    duration !== project.target_duration;

  async function handleSave() {
    setSaving(true);
    try {
      await onSave({
        title: title.trim(),
        premise: premise.trim(),
        genre,
        tone: tone.trim(),
        target_duration: duration
      });
    } finally {
      setSaving(false);
    }
  }

  const hasScenes = project.scenes.length > 0;
  const hasImages = hasScenes && project.scenes.every((scene) => scene.image_url);
  const hasSpeech = Boolean(project.subtitle_url);
  const hasExport = Boolean(project.export_url);
  const steps = [
    { label: "故事分镜", done: hasScenes },
    { label: "画面素材", done: hasImages },
    { label: "旁白字幕", done: hasSpeech },
    { label: "竖屏成片", done: hasExport }
  ];

  return (
    <aside className="side-panel story-panel" aria-label="故事设置">
      <div className="panel-heading">
        <div>
          <h2>故事</h2>
          <p>把一句话长成一条可以发布的故事。</p>
        </div>
      </div>

      <div className="field-group">
        <label htmlFor="story-title">标题</label>
        <input
          id="story-title"
          name="title"
          autoComplete="off"
          value={title}
          maxLength={160}
          onChange={(event) => setTitle(event.target.value)}
        />
      </div>

      <div className="field-group">
        <label htmlFor="story-premise">故事方向</label>
        <textarea
          id="story-premise"
          name="premise"
          autoComplete="off"
          rows={5}
          value={premise}
          onChange={(event) => setPremise(event.target.value)}
        />
      </div>

      <div className="field-row">
        <div className="field-group">
          <label htmlFor="story-genre">类型</label>
          <select
            id="story-genre"
            name="genre"
            value={genre}
            onChange={(event) => setGenre(event.target.value)}
          >
            {GENRES.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </div>
        <div className="field-group">
          <label htmlFor="story-tone">语气</label>
          <input
            id="story-tone"
            name="tone"
            autoComplete="off"
            value={tone}
            onChange={(event) => setTone(event.target.value)}
          />
        </div>
      </div>

      <div className="field-group duration-field">
        <div className="field-label-line">
          <label htmlFor="story-duration">目标时长</label>
          <strong>{duration} 秒</strong>
        </div>
        <input
          id="story-duration"
          name="target_duration"
          type="range"
          min={30}
          max={300}
          step={15}
          value={duration}
          onChange={(event) => setDuration(Number(event.target.value))}
        />
      </div>

      <div className="story-actions">
        <button
          className="button button-quiet"
          type="button"
          disabled={!dirty || saving || busy}
          onClick={handleSave}
        >
          <Save size={15} />
          保存设定
        </button>
        <button
          className="button button-primary"
          type="button"
          disabled={busy || !premise.trim()}
          onClick={onGenerateStory}
        >
          <Sparkles size={15} />
          {hasScenes ? "重写故事" : "生成故事"}
        </button>
      </div>

      <div className="story-steps">
        <h3>制作进度</h3>
        <ol>
          {steps.map((step, index) => (
            <li key={step.label} className={step.done ? "is-done" : ""}>
              <span className="step-icon" aria-hidden="true">
                {step.done ? <Check size={14} /> : <Circle size={10} />}
              </span>
              <span>{step.label}</span>
              {!step.done && index === steps.findIndex((item) => !item.done) && busy ? (
                <Loader2 className="spin" size={14} aria-label="处理中" />
              ) : null}
            </li>
          ))}
        </ol>
      </div>
    </aside>
  );
}
