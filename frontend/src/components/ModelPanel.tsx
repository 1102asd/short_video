import {
  AudioLines,
  Image as ImageIcon,
  Type,
  Video,
  X
} from "lucide-react";
import { useEffect } from "react";

import type { ModelCapability, ModelInfo } from "../types";
import { groupModels } from "../utils";

interface ModelPanelProps {
  open: boolean;
  models: ModelInfo[];
  selectedModels: Record<ModelCapability, string>;
  onSelectModel: (capability: ModelCapability, modelId: string) => void;
  onClose: () => void;
}

const LABELS = {
  text: { title: "文本", icon: Type },
  image: { title: "画面", icon: ImageIcon },
  video: { title: "视频", icon: Video },
  speech: { title: "配音", icon: AudioLines }
} as const;

export function ModelPanel({
  open,
  models,
  selectedModels,
  onSelectModel,
  onClose
}: ModelPanelProps) {
  useEffect(() => {
    if (!open) return;
    function handleKey(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [open, onClose]);

  if (!open) return null;
  const grouped = groupModels(models);

  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={onClose}>
      <section
        className="model-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="models-title"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <header>
          <div>
            <h2 id="models-title">模型能力</h2>
            <p>每类能力独立选择，密钥只从服务端环境变量读取。</p>
          </div>
          <button
            className="icon-button"
            type="button"
            title="关闭模型面板"
            aria-label="关闭模型面板"
            onClick={onClose}
          >
            <X size={18} />
          </button>
        </header>

        <div className="model-groups">
          {(Object.keys(LABELS) as Array<keyof typeof LABELS>).map((capability) => {
            const meta = LABELS[capability];
            const Icon = meta.icon;
            return (
              <article key={capability} className="model-group">
                <h3>
                  <Icon size={15} />
                  {meta.title}
                </h3>
                {grouped[capability].map((model) => (
                  <button
                    className={`model-row ${
                      selectedModels[capability] === model.id ? "is-selected" : ""
                    }`}
                    key={model.id}
                    type="button"
                    disabled={!model.available}
                    onClick={() => onSelectModel(capability, model.id)}
                  >
                    <div>
                      <strong>{model.display_name}</strong>
                      <span>{model.protocol}</span>
                    </div>
                    <span className={model.available ? "model-ready" : "model-off"}>
                      {model.available ? "可用" : "未配置"}
                    </span>
                  </button>
                ))}
              </article>
            );
          })}
        </div>
      </section>
    </div>
  );
}
