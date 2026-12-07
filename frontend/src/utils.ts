import type {
  ModelCapability,
  ModelInfo,
  ProjectStatus,
  ProviderConfig
} from "./types";

const STATUS_LABELS: Record<ProjectStatus, string> = {
  draft: "等待生成故事",
  timeline_ready: "时间轴已就绪",
  story_ready: "故事已就绪",
  visuals_ready: "画面已就绪",
  voiced: "旁白已就绪",
  rendered: "成片已导出",
  failed: "需要重试"
};

export const MODEL_CAPABILITY_ORDER: ModelCapability[] = [
  "text",
  "vision",
  "image",
  "speech",
  "video"
];

export function formatDuration(seconds: number): string {
  const safe = Math.max(0, Math.round(seconds));
  const minutes = Math.floor(safe / 60);
  const remainder = safe % 60;
  return `${minutes}:${String(remainder).padStart(2, "0")}`;
}

export function statusLabel(status: ProjectStatus): string {
  return STATUS_LABELS[status] ?? "处理中";
}

export function groupModels(models: ModelInfo[]): Record<string, ModelInfo[]> {
  const groups: Record<string, ModelInfo[]> = {
    text: [],
    image: [],
    video: [],
    speech: []
  };
  for (const model of models) {
    groups[model.capability]?.push(model);
  }
  return groups;
}

export function providerGroupKey(
  provider: Pick<ProviderConfig, "id"> & { group_id?: string | null }
): string {
  return provider.group_id || provider.id;
}

export function defaultProtocolForCapability(
  capability: ModelCapability,
  baseUrl = ""
): string {
  const value = baseUrl.toLowerCase();
  if (capability === "image") return "openai_images";
  if (capability === "speech") return "openai_speech";
  if (capability === "video") return "custom_video";
  if (value.includes("anthropic")) return "anthropic_messages";
  if (value.includes("generativelanguage") || value.includes("gemini")) {
    return "gemini_generate_content";
  }
  return capability === "vision" ? "openai_vision" : "openai_chat";
}

export function readableError(error: unknown): string {
  if (error instanceof Error) return error.message;
  if (typeof error === "string") return error;
  return "操作没有完成，请稍后重试";
}

export function nextAction(status: ProjectStatus): string {
  switch (status) {
    case "draft":
      return "添加素材或生成首版";
    case "timeline_ready":
      return "继续剪辑或导出";
    case "story_ready":
      return "生成全部画面";
    case "visuals_ready":
      return "生成旁白和字幕";
    case "voiced":
      return "合成为竖屏成片";
    case "rendered":
      return "预览成片或继续修改";
    default:
      return "检查失败原因后重试";
  }
}
