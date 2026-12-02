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
import type { Job, ModelCapability, ModelInfo, Project } from "../types";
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

type ModelSelections = Record<ModelCapability, string>;

interface StudioContextValue {
  projects: Project[];
  activeProject: Project | null;
  selectedSceneId: string | null;
  models: ModelInfo[];
  selectedModels: ModelSelections;
  job: Job | null;
  loading: boolean;
  busy: boolean;
  error: string | null;
  selectProject: (projectId: string) => void;
  selectScene: (sceneId: string) => void;
  selectModel: (capability: ModelCapability, modelId: string) => void;
  createProject: (settings: ProjectSettings) => Promise<void>;
  saveProject: (settings: ProjectSettings) => Promise<void>;
  saveScene: (sceneId: string, patch: ScenePatch) => Promise<void>;
  generateStory: () => Promise<void>;
  generateImages: () => Promise<void>;
  regenerateSceneImage: (sceneId: string) => Promise<void>;
  generateSpeech: () => Promise<void>;
  renderVideo: () => Promise<void>;
  clearError: () => void;
}

const DEFAULT_MODELS: ModelSelections = {
  text: "mock-text",
  image: "mock-image",
  video: "custom-video",
  speech: "mock-speech"
};

const StudioContext = createContext<StudioContextValue | null>(null);

function projectIsNewer(incoming: Project, existing: Project): boolean {
  if (incoming.revision !== existing.revision) {
    return incoming.revision > existing.revision;
  }
  return Date.parse(incoming.updated_at) >= Date.parse(existing.updated_at);
}

function preferredModels(models: ModelInfo[]): ModelSelections {
  const next = { ...DEFAULT_MODELS };
  for (const capability of Object.keys(next) as ModelCapability[]) {
    const mock = models.find(
      (model) => model.capability === capability && model.available && model.provider === "mock"
    );
    const available = models.find(
      (model) => model.capability === capability && model.available
    );
    next[capability] = mock?.id ?? available?.id ?? next[capability];
  }
  return next;
}

