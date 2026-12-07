import {
  AudioLines,
  Check,
  Image as ImageIcon,
  Pencil,
  Plus,
  ScanEye,
  Star,
  TestTube2,
  Trash2,
  Type,
  Video,
  X
} from "lucide-react";
import { useEffect, useState } from "react";

import { api, type ProviderPayload } from "../api";
import type {
  ModelCapability,
  ModelInfo,
  ProviderConfig
} from "../types";

interface ModelPanelProps {
  open: boolean;
  inline?: boolean;
  models: ModelInfo[];
  selectedModels: Record<ModelCapability, string>;
  onSelectModel: (capability: ModelCapability, modelId: string) => void;
  onModelsChanged: () => Promise<void>;
  onClose: () => void;
}

const LABELS = {
  text: { title: "文本", icon: Type },
  vision: { title: "图片识别", icon: ScanEye },
  image: { title: "画面", icon: ImageIcon },
  video: { title: "视频", icon: Video },
  speech: { title: "配音", icon: AudioLines }
} as const;

const PROTOCOLS: Record<ModelCapability, string[]> = {
  text: ["mock", "openai_chat", "anthropic_messages", "gemini_generate_content"],
  vision: ["mock", "openai_vision", "anthropic_messages", "gemini_generate_content"],
  image: ["mock", "openai_images"],
  speech: ["mock", "openai_speech"],
  video: ["mock", "custom_video"]
};

function newForm(capability: ModelCapability = "text"): ProviderPayload {
  return {
    capability,
    vendor: "custom",
    display_name: "",
    protocol: PROTOCOLS[capability][0],
    base_url: "",
    model: "",
    api_key: "",
    headers_json: "{}",
    options_json: "{}",
    enabled: true,
    is_default: false
  };
}

