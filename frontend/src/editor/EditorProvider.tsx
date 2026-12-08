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
import type {
  Asset,
  Job,
  ModelCapability,
  ModelInfo,
  Project,
  TimelineClip
} from "../types";
import { readableError } from "../utils";

interface ProjectSettings {
  title: string;
  premise: string;
  aspect_ratio: string;
  width: number;
  height: number;
}

interface EditorContextValue {
  projects: Project[];
  project: Project | null;
  selectedClip: TimelineClip | null;
  selectedAsset: Asset | null;
  models: ModelInfo[];
  selectedModels: Record<ModelCapability, string>;
  refreshModels: () => Promise<void>;
  reloadProject: () => Promise<void>;
  job: Job | null;
  loading: boolean;
  busy: boolean;
  error: string | null;
  playhead: number;
  playing: boolean;
  totalDuration: number;
  selectProject: (projectId: string) => void;
  selectClip: (clipId: string | null) => void;
  selectAsset: (assetId: string | null) => void;
  selectModel: (capability: ModelCapability, modelId: string) => void;
  createProject: (settings: ProjectSettings) => Promise<void>;
  saveProject: (settings: ProjectSettings) => Promise<void>;
  uploadAsset: (file: File) => Promise<void>;
  generateImage: (prompt: string) => Promise<void>;
  generateSpeech: (text: string) => Promise<void>;
  generateTimeline: (prompt: string, duration: number) => Promise<void>;
  addAssetToTimeline: (asset: Asset) => Promise<void>;
  addTextClip: () => Promise<void>;
  updateClip: (clipId: string, patch: Partial<TimelineClip>) => Promise<void>;
  duplicateClip: (clipId: string) => Promise<void>;
  deleteClip: (clipId: string) => Promise<void>;
  splitClip: (clipId: string, at: number) => Promise<void>;
  render: () => Promise<void>;
  setPlayhead: (seconds: number) => void;
  setPlaying: (playing: boolean) => void;
  clearError: () => void;
}

const DEFAULT_MODELS: Record<ModelCapability, string> = {
  text: "mock-text",
  vision: "mock-vision",
  image: "mock-image",
  video: "custom-video",
  speech: "mock-speech"
};

const EditorContext = createContext<EditorContextValue | null>(null);

function newestProject(incoming: Project, existing: Project): boolean {
  if (incoming.revision !== existing.revision) {
    return incoming.revision > existing.revision;
  }
  return Date.parse(incoming.updated_at) >= Date.parse(existing.updated_at);
}

function preferredModels(models: ModelInfo[]): Record<ModelCapability, string> {
  const selection = { ...DEFAULT_MODELS };
  for (const capability of Object.keys(selection) as ModelCapability[]) {
    const mock = models.find(
      (model) =>
        model.capability === capability &&
        model.available &&
        model.provider === "mock"
    );
    const available = models.find(
      (model) => model.capability === capability && model.available
    );
    const selectedDefault = models.find(
      (model) =>
        model.capability === capability &&
        model.available &&
        model.is_default
    );
    selection[capability] =
      selectedDefault?.id ??
      mock?.id ??
      available?.id ??
      selection[capability];
  }
  return selection;
}

