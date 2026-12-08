import {
  AudioLines,
  Cpu,
  Image as ImageIcon,
  Pencil,
  Plus,
  ScanEye,
  SlidersHorizontal,
  Star,
  TestTube2,
  Trash2,
  Type,
  Video,
  X
} from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { api, type ProviderPayload } from "../api";
import type {
  ModelCapability,
  ModelInfo,
  ProviderConfig
} from "../types";
import {
  defaultProtocolForCapability,
  groupProviderConfigs,
  MODEL_CAPABILITY_ORDER,
  protocolLabel,
  protocolOptionsForCapability,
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
  text: {
    title: "Chat 文本",
    description: "脚本、分镜、资料整理",
    icon: Type
  },
  vision: {
    title: "图片识别",
    description: "图片理解和视觉输入",
    icon: ScanEye
  },
  image: {
    title: "生图",
    description: "画面、封面和素材生成",
    icon: ImageIcon
  },
  speech: {
    title: "配音",
    description: "旁白和语音合成",
    icon: AudioLines
  },
  video: {
    title: "视频",
    description: "镜头视频生成",
    icon: Video
  }
} as const;

type ModelPanelTab = "providers" | "defaults";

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
  const panelRef = useRef<HTMLElement | null>(null);
  const [activeTab, setActiveTab] = useState<ModelPanelTab>("providers");
  const [providers, setProviders] = useState<ProviderConfig[]>([]);
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState<ProviderDraft>(newDraft);
  const [message, setMessage] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [defaulting, setDefaulting] = useState<ModelCapability | null>(null);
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

  function resetPanelScroll() {
    requestAnimationFrame(() => {
      panelRef.current?.scrollTo({ top: 0, behavior: "auto" });
    });
  }

  function switchTab(nextTab: ModelPanelTab) {
    if (nextTab === activeTab) return;
    if (
      editing &&
      !window.confirm("当前供应商配置尚未保存，切换分区会丢失修改。继续？")
    ) {
      return;
    }
    setEditing(null);
    setActiveTab(nextTab);
    resetPanelScroll();
  }

  function startCreate() {
    setActiveTab("providers");
    setEditing("new");
    setMessage(null);
    setDraft(newDraft());
    setModelOptions({});
    resetPanelScroll();
  }

  function startEdit(provider: ProviderConfig) {
    setActiveTab("providers");
    const groupId = providerGroupKey(provider);
    const group = providers.filter(
      (item) => providerGroupKey(item) === groupId
    );
    setEditing(groupId);
    setMessage(null);
    setDraft(draftFromGroup(group));
    setModelOptions({});
    resetPanelScroll();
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
      resetPanelScroll();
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

  async function selectDefaultModel(
    capability: ModelCapability,
    modelId: string
  ) {
    const provider = providers.find(
      (item) => item.id === modelId && item.capability === capability
    );
    if (!provider) {
      setMessage("没有找到对应的模型配置");
      return;
    }
    setDefaulting(capability);
    setMessage("正在保存默认模型…");
    try {
      await api.updateProvider(provider.id, { is_default: true, enabled: true });
      await loadProviders();
      await onModelsChanged();
      onSelectModel(capability, provider.id);
      setMessage(
        `${LABELS[capability].title}默认模型已切换为 ${provider.display_name}`
      );
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "设置默认模型失败");
    } finally {
      setDefaulting(null);
    }
  }

  async function removeProviderGroup(group: ProviderConfig[]) {
    const first = group[0];
    if (
      !window.confirm(
        `删除供应商“${first.display_name}”及其全部能力配置？`
      )
    ) {
      return;
    }
    try {
      for (const route of group) {
        await api.deleteProvider(route.id);
      }
      setMessage(`已删除供应商 ${first.display_name}`);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "删除失败");
    } finally {
      try {
        await loadProviders();
        await onModelsChanged();
      } catch (error) {
        setMessage(
          error instanceof Error ? error.message : "删除后刷新模型失败"
        );
      }
    }
  }

  async function testProviderGroup(group: ProviderConfig[]) {
    const testable = group.filter((route) => route.protocol !== "mock");
    if (!testable.length) {
      setMessage("本地 Mock 模型不需要测试远程连接");
      return;
    }
    setMessage("正在测试供应商连接…");
    const results: string[] = [];
    for (const route of testable) {
      try {
        const result = await api.testProvider(route.id);
        results.push(`${LABELS[route.capability].title}：${result.message}`);
      } catch (error) {
        results.push(
          `${LABELS[route.capability].title}：${
            error instanceof Error ? error.message : "连接测试失败"
          }`
        );
      }
    }
    setMessage(results.join("；"));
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
  const providerGroups = groupProviderConfigs(providers);

  return (
    <div
      className={inline ? "model-inline-shell" : "modal-backdrop"}
      role={inline ? undefined : "presentation"}
      onMouseDown={inline ? undefined : onClose}
    >
      <section
        ref={panelRef}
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
            {activeTab === "providers" && !editing ? (
              <button
                className="button button-primary"
                type="button"
                onClick={startCreate}
              >
                <Plus size={15} />
                添加供应商
              </button>
            ) : null}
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

        <div className="model-subtabs" role="tablist" aria-label="模型配置分区">
          <button
            id="model-providers-tab"
            className={activeTab === "providers" ? "is-active" : ""}
            type="button"
            role="tab"
            aria-selected={activeTab === "providers"}
            aria-controls="model-providers-panel"
            onClick={() => switchTab("providers")}
          >
            <Cpu size={15} />
            模型厂商
            <span>{providerGroups.length}</span>
          </button>
          <button
            id="model-defaults-tab"
            className={activeTab === "defaults" ? "is-active" : ""}
            type="button"
            role="tab"
            aria-selected={activeTab === "defaults"}
            aria-controls="model-defaults-panel"
            onClick={() => switchTab("defaults")}
          >
            <SlidersHorizontal size={15} />
            各功能默认使用模型
          </button>
        </div>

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
            onCancel={() => {
              setEditing(null);
              resetPanelScroll();
            }}
            onSave={() => void saveProvider()}
            onDiscover={(route) => void fetchModelOptions(route)}
          />
        ) : activeTab === "providers" ? (
          <div
            id="model-providers-panel"
            role="tabpanel"
            aria-labelledby="model-providers-tab"
          >
            <ProviderCatalog
              groups={providerGroups}
              onEdit={startEdit}
              onTest={(group) => void testProviderGroup(group)}
              onRemove={(group) => void removeProviderGroup(group)}
            />
          </div>
        ) : (
          <div
            id="model-defaults-panel"
            role="tabpanel"
            aria-labelledby="model-defaults-tab"
          >
            <DefaultModelsPanel
              models={models}
              selectedModels={selectedModels}
              pendingCapability={defaulting}
              onSelect={(capability, modelId) =>
                void selectDefaultModel(capability, modelId)
              }
            />
          </div>
        )}
      </section>
    </div>
  );
}

