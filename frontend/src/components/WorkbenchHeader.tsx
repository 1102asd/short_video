import {
  Aperture,
  Download,
  Plus,
  Settings2,
  Sparkles
} from "lucide-react";

import type { Job, Project } from "../types";
import { statusLabel } from "../utils";

interface WorkbenchHeaderProps {
  project: Project;
  projects: Project[];
  job: Job | null;
  busy: boolean;
  onSelectProject: (projectId: string) => void;
  onNewProject: () => void;
  onOpenModels: () => void;
  onRender: () => void;
}

export function WorkbenchHeader({
  project,
  projects,
  job,
  busy,
  onSelectProject,
  onNewProject,
  onOpenModels,
  onRender
}: WorkbenchHeaderProps) {
  const jobRunning = job?.status === "queued" || job?.status === "running";

  return (
    <header className="app-header">
      <div className="brand-block">
        <span className="brand-mark" aria-hidden="true">
          <Aperture size={20} strokeWidth={1.7} />
        </span>
        <div>
          <strong>幕间</strong>
          <span>故事短视频创作台</span>
        </div>
      </div>

      <div className="header-project">
        <label className="sr-only" htmlFor="project-switcher">
          切换项目
        </label>
        <select
          id="project-switcher"
          name="project"
          value={project.id}
          onChange={(event) => onSelectProject(event.target.value)}
        >
          {projects.map((item) => (
            <option key={item.id} value={item.id}>
              {item.title}
            </option>
          ))}
        </select>
        <span className={`status-dot status-${project.status}`} aria-hidden="true" />
        <span className="project-status">{statusLabel(project.status)}</span>
      </div>

      <div className="header-actions">
        <button
          className="icon-button"
          type="button"
          title="新建故事"
          aria-label="新建故事"
          onClick={onNewProject}
        >
          <Plus size={18} />
        </button>
        <button
          className="icon-button"
          type="button"
          title="模型能力"
          aria-label="模型能力"
          onClick={onOpenModels}
        >
          <Settings2 size={18} />
        </button>
        <button
          className="button button-primary"
          type="button"
          disabled={busy || jobRunning || project.scenes.length === 0}
          onClick={onRender}
        >
          <Sparkles size={16} />
          {project.export_url ? "重新合成" : "生成成片"}
        </button>
        <a
          className={`button button-quiet ${project.export_url ? "" : "is-disabled"}`}
          href={project.export_url ? `/api/projects/${project.id}/export` : undefined}
          aria-disabled={!project.export_url}
          download
        >
          <Download size={16} />
          导出
        </a>
      </div>
    </header>
  );
}
