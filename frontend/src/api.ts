import type { Job, ModelInfo, Project } from "./types";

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
  if (init?.body && !headers.has("Content-Type")) {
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
};

export function exportUrl(projectId: string): string {
  return `${API_BASE}/api/projects/${projectId}/export`;
}

export function mediaUrl(path: string | null): string | undefined {
  if (!path) return undefined;
  return `${API_BASE}${path}`;
}
