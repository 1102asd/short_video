import {
  Aperture,
  Clapperboard,
  Cpu,
  Download,
  Film,
  Plus,
  Search,
  Settings2
} from "lucide-react";

import { useEditor } from "./EditorProvider";
import { formatDuration, statusLabel } from "../utils";
import type { EditorTab } from "../types";

interface EditorHeaderProps {
  activeTab: EditorTab;
  onTabChange: (tab: EditorTab) => void;
  onNewProject: () => void;
}

export function EditorHeader({
  activeTab,
  onTabChange,
  onNewProject
}: EditorHeaderProps) {
  const editor = useEditor();
  const project = editor.project;
  if (!project) return null;
  const running = editor.job?.status === "queued" || editor.job?.status === "running";
  const canRender = project.clips.some((clip) => clip.track === "primary");

  return (
    <header className="app-header editor-header">
      <div className="brand-block">
        <span className="brand-mark" aria-hidden="true">
          <Aperture size={20} strokeWidth={1.7} />
        </span>
        <div>
          <strong>幕间</strong>
          <span>AI 视频生成与剪辑</span>
        </div>
      </div>

      <nav className="workspace-tabs" role="tablist" aria-label="工作区">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "editor"}
          className={activeTab === "editor" ? "is-active" : ""}
          onClick={() => onTabChange("editor")}
        >
          <Clapperboard size={14} />
          编辑
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "research"}
          className={activeTab === "research" ? "is-active" : ""}
          onClick={() => onTabChange("research")}
        >
          <Search size={14} />
          获取资料
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "models"}
          className={activeTab === "models" ? "is-active" : ""}
          onClick={() => onTabChange("models")}
        >
          <Cpu size={14} />
          模型配置
        </button>
      </nav>

      <div className="header-project">
        <label className="sr-only" htmlFor="project-switcher">
          切换项目
        </label>
        <select
          id="project-switcher"
          name="project"
          value={project.id}
          onChange={(event) => editor.selectProject(event.target.value)}
        >
          {editor.projects.map((item) => (
            <option key={item.id} value={item.id}>
              {item.title}
            </option>
          ))}
        </select>
        <span className={`status-dot status-${project.status}`} aria-hidden="true" />
        <span className="project-status">{statusLabel(project.status)}</span>
      </div>

      <div className="editor-header-meta">
        <span>{project.aspect_ratio}</span>
        <span>{formatDuration(editor.totalDuration)}</span>
        {editor.job && running ? (
          <span className="job-mini">{editor.job.message} {editor.job.progress}%</span>
        ) : null}
      </div>

      <div className="header-actions">
        <button
          className="icon-button"
          type="button"
          title="新建项目"
          aria-label="新建项目"
          onClick={onNewProject}
        >
          <Plus size={18} />
        </button>
        <button
          className="icon-button"
          type="button"
          title="模型能力"
          aria-label="模型能力"
          onClick={() => onTabChange("models")}
        >
          <Settings2 size={18} />
        </button>
        <button
          className="button button-primary"
          type="button"
          disabled={editor.busy || running || !canRender}
          onClick={() => void editor.render()}
        >
          <Film size={16} />
          {project.export_url ? "重新导出" : "导出成片"}
        </button>
        <a
          className={`button button-quiet ${project.export_url ? "" : "is-disabled"}`}
          href={project.export_url ? `/api/projects/${project.id}/export` : undefined}
          aria-disabled={!project.export_url}
          download
        >
          <Download size={16} />
          下载
        </a>
      </div>
    </header>
  );
}
