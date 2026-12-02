export type ProjectStatus =
  | "draft"
  | "story_ready"
  | "visuals_ready"
  | "voiced"
  | "rendered"
  | "failed";

export type JobStatus = "queued" | "running" | "succeeded" | "failed" | "cancelled";

export interface Scene {
  id: string;
  ordinal: number;
  narration: string;
  image_prompt: string;
  duration: number;
  transition: "push" | "fade" | "slide" | string;
  image_url: string | null;
  audio_url: string | null;
  audio_duration: number | null;
  video_url: string | null;
  status: string;
  error_message: string | null;
}

export interface Project {
  id: string;
  title: string;
  premise: string;
  genre: string;
  tone: string;
  target_duration: number;
  status: ProjectStatus;
  revision: number;
  summary: string;
  character_bible: string;
  style_prompt: string;
  export_url: string | null;
  subtitle_url: string | null;
  created_at: string;
  updated_at: string;
  scenes: Scene[];
}

export interface Job {
  id: string;
  project_id: string;
  kind: "story" | "images" | "scene-image" | "speech" | "render";
  status: JobStatus;
  progress: number;
  message: string;
  error_message: string | null;
  revision: number;
  created_at: string;
  updated_at: string;
}

export interface ModelInfo {
  id: string;
  capability: "text" | "image" | "video" | "speech";
  provider: string;
  display_name: string;
  protocol: string;
  available: boolean;
}

export type ModelCapability = ModelInfo["capability"];