export function EditorProvider({ children }: { children: ReactNode }) {
  const [projects, setProjects] = useState<Project[]>([]);
  const [project, setProject] = useState<Project | null>(null);
  const [selectedClipId, setSelectedClipId] = useState<string | null>(null);
  const [selectedAssetId, setSelectedAssetId] = useState<string | null>(null);
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [selectedModels, setSelectedModels] =
    useState<Record<ModelCapability, string>>(DEFAULT_MODELS);
  const [job, setJob] = useState<Job | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [playhead, setPlayheadState] = useState(0);
  const [playing, setPlaying] = useState(false);
  const projectRef = useRef<Project | null>(null);
  const projectsRef = useRef<Project[]>([]);
  const activeProjectId = useRef<string | null>(null);

  const setProjectState = useCallback((next: Project | null) => {
    projectRef.current = next;
    setProject(next);
    setSelectedClipId((current) =>
      current && next?.clips.some((clip) => clip.id === current)
        ? current
        : next?.clips.find((clip) => clip.track === "primary")?.id ??
          next?.clips[0]?.id ??
          null
    );
    setSelectedAssetId((current) =>
      current && next?.assets.some((asset) => asset.id === current)
        ? current
        : next?.assets[0]?.id ?? null
    );
  }, []);

  const replaceProject = useCallback(
    (incoming: Project) => {
      const existing = projectsRef.current.find(
        (item) => item.id === incoming.id
      );
      if (existing && !newestProject(incoming, existing)) return;
      projectsRef.current = existing
        ? projectsRef.current.map((item) =>
            item.id === incoming.id ? incoming : item
          )
        : [incoming, ...projectsRef.current];
      setProjects(projectsRef.current);
      if (activeProjectId.current === incoming.id) {
        const current = projectRef.current;
        if (!current || newestProject(incoming, current)) {
          setProjectState(incoming);
        }
      }
    },
    [setProjectState]
  );

  const refreshProject = useCallback(async () => {
    const current = projectRef.current;
    if (!current) return;
    replaceProject(await api.getProject(current.id));
  }, [replaceProject]);

  const resumeJob = useCallback(async (projectId: string) => {
    const jobs = await api.listProjectJobs(projectId, 1);
    if (activeProjectId.current !== projectId) return;
    const latest = jobs[0];
    setJob(
      latest && (latest.status === "queued" || latest.status === "running")
        ? latest
        : null
    );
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
        setPlayheadState(0);
        if (first) void resumeJob(first.id);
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
  }, [resumeJob, setProjectState]);

  useEffect(() => {
    if (!job || (job.status !== "queued" && job.status !== "running")) return;
    const jobId = job.id;
    const projectId = job.project_id;
    let cancelled = false;
    let failures = 0;
    let timer = 0;

    async function poll() {
      try {
        const next = await api.getJob(jobId);
        if (cancelled || activeProjectId.current !== projectId) return;
        failures = 0;
        if (["succeeded", "failed", "cancelled"].includes(next.status)) {
          try {
            const refreshed = await api.getProject(next.project_id);
            if (!cancelled && activeProjectId.current === projectId) {
              replaceProject(refreshed);
              setJob(next);
            }
          } catch (refreshError) {
            if (!cancelled && activeProjectId.current === projectId) {
              setError(readableError(refreshError));
              timer = window.setTimeout(poll, 1500);
            }
          }
          return;
        }
        setJob(next);
        timer = window.setTimeout(poll, 650);
      } catch (pollError) {
        if (cancelled || activeProjectId.current !== projectId) return;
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

  const totalDuration = useMemo(() => {
    if (!project) return 0;
    return Math.max(
      0,
      ...project.clips.map((clip) => clip.start_time + clip.duration)
    );
  }, [project]);

  useEffect(() => {
    if (!playing) return;
    let frame = 0;
    let last = performance.now();
    const tick = (now: number) => {
      const delta = (now - last) / 1000;
      last = now;
      setPlayheadState((current) => {
        const next = current + delta;
        if (next >= totalDuration) {
          setPlaying(false);
          return totalDuration;
        }
        return next;
      });
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing, totalDuration]);

  const setPlayhead = useCallback(
    (seconds: number) => {
      setPlayheadState(Math.max(0, Math.min(totalDuration, seconds)));
    },
    [totalDuration]
  );

  const selectProject = useCallback(
    (projectId: string) => {
      const next = projectsRef.current.find((item) => item.id === projectId);
      if (!next) return;
      activeProjectId.current = next.id;
      setProjectState(next);
      setPlayheadState(0);
      setPlaying(false);
      setJob(null);
      setError(null);
      void resumeJob(next.id);
    },
    [resumeJob, setProjectState]
  );

  const selectModel = useCallback(
    (capability: ModelCapability, modelId: string) => {
      const model = models.find((item) => item.id === modelId);
      if (!model?.available || model.capability !== capability) return;
      setSelectedModels((current) => ({ ...current, [capability]: modelId }));
    },
    [models]
  );

  const refreshModels = useCallback(async () => {
    const loadedModels = await api.listModels();
    setModels(loadedModels);
    setSelectedModels((current) => {
      const next = { ...current };
      const preferred = preferredModels(loadedModels);
      for (const capability of Object.keys(next) as ModelCapability[]) {
        const selectedDefault = loadedModels.find(
          (model) =>
            model.capability === capability &&
            model.available &&
            model.is_default
        );
        const stillAvailable = loadedModels.some(
          (model) =>
            model.id === next[capability] &&
            model.capability === capability &&
            model.available
        );
        if (selectedDefault) {
          next[capability] = selectedDefault.id;
        } else if (!stillAvailable) {
          next[capability] = preferred[capability];
        }
      }
      return next;
    });
  }, []);

  const run = useCallback(async (task: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    try {
      await task();
    } catch (taskError) {
      setError(readableError(taskError));
    } finally {
      setBusy(false);
    }
  }, []);

  const createProject = useCallback(
    async (settings: ProjectSettings) =>
      run(async () => {
        const created = await api.createProject({
          ...settings,
          genre: "通用",
          tone: "简洁、有节奏",
          target_duration: 30,
          template_id: "blank"
        });
        activeProjectId.current = created.id;
        projectsRef.current = [created, ...projectsRef.current];
        setProjects(projectsRef.current);
        setProjectState(created);
        setPlayheadState(0);
      }),
    [run, setProjectState]
  );

  const saveProject = useCallback(
    async (settings: ProjectSettings) =>
      run(async () => {
        if (!projectRef.current) return;
        replaceProject(
          await api.updateProject(projectRef.current.id, {
            ...settings,
            target_duration: projectRef.current.target_duration
          })
        );
      }),
    [replaceProject, run]
  );

  const uploadAsset = useCallback(
    async (file: File) =>
      run(async () => {
        if (!projectRef.current) return;
        const asset = await api.uploadAsset(projectRef.current.id, file);
        setSelectedAssetId(asset.id);
        await refreshProject();
      }),
    [refreshProject, run]
  );

  const generateImage = useCallback(
    async (prompt: string) =>
      run(async () => {
        if (!projectRef.current) return;
        const asset = await api.generateImageAsset(
          projectRef.current.id,
          prompt,
          selectedModels.image
        );
        setSelectedAssetId(asset.id);
        await refreshProject();
      }),
    [refreshProject, run, selectedModels.image]
  );

  const generateSpeech = useCallback(
    async (text: string) =>
      run(async () => {
        if (!projectRef.current) return;
        const asset = await api.generateSpeechAsset(
          projectRef.current.id,
          text,
          selectedModels.speech
        );
        setSelectedAssetId(asset.id);
        await refreshProject();
      }),
    [refreshProject, run, selectedModels.speech]
  );

  const generateTimeline = useCallback(
    async (prompt: string, duration: number) =>
      run(async () => {
        if (!projectRef.current) return;
        const started = await api.generateTimeline(
          projectRef.current.id,
          prompt,
          duration,
          {
            text_model_id: selectedModels.text,
            image_model_id: selectedModels.image,
            speech_model_id: selectedModels.speech
          }
        );
        if (activeProjectId.current === started.project_id) setJob(started);
      }),
    [run, selectedModels.image, selectedModels.speech, selectedModels.text]
  );

  const addAssetToTimeline = useCallback(
    async (asset: Asset) =>
      run(async () => {
        const current = projectRef.current;
        if (!current) return;
        const track = asset.kind === "audio" ? "audio" : "primary";
        const trackEnd = Math.max(
          0,
          ...current.clips
            .filter((clip) => clip.track === track)
            .map((clip) => clip.start_time + clip.duration)
        );
        const created = await api.createClip(current.id, {
          asset_id: asset.id,
          track,
          kind: asset.kind,
          name: asset.name,
          start_time: trackEnd,
          duration: asset.duration ?? 5
        });
        setSelectedClipId(created.id);
        await refreshProject();
      }),
    [refreshProject, run]
  );

  const addTextClip = useCallback(
    async () =>
      run(async () => {
        const current = projectRef.current;
        if (!current) return;
        const created = await api.createClip(current.id, {
          track: "text",
          kind: "text",
          name: "文字",
          start_time: playhead,
          duration: 3,
          text: "输入文字",
          style_json:
            '{"fontSize":42,"color":"#ffffff","position":"bottom"}'
        });
        setSelectedClipId(created.id);
        await refreshProject();
      }),
    [playhead, refreshProject, run]
  );

  const updateClip = useCallback(
    async (clipId: string, patch: Partial<TimelineClip>) =>
      run(async () => {
        if (!projectRef.current) return;
        await api.updateClip(projectRef.current.id, clipId, {
          start_time: patch.start_time,
          duration: patch.duration,
          source_in: patch.source_in,
          track: patch.track,
          name: patch.name,
          text: patch.text,
          volume: patch.volume,
          opacity: patch.opacity,
          transition: patch.transition
        });
        await refreshProject();
      }),
    [refreshProject, run]
  );

  const duplicateClip = useCallback(
    async (clipId: string) =>
      run(async () => {
        const current = projectRef.current;
        const clip = current?.clips.find((item) => item.id === clipId);
        if (!current || !clip) return;
        const created = await api.createClip(current.id, {
          asset_id: clip.asset_id,
          track: clip.track,
          kind: clip.kind,
          name: clip.name,
          start_time: clip.start_time + clip.duration,
          duration: clip.duration,
          source_in: clip.source_in,
          source_url: clip.source_url,
          text: clip.text,
          style_json: clip.style_json,
          volume: clip.volume,
          opacity: clip.opacity,
          transition: clip.transition
        });
        setSelectedClipId(created.id);
        await refreshProject();
      }),
    [refreshProject, run]
  );

  const deleteClip = useCallback(
    async (clipId: string) =>
      run(async () => {
        if (!projectRef.current) return;
        await api.deleteClip(projectRef.current.id, clipId);
        setSelectedClipId(null);
        await refreshProject();
      }),
    [refreshProject, run]
  );

  const splitClip = useCallback(
    async (clipId: string, at: number) =>
      run(async () => {
        if (!projectRef.current) return;
        if (at <= 0.1) throw new Error("播放头必须位于片段内部");
        const parts = await api.splitClip(projectRef.current.id, clipId, at);
        setSelectedClipId(parts[1]?.id ?? parts[0]?.id ?? null);
        await refreshProject();
      }),
    [refreshProject, run]
  );

  const render = useCallback(
    async () =>
      run(async () => {
        if (!projectRef.current) return;
        const started = await api.renderProject(projectRef.current.id);
        if (activeProjectId.current === started.project_id) setJob(started);
      }),
    [run]
  );

  const value = useMemo<EditorContextValue>(
    () => ({
      projects,
      project,
      selectedClip:
        project?.clips.find((clip) => clip.id === selectedClipId) ?? null,
      selectedAsset:
        project?.assets.find((asset) => asset.id === selectedAssetId) ?? null,
      models,
      selectedModels,
      refreshModels,
      reloadProject: refreshProject,
      job,
      loading,
      busy,
      error,
      playhead,
      playing,
      totalDuration,
      selectProject,
      selectClip: setSelectedClipId,
      selectAsset: setSelectedAssetId,
      selectModel,
      createProject,
      saveProject,
      uploadAsset,
      generateImage,
      generateSpeech,
      generateTimeline,
      addAssetToTimeline,
      addTextClip,
      updateClip,
      duplicateClip,
      deleteClip,
      splitClip,
      render,
      setPlayhead,
      setPlaying,
      clearError: () => setError(null)
    }),
    [
      projects,
      project,
      selectedClipId,
      selectedAssetId,
      models,
      selectedModels,
      refreshModels,
      refreshProject,
      job,
      loading,
      busy,
      error,
      playhead,
      playing,
      totalDuration,
      selectProject,
      selectModel,
      createProject,
      saveProject,
      uploadAsset,
      generateImage,
      generateSpeech,
      generateTimeline,
      addAssetToTimeline,
      addTextClip,
      updateClip,
      duplicateClip,
      deleteClip,
      splitClip,
      render,
      setPlayhead
    ]
  );

  return <EditorContext.Provider value={value}>{children}</EditorContext.Provider>;
}

export function useEditor(): EditorContextValue {
  const context = useContext(EditorContext);
  if (!context) throw new Error("useEditor must be used inside EditorProvider");
  return context;
}
