import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode
} from "react";

import { api } from "../api";
import type { Job, ModelInfo, Project } from "../types";
import { readableError } from "../utils";

interface ProjectSettings {
  title: string;
  premise: string;
  genre: string;
  tone: string;
  target_duration: number;
}

interface ScenePatch {
  narration?: string;
  image_prompt?: string;
  duration?: number;
  transition?: string;
}

interface StudioContextValue {
  projects: Project[];
  activeProject: Project | null;
  selectedSceneId: string | null;
  models: ModelInfo[];
  job: Job | null;
  loading: boolean;
  busy: boolean;
  error: string | null;
  selectProject: (projectId: string) => void;
  selectScene: (sceneId: string) => void;
  createProject: (settings: ProjectSettings) => Promise<void>;
  saveProject: (settings: ProjectSettings) => Promise<void>;
  saveScene: (sceneId: string, patch: ScenePatch) => Promise<void>;
  generateStory: () => Promise<void>;
  generateImages: () => Promise<void>;
  generateSpeech: () => Promise<void>;
  renderVideo: () => Promise<void>;
  clearError: () => void;
}

const StudioContext = createContext<StudioContextValue | null>(null);

export function StudioProvider({ children }: { children: ReactNode }) {
  const [projects, setProjects] = useState<Project[]>([]);
  const [activeProject, setActiveProject] = useState<Project | null>(null);
  const [selectedSceneId, setSelectedSceneId] = useState<string | null>(null);
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [job, setJob] = useState<Job | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const activeProjectId = useRef<string | null>(null);

  const replaceProject = useCallback((project: Project) => {
    setProjects((current) => {
      const exists = current.some((item) => item.id === project.id);
      return exists
        ? current.map((item) => (item.id === project.id ? project : item))
        : [project, ...current];
    });
    if (activeProjectId.current === project.id) {
      setActiveProject(project);
      setSelectedSceneId((current) =>
        current && project.scenes.some((scene) => scene.id === current)
          ? current
          : project.scenes[0]?.id ?? null
      );
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true);
      try {
        const [loadedProjects, loadedModels] = await Promise.all([
          api.listProjects(),
          api.listModels()
        ]);
        if (cancelled) return;
        setProjects(loadedProjects);
        setModels(loadedModels);
        const first = loadedProjects[0] ?? null;
        setActiveProject(first);
        activeProjectId.current = first?.id ?? null;
        setSelectedSceneId(first?.scenes[0]?.id ?? null);
      } catch (loadError) {
        if (!cancelled) setError(readableError(loadError));
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!job || (job.status !== "queued" && job.status !== "running")) return;
    const jobId = job.id;
    let cancelled = false;
    let timer = 0;

    async function poll() {
      try {
        const next = await api.getJob(jobId);
        if (cancelled) return;
        if (next.status === "succeeded" || next.status === "failed") {
          const refreshed = await api.getProject(next.project_id);
          if (cancelled) return;
          setJob(next);
          replaceProject(refreshed);
          return;
        }
        setJob(next);
        timer = window.setTimeout(poll, 650);
      } catch (pollError) {
        if (!cancelled) setError(readableError(pollError));
      }
    }

    timer = window.setTimeout(poll, 650);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [job?.id, job?.status, replaceProject]);

  const selectProject = useCallback(
    (projectId: string) => {
      const project = projects.find((item) => item.id === projectId);
      if (!project) return;
      activeProjectId.current = project.id;
      setActiveProject(project);
      setSelectedSceneId(project.scenes[0]?.id ?? null);
      setJob(null);
      setError(null);
    },
    [projects]
  );

  const selectScene = useCallback((sceneId: string) => {
    setSelectedSceneId(sceneId);
  }, []);

  const createProject = useCallback(async (settings: ProjectSettings) => {
    setBusy(true);
    setError(null);
    try {
      const project = await api.createProject(settings);
      activeProjectId.current = project.id;
      setProjects((current) => [project, ...current]);
      setActiveProject(project);
      setSelectedSceneId(null);
      setJob(null);
    } catch (createError) {
      setError(readableError(createError));
    } finally {
      setBusy(false);
    }
  }, []);

  const saveProject = useCallback(
    async (settings: ProjectSettings) => {
      if (!activeProject) return;
      setBusy(true);
      setError(null);
      try {
        replaceProject(await api.updateProject(activeProject.id, settings));
      } catch (saveError) {
        setError(readableError(saveError));
      } finally {
        setBusy(false);
      }
    },
    [activeProject, replaceProject]
  );

  const saveScene = useCallback(
    async (sceneId: string, patch: ScenePatch) => {
      if (!activeProject) return;
      setBusy(true);
      setError(null);
      try {
        replaceProject(await api.updateScene(activeProject.id, sceneId, patch));
      } catch (saveError) {
        setError(readableError(saveError));
        throw saveError;
      } finally {
        setBusy(false);
      }
    },
    [activeProject, replaceProject]
  );

  const startJob = useCallback(
    async (starter: (projectId: string) => Promise<Job>) => {
      if (!activeProject) return;
      setBusy(true);
      setError(null);
      try {
        setJob(await starter(activeProject.id));
      } catch (jobError) {
        setError(readableError(jobError));
      } finally {
        setBusy(false);
      }
    },
    [activeProject]
  );

  const value = useMemo<StudioContextValue>(
    () => ({
      projects,
      activeProject,
      selectedSceneId,
      models,
      job,
      loading,
      busy,
      error,
      selectProject,
      selectScene,
      createProject,
      saveProject,
      saveScene,
      generateStory: () => startJob(api.generateStory),
      generateImages: () => startJob(api.generateImages),
      generateSpeech: () => startJob(api.generateSpeech),
      renderVideo: () => startJob(api.renderProject),
      clearError: () => setError(null)
    }),
    [
      projects,
      activeProject,
      selectedSceneId,
      models,
      job,
      loading,
      busy,
      error,
      selectProject,
      selectScene,
      createProject,
      saveProject,
      saveScene,
      startJob
    ]
  );

  return <StudioContext.Provider value={value}>{children}</StudioContext.Provider>;
}

export function useStudio(): StudioContextValue {
  const context = useContext(StudioContext);
  if (!context) {
    throw new Error("useStudio must be used inside StudioProvider");
  }
  return context;
}