function ProviderCatalog({
  groups,
  onEdit,
  onTest,
  onRemove
}: {
  groups: ProviderConfig[][];
  onEdit: (provider: ProviderConfig) => void;
  onTest: (group: ProviderConfig[]) => void;
  onRemove: (group: ProviderConfig[]) => void;
}) {
  if (!groups.length) {
    return (
      <div className="provider-empty-state">
        <Cpu size={20} />
        <strong>还没有模型供应商</strong>
        <span>添加供应商后，可以在“各功能默认使用模型”中指定默认模型。</span>
      </div>
    );
  }

  return (
    <div className="provider-catalog">
      {groups.map((group) => {
        const first = group[0];
        const hasRemoteRoute = group.some((route) => route.protocol !== "mock");
        return (
          <article className="provider-supplier" key={providerGroupKey(first)}>
            <div className="provider-supplier-main">
              <div className="provider-supplier-heading">
                <strong>{first.display_name}</strong>
                <span>{first.vendor}</span>
              </div>
              {first.base_url ? (
                <small className="provider-supplier-url">
                  {first.base_url}
                </small>
              ) : null}
              <div className="provider-route-summary">
                {group.map((route) => {
                  const meta = LABELS[route.capability];
                  const Icon = meta.icon;
                  return (
                    <span
                      className={`provider-route-pill ${
                        route.is_default ? "is-default" : ""
                      }`}
                      key={route.id}
                    >
                      <Icon size={13} />
                      <b>{meta.title}</b>
                      <span>{protocolLabel(route.protocol)}</span>
                      <span>
                        {route.model ||
                          (route.protocol === "mock" ? "离线" : "未选模型")}
                      </span>
                      {route.is_default ? (
                        <Star size={11} fill="currentColor" />
                      ) : null}
                    </span>
                  );
                })}
              </div>
            </div>
            <div className="provider-supplier-actions">
              <button
                className="icon-button"
                type="button"
                title="编辑供应商"
                aria-label={`编辑供应商 ${first.display_name}`}
                onClick={() => onEdit(first)}
              >
                <Pencil size={14} />
              </button>
              {hasRemoteRoute ? (
                <button
                  className="icon-button"
                  type="button"
                  title="测试连接"
                  aria-label={`测试供应商 ${first.display_name}`}
                  onClick={() => onTest(group)}
                >
                  <TestTube2 size={14} />
                </button>
              ) : null}
              {first.vendor !== "builtin" ? (
                <button
                  className="icon-button"
                  type="button"
                  title="删除供应商"
                  aria-label={`删除供应商 ${first.display_name}`}
                  onClick={() => onRemove(group)}
                >
                  <Trash2 size={14} />
                </button>
              ) : null}
            </div>
          </article>
        );
      })}
    </div>
  );
}