export function ModelPanel({
  open,
  inline = false,
  models,
  selectedModels,
  onSelectModel,
  onModelsChanged,
  onClose
}: ModelPanelProps) {
  const [providers, setProviders] = useState<ProviderConfig[]>([]);
  const [editing, setEditing] = useState<string | null>(null);
  const [form, setForm] = useState<ProviderPayload>(newForm());
  const [message, setMessage] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [modelOptions, setModelOptions] = useState<string[]>([]);

  useEffect(() => {
    if (!open && !inline) return;
    void loadProviders();
    function handleKey(event: KeyboardEvent) {
      if (event.key === "Escape" && !editing) onClose();
    }
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [open, inline, editing, onClose]);

  async function loadProviders() {
    try {
      setProviders(await api.listProviders());
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "加载模型配置失败");
    }
  }

  function startCreate() {
    setEditing("new");
    setMessage(null);
    setForm(newForm());
    setModelOptions([]);
  }

  function startEdit(provider: ProviderConfig) {
    setEditing(provider.id);
    setMessage(null);
    setForm({
      capability: provider.capability,
      vendor: provider.vendor,
      display_name: provider.display_name,
      protocol: provider.protocol,
      base_url: provider.base_url ?? "",
      model: provider.model ?? "",
      api_key: "",
      headers_json: provider.headers_json,
      options_json: provider.options_json,
      enabled: provider.enabled,
      is_default: provider.is_default
    });
    setModelOptions([]);
    if (provider.has_api_key && provider.base_url && provider.protocol !== "mock") {
      api
        .discoverProviderModels(provider.id)
        .then((models) => setModelOptions(models))
        .catch(() => undefined);
    }
  }

  async function saveProvider() {
    setSaving(true);
    setMessage(null);
    try {
      let saved: ProviderConfig;
      if (editing === "new") {
        saved = await api.createProvider(form);
      } else if (editing) {
        saved = await api.updateProvider(editing, form);
      } else {
        return;
      }
      if (!saved.model && saved.protocol !== "mock") {
        try {
          const discovered = await api.discoverProviderModels(saved.id);
          if (discovered.length) {
            saved = await api.updateProvider(saved.id, {
              model: discovered[0]
            });
            setMessage(`已自动选择模型：${discovered[0]}`);
          }
        } catch {
          setMessage("模型已保存，但模型列表获取失败，可手动填写");
        }
      }
      await loadProviders();
      await onModelsChanged();
      setEditing(null);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  }

  async function makeDefault(provider: ProviderConfig) {
    setMessage(null);
    try {
      await api.updateProvider(provider.id, { is_default: true, enabled: true });
      await loadProviders();
      await onModelsChanged();
      onSelectModel(provider.capability, provider.id);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "设置默认模型失败");
    }
  }

  async function removeProvider(provider: ProviderConfig) {
    setMessage(null);
    try {
      await api.deleteProvider(provider.id);
      await loadProviders();
      await onModelsChanged();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "删除失败");
    }
  }

  async function testProvider(provider: ProviderConfig) {
    setMessage("正在测试连接…");
    try {
      const result = await api.testProvider(provider.id);
      setMessage(result.message);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "连接测试失败");
    }
  }

  async function fetchModelOptions() {
    setMessage("正在获取模型列表…");
    try {
      const models =
        editing && editing !== "new"
          ? await api.discoverProviderModels(editing)
          : await api.discoverModels({
              base_url: form.base_url ?? "",
              protocol: form.protocol,
              api_key: form.api_key,
              headers_json: form.headers_json
            });
      setModelOptions(models);
      if (models.length && !form.model) {
        setForm((current) => ({ ...current, model: models[0] }));
      }
      setMessage(
        models.length ? `获取到 ${models.length} 个模型` : "没有获取到模型"
      );
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "获取模型列表失败");
    }
  }

  if (!open && !inline) return null;
  const grouped = Object.fromEntries(
    Object.keys(LABELS).map((capability) => [
      capability,
      providers.filter((provider) => provider.capability === capability)
    ])
  ) as Record<ModelCapability, ProviderConfig[]>;

  return (
    <div
      className={inline ? "model-inline-shell" : "modal-backdrop"}
      role={inline ? undefined : "presentation"}
      onMouseDown={inline ? undefined : onClose}
    >
      <section
        className={`model-modal provider-modal ${
          inline ? "model-inline-panel" : ""
        }`}
        role="dialog"
        aria-modal="true"
        aria-labelledby="models-title"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <header>
          <div>
            <h2 id="models-title">模型配置</h2>
            <p>在界面中管理多个厂商。API Key 加密保存在服务端，不会回传到浏览器。</p>
          </div>
          <div className="model-header-actions">
            <button className="button button-primary" type="button" onClick={startCreate}>
              <Plus size={15} />
              添加模型
            </button>
            {inline ? null : (
              <button
                className="icon-button"
                type="button"
                title="关闭模型面板"
                aria-label="关闭模型面板"
                onClick={onClose}
              >
                <X size={18} />
              </button>
            )}
          </div>
        </header>

        {message ? <div className="provider-message">{message}</div> : null}

        {editing ? (
          <ProviderEditor
            form={form}
            editing={editing !== "new"}
            saving={saving}
            modelOptions={modelOptions}
            onChange={setForm}
            onCancel={() => setEditing(null)}
            onSave={() => void saveProvider()}
            onDiscover={() => void fetchModelOptions()}
          />
        ) : (
          <div className="model-groups provider-groups">
            {(Object.keys(LABELS) as ModelCapability[]).map((capability) => {
              const meta = LABELS[capability];
              const Icon = meta.icon;
              return (
                <article key={capability} className="model-group provider-group">
                  <h3>
                    <Icon size={15} />
                    {meta.title}
                  </h3>
                  {grouped[capability].map((provider) => {
                    const available = models.some(
                      (model) => model.id === provider.id && model.available
                    );
                    const selected = selectedModels[capability] === provider.id;
                    return (
                      <div className="provider-row" key={provider.id}>
                        <button
                          className={`provider-main ${selected ? "is-selected" : ""}`}
                          type="button"
                          disabled={!available}
                          onClick={() => onSelectModel(capability, provider.id)}
                        >
                          <span>
                            <strong>{provider.display_name}</strong>
                            <small>
                              {provider.vendor} · {provider.protocol}
                              {provider.model ? ` · ${provider.model}` : ""}
                            </small>
                          </span>
                          {selected ? <Check size={15} /> : null}
                        </button>
                        <div className="provider-actions">
                          {provider.is_default ? (
                            <span className="provider-default">
                              <Star size={12} fill="currentColor" />
                              默认
                            </span>
                          ) : (
                            <button
                              className="icon-button"
                              type="button"
                              title="设为默认"
                              aria-label={`将 ${provider.display_name} 设为默认`}
                              onClick={() => void makeDefault(provider)}
                            >
                              <Star size={14} />
                            </button>
                          )}
                          <button
                            className="icon-button"
                            type="button"
                            title="编辑模型"
                            aria-label={`编辑 ${provider.display_name}`}
                            onClick={() => startEdit(provider)}
                          >
                            <Pencil size={14} />
                          </button>
                          {provider.protocol !== "mock" ? (
                            <button
                              className="icon-button"
                              type="button"
                              title="测试连接"
                              aria-label={`测试 ${provider.display_name}`}
                              onClick={() => void testProvider(provider)}
                            >
                              <TestTube2 size={14} />
                            </button>
                          ) : null}
                          {provider.vendor !== "builtin" ? (
                            <button
                              className="icon-button"
                              type="button"
                              title="删除模型"
                              aria-label={`删除 ${provider.display_name}`}
                              onClick={() => void removeProvider(provider)}
                            >
                              <Trash2 size={14} />
                            </button>
                          ) : null}
                        </div>
                      </div>
                    );
                  })}
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}

function ProviderEditor({
  form,
  editing,
  saving,
  modelOptions,
  onChange,
  onCancel,
  onSave,
  onDiscover
}: {
  form: ProviderPayload;
  editing: boolean;
  saving: boolean;
  modelOptions: string[];
  onChange: (form: ProviderPayload) => void;
  onCancel: () => void;
  onSave: () => void;
  onDiscover: () => void;
}) {
  const capability = form.capability as ModelCapability;
  return (
    <div className="provider-editor">
      <div className="field-row">
        <div className="field-group">
          <label htmlFor="provider-capability">能力</label>
          <select
            id="provider-capability"
            value={form.capability}
            onChange={(event) => {
              const nextCapability = event.target.value as ModelCapability;
              onChange({
                ...form,
                capability: nextCapability,
                protocol: PROTOCOLS[nextCapability][0]
              });
            }}
          >
            <option value="text">文本</option>
            <option value="vision">图片识别</option>
            <option value="image">画面</option>
            <option value="speech">配音</option>
            <option value="video">视频</option>
          </select>
        </div>
        <div className="field-group">
          <label htmlFor="provider-protocol">协议</label>
          <select
            id="provider-protocol"
            value={form.protocol}
            onChange={(event) => onChange({ ...form, protocol: event.target.value })}
          >
            {PROTOCOLS[capability].map((protocol) => (
              <option key={protocol} value={protocol}>
                {protocol}
              </option>
            ))}
          </select>
        </div>
      </div>
      <div className="field-row">
        <div className="field-group">
          <label htmlFor="provider-name">显示名称</label>
          <input
            id="provider-name"
            value={form.display_name}
            onChange={(event) => onChange({ ...form, display_name: event.target.value })}
          />
        </div>
        <div className="field-group">
          <label htmlFor="provider-vendor">厂商</label>
          <input
            id="provider-vendor"
            value={form.vendor}
            onChange={(event) => onChange({ ...form, vendor: event.target.value })}
          />
        </div>
      </div>
      <div className="field-group">
        <label htmlFor="provider-base-url">Base URL</label>
        <input
          id="provider-base-url"
          value={form.base_url ?? ""}
          placeholder="https://api.example.com/v1"
          onChange={(event) => onChange({ ...form, base_url: event.target.value })}
        />
      </div>
      <div className="field-group">
        <label htmlFor="provider-model">模型名（可留空自动获取）</label>
        <div className="proxy-input-row">
          <input
            id="provider-model"
            list="provider-model-options"
            value={form.model ?? ""}
            placeholder="留空时保存后自动获取"
            onChange={(event) => onChange({ ...form, model: event.target.value })}
          />
          <button
            className="button button-quiet"
            type="button"
            disabled={form.protocol === "mock"}
            onClick={onDiscover}
          >
            获取列表
          </button>
        </div>
        <datalist id="provider-model-options">
          {modelOptions.map((model) => (
            <option key={model} value={model} />
          ))}
        </datalist>
      </div>
      <div className="field-group">
        <label htmlFor="provider-api-key">API Key</label>
        <input
          id="provider-api-key"
          type="password"
          autoComplete="new-password"
          value={form.api_key ?? ""}
          placeholder={editing ? "留空则保留原密钥" : "输入 API Key"}
          onChange={(event) => onChange({ ...form, api_key: event.target.value })}
        />
      </div>
      <div className="field-row">
        <div className="field-group">
          <label htmlFor="provider-headers">请求头 JSON</label>
          <textarea
            id="provider-headers"
            rows={3}
            value={form.headers_json}
            onChange={(event) => onChange({ ...form, headers_json: event.target.value })}
          />
        </div>
        <div className="field-group">
          <label htmlFor="provider-options">扩展参数 JSON</label>
          <textarea
            id="provider-options"
            rows={3}
            value={form.options_json}
            onChange={(event) => onChange({ ...form, options_json: event.target.value })}
          />
        </div>
      </div>
      <div className="provider-checkboxes">
        <label>
          <input
            type="checkbox"
            checked={form.enabled}
            onChange={(event) => onChange({ ...form, enabled: event.target.checked })}
          />
          启用
        </label>
        <label>
          <input
            type="checkbox"
            checked={form.is_default}
            onChange={(event) => onChange({ ...form, is_default: event.target.checked })}
          />
          设为该能力默认模型
        </label>
      </div>
      <div className="provider-editor-actions">
        <button className="button button-quiet" type="button" onClick={onCancel}>
          取消
        </button>
        <button
          className="button button-primary"
          type="button"
          disabled={saving || !form.display_name.trim() || !form.protocol}
          onClick={onSave}
        >
          保存模型
        </button>
      </div>
    </div>
  );
}
