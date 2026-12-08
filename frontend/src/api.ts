import type {
  Asset,
  Job,
  ModelInfo,
  Project,
  ProviderConfig,
  ResearchPlatform,
  ResearchSource,
  TimelineClip
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE ?? "";

export class APIError extends Error {
  constructor(
    message: string,
    public readonly status: number
  ) {
    super(message);
    this.name = "APIError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  if (typeof init?.body === "string" && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!response.ok) {
    let message = `请求失败 (${response.status})`;
    try {
      const payload = (await response.json()) as { detail?: string };
      if (payload.detail) message = payload.detail;
    } catch {
      // Keep the status-based fallback when the response is not JSON.
    }
    throw new APIError(message, response.status);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export const api = {
  listProjects: () => request<Project[]>("/api/projects"),
  getProject: (projectId: string) => request<Project>(`/api/projects/${projectId}`),
  createProject: (payload: {
    title: string;
    premise: string;
    genre: string;
    tone: string;
    target_duration: number;
    aspect_ratio?: string;
    width?: number;
    height?: number;
    template_id?: string;
  }) =>
    request<Project>("/api/projects", {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  updateProject: (
    projectId: string,
    payload: Partial<
      Pick<Project, "title" | "premise" | "genre" | "tone" | "target_duration">
    >
  ) =>
    request<Project>(`/api/projects/${projectId}`, {
      method: "PATCH",
      body: JSON.stringify(payload)
    }),
  updateScene: (
    projectId: string,
    sceneId: string,
    payload: {
      narration?: string;
      image_prompt?: string;
      duration?: number;
      transition?: string;
    }
  ) =>
    request<Project>(`/api/projects/${projectId}/scenes/${sceneId}`, {
      method: "PATCH",
      body: JSON.stringify(payload)
    }),
  generateStory: (projectId: string, modelId: string) =>
    request<Job>(`/api/projects/${projectId}/generate/story`, {
      method: "POST",
      body: JSON.stringify({ model_id: modelId })
    }),
  generateImages: (projectId: string, modelId: string) =>
    request<Job>(`/api/projects/${projectId}/generate/images`, {
      method: "POST",
      body: JSON.stringify({ model_id: modelId })
    }),
  regenerateSceneImage: (projectId: string, sceneId: string, modelId: string) =>
    request<Job>(`/api/projects/${projectId}/scenes/${sceneId}/generate/image`, {
      method: "POST",
      body: JSON.stringify({ model_id: modelId })
    }),
  generateSpeech: (projectId: string, modelId: string) =>
    request<Job>(`/api/projects/${projectId}/generate/speech`, {
      method: "POST",
      body: JSON.stringify({ model_id: modelId })
    }),
  renderProject: (projectId: string) =>
    request<Job>(`/api/projects/${projectId}/render`, {
      method: "POST",
      body: JSON.stringify({})
    }),
  getJob: (jobId: string) => request<Job>(`/api/jobs/${jobId}`),
  listProjectJobs: (projectId: string, limit = 10) =>
    request<Job[]>(`/api/projects/${projectId}/jobs?limit=${limit}`),
  listModels: () => request<ModelInfo[]>("/api/models")
  ,
  uploadAsset: (projectId: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<Asset>(`/api/projects/${projectId}/assets/upload`, {
      method: "POST",
      body: form
    });
  },
  generateImageAsset: (
    projectId: string,
    prompt: string,
    modelId: string
  ) =>
    request<Asset>(`/api/projects/${projectId}/assets/generate/image`, {
      method: "POST",
      body: JSON.stringify({ prompt, model_id: modelId })
    }),
  generateSpeechAsset: (
    projectId: string,
    text: string,
    modelId: string
  ) =>
    request<Asset>(`/api/projects/${projectId}/assets/generate/speech`, {
      method: "POST",
      body: JSON.stringify({ text, model_id: modelId })
    }),
  generateTimeline: (
    projectId: string,
    prompt: string,
    targetDuration: number,
    modelIds?: {
      text_model_id: string;
      image_model_id: string;
      speech_model_id: string;
    }
  ) =>
    request<Job>(`/api/projects/${projectId}/generate/timeline`, {
      method: "POST",
      body: JSON.stringify({
        prompt,
        template_id: "general",
        target_duration: targetDuration,
        ...modelIds
      })
    }),
  createClip: (
    projectId: string,
    payload: {
      asset_id?: string | null;
      track: string;
      kind: string;
      name?: string;
      start_time: number;
      duration: number;
      source_in?: number;
      source_url?: string | null;
      text?: string;
      style_json?: string;
      volume?: number;
      opacity?: number;
      transition?: string;
    }
  ) =>
    request<TimelineClip>(`/api/projects/${projectId}/clips`, {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  updateClip: (
    projectId: string,
    clipId: string,
    payload: Partial<
      Pick<
        TimelineClip,
        "start_time" | "duration" | "source_in" | "track" | "name" | "text" | "volume" | "opacity" | "transition"
      >
    >
  ) =>
    request<TimelineClip>(`/api/projects/${projectId}/clips/${clipId}`, {
      method: "PATCH",
      body: JSON.stringify(payload)
    }),
  deleteClip: (projectId: string, clipId: string) =>
    request<void>(`/api/projects/${projectId}/clips/${clipId}`, {
      method: "DELETE"
    }),
  splitClip: (projectId: string, clipId: string, at: number) =>
    request<TimelineClip[]>(
      `/api/projects/${projectId}/clips/${clipId}/split`,
      {
        method: "POST",
        body: JSON.stringify({ at })
      }
    ),
  listProviders: () => request<ProviderConfig[]>("/api/providers"),
  createProvider: (payload: ProviderPayload) =>
    request<ProviderConfig>("/api/providers", {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  updateProvider: (providerId: string, payload: Partial<ProviderPayload>) =>
    request<ProviderConfig>(`/api/providers/${providerId}`, {
      method: "PATCH",
      body: JSON.stringify(payload)
    }),
  deleteProvider: (providerId: string) =>
    request<void>(`/api/providers/${providerId}`, { method: "DELETE" }),
  testProvider: (providerId: string) =>
    request<{ ok: boolean; message: string }>(
      `/api/providers/${providerId}/test`,
      { method: "POST" }
    ),
  discoverModels: (payload: {
    base_url: string;
    protocol: string;
    api_key?: string | null;
    headers_json: string;
  }) =>
    request<string[]>("/api/providers/discover-models", {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  discoverProviderModels: (providerId: string) =>
    request<string[]>(`/api/providers/${providerId}/discover-models`, {
      method: "POST"
    }),
  listResearchPlatforms: () =>
    request<ResearchPlatform[]>("/api/research/platforms"),
  getNetworkSetting: () =>
    request<{ proxy_url: string }>("/api/settings/network"),
  updateNetworkSetting: (proxyUrl: string) =>
    request<{ proxy_url: string }>("/api/settings/network", {
      method: "PUT",
      body: JSON.stringify({ proxy_url: proxyUrl })
    }),
  saveResearchSession: (platform: string, state: unknown) =>
    request<void>(`/api/research/platforms/${platform}/session`, {
      method: "POST",
      body: JSON.stringify(state)
    }),
  getResearchSession: (platform: string) =>
    request<Record<string, unknown>>(
      `/api/research/platforms/${platform}/session`
    ),
  importBulkResearchSessions: (state: unknown) =>
    request<Record<string, number>>("/api/research/platforms/sessions/bulk", {
      method: "POST",
      body: JSON.stringify(state)
    }),
  deleteResearchSession: (platform: string) =>
    request<void>(`/api/research/platforms/${platform}/session`, {
      method: "DELETE"
    }),
  startPlatformLogin: (platform: string) =>
    request<{
      session_id: string;
      status: string;
      error: string | null;
      qr_url: string | null;
    }>(`/api/research/platforms/${platform}/login/start`, { method: "POST" }),
  getPlatformLogin: (platform: string, sessionId: string) =>
    request<{
      status: string;
      error: string | null;
      qr_url: string | null;
    }>(`/api/research/platforms/${platform}/login/${sessionId}`),
  searchResearch: (
    projectId: string,
    payload: {
      outline: string;
      key_people: string;
      key_events: string;
      platforms: string[];
      max_results: number;
      replace_existing?: boolean;
    }
  ) =>
    request<Job>(`/api/projects/${projectId}/research/search`, {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  listResearchSources: (projectId: string) =>
    request<ResearchSource[]>(
      `/api/projects/${projectId}/research/sources`
    ),
  listResearchTasks: (projectId: string) =>
    request<Job[]>(`/api/projects/${projectId}/research/tasks`),
  generateHappyWan: (projectId: string, duration: number) =>
    request<Job>(`/api/projects/${projectId}/research/happywan?target_duration=${duration}`, {
      method: "POST"
    }),
  generateResearchVideo: (
    projectId: string,
    sourceIds: string[],
    targetDuration: number,
    modelIds: {
      text_model_id?: string;
      image_model_id?: string;
      speech_model_id?: string;
    }
  ) =>
    request<Job>(`/api/projects/${projectId}/research/generate`, {
      method: "POST",
      body: JSON.stringify({
        source_ids: sourceIds,
        target_duration: targetDuration,
        ...modelIds
      })
    })
};

export interface ProviderPayload {
  group_id?: string | null;
  capability: string;
  vendor: string;
  display_name: string;
  protocol: string;
  base_url?: string | null;
  model?: string | null;
  api_key?: string | null;
  headers_json: string;
  options_json: string;
  enabled: boolean;
  is_default: boolean;
}

export function exportUrl(projectId: string): string {
  return `${API_BASE}/api/projects/${projectId}/export`;
}

export function mediaUrl(path: string | null): string | undefined {
  if (!path) return undefined;
  return `${API_BASE}${path}`;
}