function DefaultModelsPanel({
  models,
  selectedModels,
  pendingCapability,
  onSelect
}: {
  models: ModelInfo[];
  selectedModels: Record<ModelCapability, string>;
  pendingCapability: ModelCapability | null;
  onSelect: (capability: ModelCapability, modelId: string) => void;
}) {
  return (
    <div className="model-default-list">
      {MODEL_CAPABILITY_ORDER.map((capability) => {
        const meta = LABELS[capability];
        const Icon = meta.icon;
        const choices = models.filter(
          (model) => model.capability === capability
        );
        const selected =
          choices.find((model) => model.is_default) ??
          choices.find((model) => model.id === selectedModels[capability]);
        const pending = pendingCapability === capability;
        return (
          <article className="model-default-item" key={capability}>
            <div className="model-default-heading">
              <Icon size={17} />
              <div>
                <strong>{meta.title}</strong>
                <small>{meta.description}</small>
              </div>
            </div>
            <div className="model-default-control">
              <label htmlFor={`default-model-${capability}`}>默认模型</label>
              <select
                id={`default-model-${capability}`}
                value={selected?.id ?? ""}
                disabled={pending || !choices.length}
                aria-busy={pending}
                onChange={(event) =>
                  onSelect(capability, event.target.value)
                }
              >
                {choices.length ? (
                  choices.map((model) => (
                    <option
                      key={model.id}
                      value={model.id}
                      disabled={!model.available}
                    >
                      {model.display_name} ·{" "}
                      {model.model ?? protocolLabel(model.protocol)}
                      {model.available ? "" : "（未配置）"}
                    </option>
                  ))
                ) : (
                  <option value="">暂无可选模型</option>
                )}
              </select>
              <div className="model-default-meta">
                {selected ? (
                  <>
                    <span>{protocolLabel(selected.protocol)}</span>
                    <span>{selected.model ?? "本地模型"}</span>
                    {selected.is_default ? (
                      <span className="is-default">
                        <Star size={11} fill="currentColor" />
                        已保存为默认
                      </span>
                    ) : (
                      <span>当前选择</span>
                    )}
                  </>
                ) : (
                  <span>先在模型厂商中添加可用模型</span>
                )}
              </div>
            </div>
          </article>
        );
      })}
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
                      {protocolOptionsForCapability(route.capability).map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.label} · {option.value}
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
