import {
  AudioLines,
  Film,
  Image as ImageIcon,
  Plus,
  Sparkles,
  Upload
} from "lucide-react";
import { useRef, useState } from "react";

import { mediaUrl } from "../api";
import { useEditor } from "./EditorProvider";
import { ResearchPanel } from "./ResearchPanel";
import type { Asset } from "../types";

export function AssetPanel() {
  const editor = useEditor();
  const inputRef = useRef<HTMLInputElement>(null);
  const [prompt, setPrompt] = useState(
    "雨夜城市、霓虹倒影和末班地铁，电影感竖屏短视频"
  );
  const [duration, setDuration] = useState(30);

  async function handleFiles(files: FileList | null) {
    if (!files) return;
    for (const file of Array.from(files)) {
      await editor.uploadAsset(file);
    }
    if (inputRef.current) inputRef.current.value = "";
  }

  return (
    <aside className="editor-left">
      <section className="asset-ai">
        <div className="panel-heading compact-heading">
          <div>
            <h2>生成</h2>
            <p>从任意主题生成首版，或单独生成素材。</p>
          </div>
        </div>
        <textarea
          rows={4}
          value={prompt}
          onChange={(event) => setPrompt(event.target.value)}
          aria-label="生成提示词"
          placeholder="描述画面、主题、产品或故事…"
        />
        <div className="field-label-line">
          <span className="control-label">目标时长</span>
          <strong>{duration} 秒</strong>
        </div>
        <input
          type="range"
          min={10}
          max={180}
          step={10}
          value={duration}
          onChange={(event) => setDuration(Number(event.target.value))}
          aria-label="目标时长"
        />
        <div className="asset-ai-actions">
          <button
            className="button button-primary"
            type="button"
            disabled={editor.busy || !prompt.trim()}
            onClick={() => void editor.generateTimeline(prompt, duration)}
          >
            <Sparkles size={15} />
            生成首版
          </button>
          <button
            className="button button-quiet"
            type="button"
            disabled={editor.busy || !prompt.trim()}
            onClick={() => void editor.generateImage(prompt)}
          >
            <ImageIcon size={15} />
            图片
          </button>
          <button
            className="button button-quiet"
            type="button"
            disabled={editor.busy || !prompt.trim()}
            onClick={() => void editor.generateSpeech(prompt)}
          >
            <AudioLines size={15} />
            旁白
          </button>
        </div>
        <ResearchPanel />
      </section>

      <section className="asset-library">
        <div className="asset-library-heading">
          <div>
            <h2>素材库</h2>
            <span>{editor.project?.assets.length ?? 0} 个素材</span>
          </div>
          <button
            className="icon-button"
            type="button"
            title="上传素材"
            aria-label="上传素材"
            onClick={() => inputRef.current?.click()}
          >
            <Upload size={17} />
          </button>
          <input
            ref={inputRef}
            className="sr-only"
            type="file"
            multiple
            accept="image/*,video/*,audio/*"
            onChange={(event) => void handleFiles(event.target.files)}
          />
        </div>

        <div className="asset-grid">
          {editor.project?.assets.map((asset) => (
            <AssetCard
              key={asset.id}
              asset={asset}
              selected={editor.selectedAsset?.id === asset.id}
              onSelect={() => editor.selectAsset(asset.id)}
              onAdd={() => void editor.addAssetToTimeline(asset)}
            />
          ))}
          {!editor.project?.assets.length ? (
            <button
              className="asset-empty"
              type="button"
              onClick={() => inputRef.current?.click()}
            >
              <Upload size={20} />
              <span>上传图片、视频或音频</span>
            </button>
          ) : null}
        </div>
      </section>
    </aside>
  );
}

function AssetCard({
  asset,
  selected,
  onSelect,
  onAdd
}: {
  asset: Asset;
  selected: boolean;
  onSelect: () => void;
  onAdd: () => void;
}) {
  const url = mediaUrl(asset.url);
  const Icon =
    asset.kind === "image" ? ImageIcon : asset.kind === "video" ? Film : AudioLines;
  return (
    <article className={`asset-card ${selected ? "is-selected" : ""}`}>
      <button className="asset-card-main" type="button" onClick={onSelect}>
        <span className="asset-preview">
          {asset.kind === "image" && url ? (
            <img src={url} alt="" width={160} height={100} loading="lazy" />
          ) : (
            <Icon size={22} />
          )}
        </span>
        <span className="asset-name">{asset.name}</span>
        <span className="asset-meta">
          {asset.source === "generated" ? "AI" : "上传"}
          {asset.duration ? ` · ${asset.duration.toFixed(1)}s` : ""}
        </span>
      </button>
      <button
        className="asset-add"
        type="button"
        title="加入时间轴"
        aria-label={`将 ${asset.name} 加入时间轴`}
        onClick={onAdd}
      >
        <Plus size={15} />
      </button>
    </article>
  );
}
