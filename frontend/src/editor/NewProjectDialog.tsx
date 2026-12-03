import { X } from "lucide-react";
import { useState, type FormEvent } from "react";

import { useEditor } from "./EditorProvider";

const RATIOS: Record<string, [number, number]> = {
  "9:16": [720, 1280],
  "16:9": [1280, 720],
  "1:1": [1080, 1080]
};

export function NewProjectDialog({
  open,
  canClose,
  onClose
}: {
  open: boolean;
  canClose: boolean;
  onClose: () => void;
}) {
  const editor = useEditor();
  const [title, setTitle] = useState("");
  const [brief, setBrief] = useState("");
  const [ratio, setRatio] = useState("9:16");
  if (!open) return null;

  async function submit(event: FormEvent) {
    event.preventDefault();
    const [width, height] = RATIOS[ratio];
    await editor.createProject({
      title: title.trim(),
      premise: brief.trim(),
      aspect_ratio: ratio,
      width,
      height
    });
    onClose();
  }

  return (
    <div className="modal-backdrop">
      <form className="new-project-dialog" onSubmit={submit}>
        <header>
          <div>
            <h2>新建视频项目</h2>
            <p>空白时间轴，素材和 AI 能力都可以随时加入。</p>
          </div>
          {canClose ? (
            <button
              className="icon-button"
              type="button"
              title="关闭"
              aria-label="关闭"
              onClick={onClose}
            >
              <X size={18} />
            </button>
          ) : null}
        </header>
        <div className="field-group">
          <label htmlFor="new-project-title">项目名称</label>
          <input
            id="new-project-title"
            name="title"
            autoComplete="off"
            value={title}
            required
            onChange={(event) => setTitle(event.target.value)}
          />
        </div>
        <div className="field-group">
          <label htmlFor="new-project-brief">创作说明</label>
          <textarea
            id="new-project-brief"
            name="premise"
            autoComplete="off"
            rows={4}
            value={brief}
            placeholder="产品、故事、口播、Vlog，任意视频都可以…"
            onChange={(event) => setBrief(event.target.value)}
          />
        </div>
        <div className="field-group">
          <label htmlFor="new-project-ratio">画布比例</label>
          <select
            id="new-project-ratio"
            value={ratio}
            onChange={(event) => setRatio(event.target.value)}
          >
            <option value="9:16">9:16 竖屏</option>
            <option value="16:9">16:9 横屏</option>
            <option value="1:1">1:1 方形</option>
          </select>
        </div>
        <button
          className="button button-primary"
          type="submit"
          disabled={editor.busy || !title.trim()}
        >
          创建项目
        </button>
      </form>
    </div>
  );
}
