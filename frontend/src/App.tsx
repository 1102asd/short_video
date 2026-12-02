import { AlertTriangle, X } from "lucide-react";
import { useState } from "react";

import { EmptyProject } from "./components/EmptyProject";
import { JobPanel } from "./components/JobPanel";
import { ModelPanel } from "./components/ModelPanel";
import { SceneEditor } from "./components/SceneEditor";
import { SceneStrip } from "./components/SceneStrip";
import { StoryPanel } from "./components/StoryPanel";
import { VideoStage } from "./components/VideoStage";
import { WorkbenchHeader } from "./components/WorkbenchHeader";
import { StudioProvider, useStudio } from "./studio/StudioProvider";

function StudioShell() {
  const studio = useStudio();
  const [modelsOpen, setModelsOpen] = useState(false);
  const [creating, setCreating] = useState(false);

  if (studio.loading) {
    return (
      <div className="loading-screen" aria-busy="true" aria-label="正在载入创作台">
        <div className="loading-mark">幕间</div>
        <div className="loading-line" />
      </div>
    );
  }

  const project = studio.activeProject;
  const scene =
    project?.scenes.find((item) => item.id === studio.selectedSceneId) ??
    project?.scenes[0] ??
    null;

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-workspace">
        跳到创作区
      </a>
      {project && !creating ? (
        <WorkbenchHeader
          project={project}
          projects={studio.projects}
          job={studio.job}
          busy={studio.busy}
          onSelectProject={studio.selectProject}
          onNewProject={() => setCreating(true)}
          onOpenModels={() => setModelsOpen(true)}
          onRender={() => void studio.renderVideo()}
        />
      ) : (
        <header className="minimal-header">
          <strong>幕间</strong>
          <span>故事短视频创作台</span>
        </header>
      )}

      {studio.error ? (
        <div className="error-banner" role="alert">
          <AlertTriangle size={17} />
          <span>{studio.error}</span>
          <button
            className="icon-button"
            type="button"
            title="关闭错误提示"
            aria-label="关闭错误提示"
            onClick={studio.clearError}
          >
            <X size={16} />
          </button>
        </div>
      ) : null}

      {!project || creating ? (
        <EmptyProject
          busy={studio.busy}
          canCancel={Boolean(project)}
          onCreate={async (settings) => {
            await studio.createProject(settings);
            setCreating(false);
          }}
          onCancel={() => setCreating(false)}
        />
      ) : (
        <main className="workbench" id="main-workspace">
          <StoryPanel
            project={project}
            busy={studio.busy}
            onSave={studio.saveProject}
            onGenerateStory={() => void studio.generateStory()}
          />

          <div className="center-column">
            <VideoStage project={project} scene={scene} />
            <SceneStrip
              scenes={project.scenes}
              selectedSceneId={scene?.id ?? null}
              onSelectScene={studio.selectScene}
            />
          </div>

          <aside className="right-column">
            <SceneEditor
              scene={scene}
              busy={studio.busy}
              onSave={studio.saveScene}
              onRegenerateImages={(sceneId) => void studio.regenerateSceneImage(sceneId)}
            />
            <JobPanel
              project={project}
              job={studio.job}
              busy={studio.busy}
              onGenerateStory={() => void studio.generateStory()}
              onGenerateImages={() => void studio.generateImages()}
              onGenerateSpeech={() => void studio.generateSpeech()}
              onRender={() => void studio.renderVideo()}
            />
          </aside>
        </main>
      )}

      <ModelPanel
        open={modelsOpen}
        models={studio.models}
        selectedModels={studio.selectedModels}
        onSelectModel={studio.selectModel}
        onClose={() => setModelsOpen(false)}
      />
    </div>
  );
}

export default function App() {
  return (
    <StudioProvider>
      <StudioShell />
    </StudioProvider>
  );
}
