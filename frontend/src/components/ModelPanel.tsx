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
import {
  defaultProtocolForCapability,
  MODEL_CAPABILITY_ORDER,
  providerGroupKey
} from "../utils";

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

interface ProviderRouteDraft {
  id?: string;
  capability: ModelCapability;
  protocol: string;
  model: string;
  is_default: boolean;
}

interface ProviderDraft {
  group_id: string;
  vendor: string;
  display_name: string;
  base_url: string;
  api_key: string;
  headers_json: string;
  options_json: string;
  enabled: boolean;
  routes: ProviderRouteDraft[];
}

function newGroupId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `supplier-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function newRoute(
  capability: ModelCapability,
  baseUrl = ""
): ProviderRouteDraft {
  return {
    capability,
    protocol: defaultProtocolForCapability(capability, baseUrl),
    model: "",
    is_default: false
  };
}

function newDraft(): ProviderDraft {
  return {
    group_id: newGroupId(),
    vendor: "custom",
    display_name: "",
    base_url: "",
    api_key: "",
    headers_json: "{}",
    options_json: "{}",
    enabled: true,
    routes: [newRoute("text")]
  };
}

function draftFromGroup(group: ProviderConfig[]): ProviderDraft {
  const first = group[0];
  return {
    group_id: providerGroupKey(first),
    vendor: first.vendor,
    display_name: first.display_name,
    base_url: first.base_url ?? "",
    api_key: "",
    headers_json: first.headers_json,
    options_json: first.options_json,
    enabled: first.enabled,
    routes: MODEL_CAPABILITY_ORDER.flatMap((capability) => {
      const provider = group.find((item) => item.capability === capability);
      return provider
        ? [
            {
              id: provider.id,
              capability,
              protocol: provider.protocol,
              model: provider.model ?? "",
              is_default: provider.is_default
            }
          ]
        : [];
    })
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
  const [draft, setDraft] = useState<ProviderDraft>(newDraft);
  const [message, setMessage] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [modelOptions, setModelOptions] = useState<
    Partial<Record<ModelCapability, string[]>>
  >({});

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
    setDraft(newDraft());
    setModelOptions({});
  }

  function startEdit(provider: ProviderConfig) {
    const groupId = providerGroupKey(provider);
    const group = providers.filter(
      (item) => providerGroupKey(item) === groupId
    );
    setEditing(groupId);
    setMessage(null);
    setDraft(draftFromGroup(group));
    setModelOptions({});
    for (const route of group) {
      if (route.has_api_key && route.base_url && route.protocol !== "mock") {
        api
          .discoverProviderModels(route.id)
          .then((discovered) =>
            setModelOptions((current) => ({
              ...current,
              [route.capability]: discovered
            }))
          )
          .catch(() => undefined);
      }
    }
  }

  async function saveProvider() {
    if (!draft.routes.length) {
      setMessage("至少选择一种模型能力");
      return;
    }
    if (!editing) return;

    setSaving(true);
    setMessage(null);
    try {
      const existingGroup =
        editing === "new"
          ? []
          : providers.filter(
              (item) => providerGroupKey(item) === draft.group_id
            );
      const savedRoutes: ProviderConfig[] = [];

      for (const route of draft.routes) {
        const payload: ProviderPayload = {
          group_id: draft.group_id,
          capability: route.capability,
          vendor: draft.vendor.trim() || "custom",
          display_name: draft.display_name.trim(),
          protocol: route.protocol,
          base_url: draft.base_url.trim() || null,
          model: route.model.trim() || null,
          api_key: draft.api_key,
          headers_json: draft.headers_json,
          options_json: draft.options_json,
          enabled: draft.enabled,
          is_default: route.is_default
        };
        savedRoutes.push(
          route.id
            ? await api.updateProvider(route.id, payload)
            : await api.createProvider(payload)
        );
      }

      const keptIds = new Set(draft.routes.map((route) => route.id));
      for (const removed of existingGroup) {
        if (!keptIds.has(removed.id)) {
          await api.deleteProvider(removed.id);
        }
      }

      let autoSelected = 0;
      let discoveryFailed = false;
      for (const saved of savedRoutes) {
        if (saved.model || saved.protocol === "mock") continue;
        try {
          const discovered = await api.discoverProviderModels(saved.id);
          if (discovered.length) {
            await api.updateProvider(saved.id, { model: discovered[0] });
            autoSelected += 1;
          }
        } catch {
          discoveryFailed = true;
        }
      }

      await loadProviders();
      await onModelsChanged();
      setEditing(null);
      setMessage(
        discoveryFailed
          ? "供应商已保存，但部分模型列表读取失败，可编辑后手动填写"
          : autoSelected
            ? `供应商已保存，并自动选择 ${autoSelected} 个模型`
            : `供应商已保存，共 ${savedRoutes.length} 种能力`
      );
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
      setMessage(`已删除 ${provider.display_name} 的${LABELS[provider.capability].title}能力`);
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

  async function fetchModelOptions(route: ProviderRouteDraft) {
    if (route.protocol === "mock") {
      setMessage("本地 Mock 模型不需要读取远程列表");
      return;
    }
    setMessage(`正在读取${LABELS[route.capability].title}模型列表…`);
    try {
      const discovered =
        route.id && editing !== "new"
          ? await api.discoverProviderModels(route.id)
          : await api.discoverModels({
              base_url: draft.base_url.trim(),
              protocol: route.protocol,
              api_key: draft.api_key,
              headers_json: draft.headers_json
            });
      setModelOptions((current) => ({
        ...current,
        [route.capability]: discovered
      }));
      if (discovered.length && !route.model) {
        setDraft((current) => ({
          ...current,
          routes: current.routes.map((item) =>
            item.capability === route.capability
              ? { ...item, model: discovered[0] }
              : item
          )
        }));
      }
      setMessage(
        discovered.length
          ? `获取到 ${discovered.length} 个模型`
          : "没有获取到模型"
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
            <p>
              一个供应商可以同时提供多种能力，连接信息共享，每种能力单独选择模型。
            </p>
          </div>
          <div className="model-header-actions">
            <button className="button button-primary" type="button" onClick={startCreate}>
              <Plus size={15} />
              添加供应商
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

        {message ? (
          <div className="provider-message" role="status" aria-live="polite">
            {message}
          </div>
        ) : null}

        {editing ? (
          <ProviderEditor
            draft={draft}
            editing={editing !== "new"}
            saving={saving}
            modelOptions={modelOptions}
            onChange={setDraft}
            onCancel={() => setEditing(null)}
            onSave={() => void saveProvider()}
            onDiscover={(route) => void fetchModelOptions(route)}
          />
        ) : (
          <div className="model-groups provider-groups">
            {MODEL_CAPABILITY_ORDER.map((capability) => {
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
                    const groupSize = providers.filter(
                      (item) =>
                        providerGroupKey(item) === providerGroupKey(provider)
                    ).length;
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
                              {groupSize > 1 ? ` · 共 ${groupSize} 种能力` : ""}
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
                            title="编辑供应商"
                            aria-label={`编辑供应商 ${provider.display_name}`}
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
                              title="删除该能力"
                              aria-label={`删除 ${provider.display_name} 的 ${LABELS[capability].title}能力`}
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
  draft,
  editing,
  saving,
  modelOptions,
  onChange,
  onCancel,
  onSave,
  onDiscover
}: {
  draft: ProviderDraft;
  editing: boolean;
  saving: boolean;
  modelOptions: Partial<Record<ModelCapability, string[]>>;
  onChange: (draft: ProviderDraft) => void;
  onCancel: () => void;
  onSave: () => void;
  onDiscover: (route: ProviderRouteDraft) => void;
}) {
  function updateRoute(
    capability: ModelCapability,
    patch: Partial<ProviderRouteDraft>
  ) {
    onChange({
      ...draft,
      routes: draft.routes.map((route) =>
        route.capability === capability ? { ...route, ...patch } : route
      )
    });
  }

  function toggleCapability(capability: ModelCapability, checked: boolean) {
    const exists = draft.routes.some((route) => route.capability === capability);
    if (checked && !exists) {
      const routes = [...draft.routes, newRoute(capability, draft.base_url)];
      routes.sort(
        (left, right) =>
          MODEL_CAPABILITY_ORDER.indexOf(left.capability) -
          MODEL_CAPABILITY_ORDER.indexOf(right.capability)
      );
      onChange({ ...draft, routes });
    } else if (!checked) {
      onChange({
        ...draft,
        routes: draft.routes.filter((route) => route.capability !== capability)
      });
    }
  }

  function updateBaseUrl(baseUrl: string) {
    onChange({
      ...draft,
      base_url: baseUrl,
      routes: draft.routes.map((route) =>
        route.id
          ? route
          : {
              ...route,
              protocol: defaultProtocolForCapability(
                route.capability,
                baseUrl
              )
            }
      )
    });
  }

  return (
    <div className="provider-editor">
      <div className="field-row">
        <div className="field-group">
          <label htmlFor="provider-name">供应商名称</label>
          <input
            id="provider-name"
            name="provider_display_name"
            autoComplete="off"
            value={draft.display_name}
            placeholder="例如 OpenAI、DeepSeek…"
            onChange={(event) =>
              onChange({ ...draft, display_name: event.target.value })
            }
          />
        </div>
        <div className="field-group">
          <label htmlFor="provider-vendor">厂商标识</label>
          <input
            id="provider-vendor"
            name="provider_vendor"
            autoComplete="off"
            spellCheck={false}
            value={draft.vendor}
            onChange={(event) =>
              onChange({ ...draft, vendor: event.target.value })
            }
          />
        </div>
      </div>

      <div className="field-group">
        <label htmlFor="provider-base-url">Base URL</label>
        <input
          id="provider-base-url"
          name="provider_base_url"
          type="url"
          inputMode="url"
          autoComplete="off"
          spellCheck={false}
          value={draft.base_url}
          placeholder="例如 https://api.openai.com/v1…"
          onChange={(event) => updateBaseUrl(event.target.value)}
        />
        <small className="field-hint">
          同一供应商的多种能力共用连接地址、密钥和请求头。
        </small>
      </div>

      <div className="field-group">
        <label htmlFor="provider-api-key">API Key</label>
        <input
          id="provider-api-key"
          name="provider_api_key"
          type="password"
          autoComplete="new-password"
          value={draft.api_key}
          placeholder={
            editing ? "留空则沿用同供应商密钥" : "输入 API Key"
          }
          onChange={(event) =>
            onChange({ ...draft, api_key: event.target.value })
          }
        />
      </div>

      <fieldset className="provider-capability-picker">
        <legend>提供的能力</legend>
        <div className="provider-capability-options">
          {MODEL_CAPABILITY_ORDER.map((capability) => {
            const meta = LABELS[capability];
            const Icon = meta.icon;
            const checked = draft.routes.some(
              (route) => route.capability === capability
            );
            return (
              <label
                key={capability}
                className={`provider-capability-option ${
                  checked ? "is-active" : ""
                }`}
              >
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={(event) =>
                    toggleCapability(capability, event.target.checked)
                  }
                />
                <Icon size={15} />
                <span>{meta.title}</span>
              </label>
            );
          })}
        </div>
      </fieldset>

      {draft.routes.length ? (
        <div className="provider-route-list">
          {draft.routes.map((route) => {
            const meta = LABELS[route.capability];
            const Icon = meta.icon;
            const options = modelOptions[route.capability] ?? [];
            const datalistId = `provider-model-options-${route.capability}`;
            return (
              <div className="provider-route-editor" key={route.capability}>
                <div className="provider-route-heading">
                  <span className="provider-route-title">
                    <Icon size={15} />
                    {meta.title}
                  </span>
                  <label className="provider-route-default">
                    <input
                      type="checkbox"
                      aria-label={`将${meta.title}模型设为默认`}
                      checked={route.is_default}
                      onChange={(event) =>
                        updateRoute(route.capability, {
                          is_default: event.target.checked
                        })
                      }
                    />
                    设为默认
                  </label>
                </div>
                <div className="field-row">
                  <div className="field-group">
                    <label htmlFor={`provider-protocol-${route.capability}`}>
                      协议
                    </label>
                    <select
                      id={`provider-protocol-${route.capability}`}
                      value={route.protocol}
                      onChange={(event) =>
                        updateRoute(route.capability, {
                          protocol: event.target.value
                        })
                      }
                    >
                      {PROTOCOLS[route.capability].map((protocol) => (
                        <option key={protocol} value={protocol}>
                          {protocol}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="field-group">
                    <label htmlFor={`provider-model-${route.capability}`}>
                      模型
                    </label>
                    <div className="proxy-input-row">
                      <input
                        id={`provider-model-${route.capability}`}
                        name={`provider_model_${route.capability}`}
                        list={datalistId}
                        autoComplete="off"
                        spellCheck={false}
                        value={route.model}
                        placeholder="填写模型 ID，或读取列表…"
                        onChange={(event) =>
                          updateRoute(route.capability, {
                            model: event.target.value
                          })
                        }
                      />
                      <button
                        className="button button-quiet"
                        type="button"
                        disabled={route.protocol === "mock"}
                        onClick={() => onDiscover(route)}
                      >
                        {options.length ? "刷新" : "读取"}
                      </button>
                    </div>
                  </div>
                </div>
                {options.length ? (
                  <small className="field-hint">
                    已读取 {options.length} 个模型，可直接输入或从列表选择。
                  </small>
                ) : null}
                <datalist id={datalistId}>
                  {options.map((model) => (
                    <option key={model} value={model} />
                  ))}
                </datalist>
              </div>
            );
          })}
        </div>
      ) : (
        <p className="provider-empty">至少选择一种能力。</p>
      )}

      <details className="provider-advanced">
        <summary>高级连接设置</summary>
        <div className="field-row">
          <div className="field-group">
            <label htmlFor="provider-headers">请求头 JSON</label>
            <textarea
              id="provider-headers"
              name="provider_headers_json"
              spellCheck={false}
              rows={3}
              value={draft.headers_json}
              onChange={(event) =>
                onChange({ ...draft, headers_json: event.target.value })
              }
            />
          </div>
          <div className="field-group">
            <label htmlFor="provider-options">扩展参数 JSON</label>
            <textarea
              id="provider-options"
              name="provider_options_json"
              spellCheck={false}
              rows={3}
              value={draft.options_json}
              onChange={(event) =>
                onChange({ ...draft, options_json: event.target.value })
              }
            />
          </div>
        </div>
      </details>

      <div className="provider-checkboxes">
        <label>
          <input
            type="checkbox"
            checked={draft.enabled}
            onChange={(event) =>
              onChange({ ...draft, enabled: event.target.checked })
            }
          />
          启用供应商
        </label>
      </div>

      <div className="provider-editor-actions">
        <button className="button button-quiet" type="button" onClick={onCancel}>
          取消
        </button>
        <button
          className="button button-primary"
          type="button"
          disabled={
            saving ||
            !draft.display_name.trim() ||
            !draft.routes.length ||
            draft.routes.some((route) => !route.protocol)
          }
          onClick={onSave}
        >
          保存供应商
        </button>
      </div>
    </div>
  );
}
