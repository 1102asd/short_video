export type ProjectStatus =
  | "draft"
  | "timeline_ready"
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
  aspect_ratio: string;
  width: number;
  height: number;
  template_id: string;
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
  assets: Asset[];
  clips: TimelineClip[];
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
  payload_json: string;
  result_count: number;
  created_at: string;
  updated_at: string;
}

export interface ModelInfo {
  id: string;
  capability: "text" | "vision" | "image" | "video" | "speech";
  provider: string;
  display_name: string;
  protocol: string;
  available: boolean;
  model: string | null;
  is_default: boolean;
}

export type ModelCapability = ModelInfo["capability"];

export type EditorTab = "editor" | "research" | "models";

export interface ProviderConfig {
  id: string;
  group_id: string;
  capability: ModelCapability;
  vendor: string;
  display_name: string;
  protocol: string;
  base_url: string | null;
  model: string | null;
  has_api_key: boolean;
  headers_json: string;
  options_json: string;
  enabled: boolean;
  is_default: boolean;
  created_at: string;
  updated_at: string;
}

export interface ResearchSource {
  id: string;
  project_id: string;
  job_id: string | null;
  platform: string;
  url: string;
  title: string;
  summary: string;
  author: string;
  published_at: string | null;
  thumbnail_url: string | null;
  media_url: string | null;
  media_type: string | null;
  duration: number | null;
  transcript: string;
  rights_status: string;
  selected: boolean;
  created_at: string;
}

export interface ResearchPlatform {
  id: string;
  name: string;
  session_ready: boolean;
}

export interface Asset {
  id: string;
  project_id: string;
  kind: "image" | "video" | "audio";
  name: string;
  url: string;
  mime_type: string | null;
  size_bytes: number;
  duration: number | null;
  width: number | null;
  height: number | null;
  source: "upload" | "generated";
  prompt: string;
  created_at: string;
}

export interface TimelineClip {
  id: string;
  project_id: string;
  asset_id: string | null;
  track: "primary" | "overlay" | "text" | "audio";
  kind: "image" | "video" | "audio" | "text";
  name: string;
  start_time: number;
  duration: number;
  source_in: number;
  source_url: string | null;
  text: string;
  style_json: string;
  volume: number;
  opacity: number;
  transition: string;
  created_at: string;
  updated_at: string;
}
