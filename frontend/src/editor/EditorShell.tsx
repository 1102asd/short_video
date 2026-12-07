import { AlertTriangle, X } from "lucide-react";
import { useState } from "react";

import { ModelPanel } from "../components/ModelPanel";
import { AssetPanel } from "./AssetPanel";
import { CanvasPreview } from "./CanvasPreview";
import { EditorHeader } from "./EditorHeader";
import { EditorProvider, useEditor } from "./EditorProvider";
import { InspectorPanel } from "./InspectorPanel";
import { NewProjectDialog } from "./NewProjectDialog";
import { ResearchPanel } from "./ResearchPanel";
import { Timeline } from "./Timeline";
import type { EditorTab } from "../types";

function EditorWorkspace() {
  const editor = useEditor();
  const [activeTab, setActiveTab] = useState<EditorTab>("editor");
  const [newProjectOpen, setNewProjectOpen] = useState(false);

  if (editor.loading) {
    return (
      <div className="loading-screen" aria-busy="true" aria-label="正在载入编辑器">
        <div className="loading-mark">幕间</div>
        <div className="loading-line" />
      </div>
    );
  }

  if (!editor.project) {
    return (
      <div className="app-shell">
        <header className="minimal-header">
          <strong>幕间</strong>
          <span>AI 视频生成与剪辑</span>
        </header>
        <NewProjectDialog open canClose={false} onClose={() => undefined} />
      </div>
    );
  }

  return (
    <div className="app-shell editor-shell">
      <a className="skip-link" href="#editor-workspace">
        跳到编辑器
      </a>
      <EditorHeader
        activeTab={activeTab}
        onTabChange={setActiveTab}
        onNewProject={() => setNewProjectOpen(true)}
      />
      {editor.error ? (
        <div className="error-banner" role="alert">
          <AlertTriangle size={17} />
          <span>{editor.error}</span>
          <button
            className="icon-button"
            type="button"
            title="关闭错误提示"
            aria-label="关闭错误提示"
            onClick={editor.clearError}
          >
            <X size={16} />
          </button>
        </div>
      ) : null}
      {activeTab === "editor" ? (
        <main className="editor-workspace" id="editor-workspace">
          <AssetPanel />
          <CanvasPreview />
          <InspectorPanel />
          <Timeline />
        </main>
      ) : activeTab === "research" ? (
        <main className="tab-content" id="editor-workspace">
          <ResearchPanel inline onOpenEditor={() => setActiveTab("editor")} />
        </main>
      ) : (
        <main className="tab-content" id="editor-workspace">
          <ModelPanel
            open
            inline
            models={editor.models}
            selectedModels={editor.selectedModels}
            onSelectModel={editor.selectModel}
            onModelsChanged={editor.refreshModels}
            onClose={() => setActiveTab("editor")}
          />
        </main>
      )}
      <NewProjectDialog
        open={newProjectOpen}
        canClose
        onClose={() => setNewProjectOpen(false)}
      />
    </div>
  );
}

export function EditorShell() {
  return (
    <EditorProvider>
      <EditorWorkspace />
    </EditorProvider>
  );
}