export function StudioProvider({ children }: { children: ReactNode }) {
  const [projects, setProjects] = useState<Project[]>([]);
  const [activeProject, setActiveProject] = useState<Project | null>(null);
  const [selectedSceneId, setSelectedSceneId] = useState<string | null>(null);
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [selectedModels, setSelectedModels] = useState<ModelSelections>(DEFAULT_MODELS);
  const [job, setJob] = useState<Job | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const activeProjectId = useRef<string | null>(null);
  const projectsRef = useRef<Project[]>([]);
  const activeProjectRef = useRef<Project | null>(null);

  const setProjectState = useCallback((project: Project | null) => {
    activeProjectRef.current = project;
    setActiveProject(project);
    setSelectedSceneId((current) =>
      current && project?.scenes.some((scene) => scene.id === current)
        ? current
        : project?.scenes[0]?.id ?? null
    );
  }, []);

  const replaceProject = useCallback(
    (project: Project) => {
      const existing = projectsRef.current.find((item) => item.id === project.id);
      if (existing && !projectIsNewer(project, existing)) return;
      const nextProjects = existing
        ? projectsRef.current.map((item) => (item.id === project.id ? project : item))
        : [project, ...projectsRef.current];
      projectsRef.current = nextProjects;
      setProjects(nextProjects);
      if (activeProjectId.current === project.id) {
        const current = activeProjectRef.current;
        if (!current || projectIsNewer(project, current)) {
          setProjectState(project);
        }
      }
    },
    [setProjectState]
  );

  const resumeProjectJob = useCallback(async (projectId: string) => {
    try {
      const jobs = await api.listProjectJobs(projectId, 1);
      if (activeProjectId.current !== projectId) return;
      const latest = jobs[0];
      setJob(
        latest && (latest.status === "queued" || latest.status === "running")
          ? latest
          : null
      );
    } catch (resumeError) {
      if (activeProjectId.current === projectId) setError(readableError(resumeError));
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
        projectsRef.current = loadedProjects;
        setProjects(loadedProjects);
        setModels(loadedModels);
        setSelectedModels(preferredModels(loadedModels));
        const first = loadedProjects[0] ?? null;
        activeProjectId.current = first?.id ?? null;
        setProjectState(first);
        if (first) void resumeProjectJob(first.id);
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
  }, [resumeProjectJob, setProjectState]);

  useEffect(() => {
    if (!job || (job.status !== "queued" && job.status !== "running")) return;
    const jobId = job.id;
    const sourceProjectId = job.project_id;
    let cancelled = false;
    let failures = 0;
    let timer = 0;

    async function poll() {
      try {
        const next = await api.getJob(jobId);
        if (cancelled || activeProjectId.current !== sourceProjectId) return;
        failures = 0;
        if (
          next.status === "succeeded" ||
          next.status === "failed" ||
          next.status === "cancelled"
        ) {
          try {
            const refreshed = await api.getProject(next.project_id);
            if (!cancelled && activeProjectId.current === sourceProjectId) {
              replaceProject(refreshed);
              setJob(next);
            }
          } catch (refreshError) {
            if (!cancelled && activeProjectId.current === sourceProjectId) {
              setError(readableError(refreshError));
              timer = window.setTimeout(poll, 1500);
            }
          }
          return;
        }
        setJob(next);
        timer = window.setTimeout(poll, 650);
      } catch (pollError) {
        if (cancelled || activeProjectId.current !== sourceProjectId) return;
        failures += 1;
        if (failures >= 4) setError(readableError(pollError));
        timer = window.setTimeout(poll, Math.min(5000, 650 * 2 ** failures));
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
      const project = projectsRef.current.find((item) => item.id === projectId);
      if (!project) return;
      activeProjectId.current = project.id;
      setProjectState(project);
      setJob(null);
      setError(null);
      void resumeProjectJob(project.id);
    },
    [resumeProjectJob, setProjectState]
  );

  const selectScene = useCallback((sceneId: string) => {
    setSelectedSceneId(sceneId);
  }, []);

  const selectModel = useCallback(
    (capability: ModelCapability, modelId: string) => {
      const model = models.find((item) => item.id === modelId);
      if (!model?.available || model.capability !== capability) return;
      setSelectedModels((current) => ({ ...current, [capability]: modelId }));
    },
    [models]
  );

  const createProject = useCallback(
    async (settings: ProjectSettings) => {
      setBusy(true);
      setError(null);
      try {
        const project = await api.createProject(settings);
        activeProjectId.current = project.id;
        projectsRef.current = [project, ...projectsRef.current];
        setProjects(projectsRef.current);
        setProjectState(project);
        setJob(null);
      } catch (createError) {
        setError(readableError(createError));
      } finally {
        setBusy(false);
      }
    },
    [setProjectState]
  );

  const saveProject = useCallback(
    async (settings: ProjectSettings) => {
      if (!activeProjectRef.current) return;
      setBusy(true);
      setError(null);
      try {
        replaceProject(
          await api.updateProject(activeProjectRef.current.id, settings)
        );
      } catch (saveError) {
        setError(readableError(saveError));
      } finally {
        setBusy(false);
      }
    },
    [replaceProject]
  );

  const saveScene = useCallback(
    async (sceneId: string, patch: ScenePatch) => {
      if (!activeProjectRef.current) return;
      setBusy(true);
      setError(null);
      try {
        replaceProject(
          await api.updateScene(activeProjectRef.current.id, sceneId, patch)
        );
      } catch (saveError) {
        setError(readableError(saveError));
        throw saveError;
      } finally {
        setBusy(false);
      }
    },
    [replaceProject]
  );

  const startJob = useCallback(
    async (starter: (projectId: string) => Promise<Job>) => {
      const projectId = activeProjectRef.current?.id;
      if (!projectId) return;
      setBusy(true);
      setError(null);
      try {
        const started = await starter(projectId);
        if (activeProjectId.current === projectId) setJob(started);
      } catch (jobError) {
        setError(readableError(jobError));
      } finally {
        setBusy(false);
      }
    },
    []
  );

  const value = useMemo<StudioContextValue>(
    () => ({
      projects,
      activeProject,
      selectedSceneId,
      models,
      selectedModels,
      job,
      loading,
      busy,
      error,
      selectProject,
      selectScene,
      selectModel,
      createProject,
      saveProject,
      saveScene,
      generateStory: () =>
        startJob((projectId) => api.generateStory(projectId, selectedModels.text)),
      generateImages: () =>
        startJob((projectId) => api.generateImages(projectId, selectedModels.image)),
      regenerateSceneImage: (sceneId: string) =>
        startJob((projectId) =>
          api.regenerateSceneImage(projectId, sceneId, selectedModels.image)
        ),
      generateSpeech: () =>
        startJob((projectId) => api.generateSpeech(projectId, selectedModels.speech)),
      renderVideo: () => startJob(api.renderProject),
      clearError: () => setError(null)
    }),
    [
      projects,
      activeProject,
      selectedSceneId,
      models,
      selectedModels,
      job,
      loading,
      busy,
      error,
      selectProject,
      selectScene,
      selectModel,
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
