import {
  ExternalLink,
  Pencil,
  Search,
  Save,
  Sparkles,
  Trash2,
  Upload,
  X
} from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { api } from "../api";
import type { Job, ResearchPlatform, ResearchSource } from "../types";
import { useEditor } from "./EditorProvider";

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

const SESSION_COOKIE_HINTS: Record<string, string[]> = {
  youtube: ["SID"],
  tiktok: ["sessionid"],
  douyin: ["sessionid"],
  x: ["auth_token"],
  weibo: ["SUB"],
  xiaohongshu: ["web_session"]
};

interface TaskState {
  status: "idle" | "queued" | "running" | "succeeded" | "failed" | "cancelled";
  progress: number;
  message: string;
  logs: string[];
}

function ResearchThumb({ source }: { source: ResearchSource }) {
  const [failed, setFailed] = useState(false);
  if (!source.thumbnail_url || failed) {
    return <span className="research-thumb-placeholder">{source.platform}</span>;
  }
  return (
    <img
      src={source.thumbnail_url}
      alt=""
      referrerPolicy="no-referrer"
      width={120}
      height={68}
      loading="lazy"
      onError={() => setFailed(true)}
    />
  );
}

async function waitForJob(
  jobId: string,
  onUpdate?: (job: Job) => void,
  timeoutMs = 180_000
): Promise<Job> {
  const started = Date.now();
  while (Date.now() - started < timeoutMs) {
    const job = await api.getJob(jobId);
    onUpdate?.(job);
    if (["succeeded", "failed", "cancelled"].includes(job.status)) return job;
    await sleep(700);
  }
  throw new Error("检索任务超时");
}

export function ResearchPanel({
  inline = false,
  onOpenEditor
}: {
  inline?: boolean;
  onOpenEditor?: () => void;
}) {
  const editor = useEditor();
  const [open, setOpen] = useState(false);
  const [platforms, setPlatforms] = useState<ResearchPlatform[]>([]);
  const [outline, setOutline] = useState("");
  const [people, setPeople] = useState("");
  const [events, setEvents] = useState("");
  const [selectedPlatforms, setSelectedPlatforms] = useState<string[]>([
    "youtube"
  ]);
  const [sources, setSources] = useState<ResearchSource[]>([]);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [tasks, setTasks] = useState<Job[]>([]);
  const [selectedSources, setSelectedSources] = useState<string[]>([]);
  const [targetDuration, setTargetDuration] = useState(45);
  const [appendMode, setAppendMode] = useState(true);
  const [proxyUrl, setProxyUrl] = useState("");
  const [bulkSessionJson, setBulkSessionJson] = useState("");
  const [editingSessionPlatform, setEditingSessionPlatform] = useState<
    string | null
  >(null);
  const [editingSessionJson, setEditingSessionJson] = useState("");
  const [busy, setBusy] = useState(false);
  const [busyAction, setBusyAction] = useState<"search" | "generate" | null>(
    null
  );
  const [message, setMessage] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<string | null>(null);
  const [process, setProcess] = useState<TaskState>({
    status: "idle",
    progress: 0,
    message: "等待开始",
    logs: []
  });
  const sessionInputs = useRef<Record<string, HTMLInputElement | null>>({});
  const visible = inline || open;

  useEffect(() => {
    if (!visible) return;
    void loadPlatforms();
    void loadSavedResearch();
    api
      .getNetworkSetting()
      .then((setting) => setProxyUrl(setting.proxy_url))
      .catch(() => undefined);
  }, [visible, editor.project?.id]);

  async function loadSavedResearch() {
    if (!editor.project) return;
    try {
      const [loadedSources, loadedTasks] = await Promise.all([
        api.listResearchSources(editor.project.id),
        api.listResearchTasks(editor.project.id)
      ]);
      // The panel shows one retrieval run at a time; older runs stay in
      // history so they can be resumed without cluttering current results.
      const latestJobId = loadedSources[0]?.job_id ?? null;
      const currentSources = latestJobId
        ? loadedSources.filter((source) => source.job_id === latestJobId)
        : loadedSources;
      setActiveJobId(latestJobId);
      setSources(currentSources);
      setTasks(loadedTasks);
      setSelectedSources((current) => {
        const valid = current.filter((id) =>
          currentSources.some((source) => source.id === id)
        );
        return valid.length
          ? valid
          : currentSources.slice(0, 8).map((source) => source.id);
      });
      setActiveTab((current) =>
        current && currentSources.some((source) => source.platform === current)
          ? current
          : currentSources[0]?.platform ?? null
      );
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "加载检索记录失败");
    }
  }

  async function loadPlatforms() {
    try {
      setPlatforms(await api.listResearchPlatforms());
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "加载平台失败");
    }
  }

  async function saveProxy() {
    setMessage(null);
    try {
      const saved = await api.updateNetworkSetting(proxyUrl);
      setProxyUrl(saved.proxy_url);
      setMessage(saved.proxy_url ? "网络代理已保存" : "网络代理已清除");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "保存代理失败");
    }
  }

  function togglePlatform(platform: string) {
    setSelectedPlatforms((current) =>
      current.includes(platform)
        ? current.filter((item) => item !== platform)
        : [...current, platform]
    );
  }

  async function runSearch() {
    if (!editor.project || !outline.trim()) return;
    setBusy(true);
    setBusyAction("search");
    setMessage("正在启动浏览器检索…");
    setProcess({
      status: "running",
      progress: 0,
      message: "准备检索",
      logs: ["准备检索"]
    });
    try {
      const started = await api.searchResearch(editor.project.id, {
        outline: outline.trim(),
        key_people: people.trim(),
        key_events: events.trim(),
        platforms: selectedPlatforms,
        max_results: 6,
        replace_existing: !appendMode
      });
      const job = await waitForJob(started.id, updateProcess);
      if (job.status !== "succeeded") {
        throw new Error(job.error_message || job.message);
      }
      const loaded = await api.listResearchSources(editor.project.id);
      const currentSources = loaded.filter((source) => source.job_id === job.id);
      setActiveJobId(job.id);
      setSources(currentSources);
      setSelectedSources(currentSources.slice(0, 8).map((source) => source.id));
      setActiveTab((current) =>
        current && currentSources.some((source) => source.platform === current)
          ? current
          : currentSources[0]?.platform ?? null
      );
      setTasks(await api.listResearchTasks(editor.project.id));
      setMessage(job.message);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "检索失败");
      setProcess((current) => ({ ...current, status: "failed" }));
    } finally {
      setBusy(false);
      setBusyAction(null);
    }
  }

  async function generateVideo() {
    if (!editor.project || !selectedSources.length) return;
    setBusy(true);
    setBusyAction("generate");
    setMessage("正在根据资料生成视频…");
    setProcess({
      status: "running",
      progress: 0,
      message: "准备生成视频",
      logs: ["准备生成视频"]
    });
    try {
      const started = await api.generateResearchVideo(
        editor.project.id,
        selectedSources,
        targetDuration,
        {
          text_model_id: editor.selectedModels.text,
          image_model_id: editor.selectedModels.image,
          speech_model_id: editor.selectedModels.speech
        }
      );
      const job = await waitForJob(started.id, updateProcess);
      if (job.status !== "succeeded") {
        throw new Error(job.error_message || job.message);
      }
      await editor.reloadProject();
      setMessage(job.message);
      if (onOpenEditor) {
        onOpenEditor();
      } else {
        setOpen(false);
      }
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "生成失败");
      setProcess((current) => ({ ...current, status: "failed" }));
    } finally {
      setBusy(false);
      setBusyAction(null);
    }
  }

  async function importSession(platform: string, file: File | undefined) {
    if (!file) return;
    setMessage(null);
    try {
      const state = JSON.parse(await file.text());
      await api.saveResearchSession(platform, state);
      await loadPlatforms();
      setMessage(`${platform} 登录状态已保存`);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "登录状态导入失败");
    }
  }

  async function importBulkSessions() {
    if (!bulkSessionJson.trim()) {
      setMessage("先粘贴完整的 Cookies 或 storage_state JSON");
      return;
    }
    setMessage(null);
    try {
      let parsed: unknown;
      try {
        parsed = JSON.parse(bulkSessionJson);
      } catch {
        throw new Error(
          "整体导入需要带 domain 的 Cookies JSON；单个平台请点“编辑”直接粘贴 Cookie 字符串"
        );
      }
      const counts = await api.importBulkResearchSessions(parsed);
      await loadPlatforms();
      const summary = Object.entries(counts)
        .map(([platform, count]) => `${platform} ${count}`)
        .join("，");
      setMessage(
        summary ? `已按域名分发：${summary}` : "没有找到匹配平台的 Cookies"
      );
      if (summary) setBulkSessionJson("");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Cookies JSON 无效");
    }
  }

  async function editPlatformSession(platform: string) {
    setMessage(null);
    try {
      const state = await api.getResearchSession(platform);
      setEditingSessionPlatform(platform);
      setEditingSessionJson(JSON.stringify(state, null, 2));
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "读取 Cookies 失败");
    }
  }

  async function savePlatformSession() {
    if (!editingSessionPlatform) return;
    setMessage(null);
    try {
      const raw = editingSessionJson.trim();
      if (!raw) throw new Error("先粘贴 Cookie 字符串或 storage_state JSON");
      let state: unknown = raw;
      if (raw.startsWith("{") || raw.startsWith("[")) {
        state = JSON.parse(raw);
        if (Array.isArray(state)) state = { cookies: state, origins: [] };
      }
      await api.saveResearchSession(editingSessionPlatform, state);
      await loadPlatforms();
      const needed = SESSION_COOKIE_HINTS[editingSessionPlatform] ?? [];
      const missing = needed.length
        ? !needed.some((name) => raw.includes(`${name}=`))
        : false;
      setMessage(
        missing
          ? `已保存，但没有发现登录 Cookie（${needed.join("/")}），检索仍可能失败`
          : `${editingSessionPlatform} 登录状态已保存`
      );
      setEditingSessionPlatform(null);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Cookies 无效");
    }
  }

  async function clearPlatformSession(platform: string) {
    setMessage(null);
    try {
      await api.deleteResearchSession(platform);
      await loadPlatforms();
      if (editingSessionPlatform === platform) {
        setEditingSessionPlatform(null);
        setEditingSessionJson("");
      }
      setMessage(`${platform} 登录状态已清除`);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "清除失败");
    }
  }

  function toggleSource(sourceId: string) {
    setSelectedSources((current) => {
      if (current.includes(sourceId)) {
        return current.filter((id) => id !== sourceId);
      }
      return [...current, sourceId];
    });
  }

  function reuseTask(task: Job) {
    try {
      const payload = JSON.parse(task.payload_json || "{}");
      setOutline(String(payload.outline ?? ""));
      setPeople(String(payload.key_people ?? ""));
      setEvents(String(payload.key_events ?? ""));
      setSelectedPlatforms(
        Array.isArray(payload.platforms) ? payload.platforms : ["youtube"]
      );
      setAppendMode(true);
      setMessage("已载入历史检索条件，可修改后继续补充");
    } catch {
      setMessage("历史任务参数无法读取");
    }
  }

  function updateProcess(job: Job) {
    const detail =
      job.status === "failed" && job.error_message
        ? job.error_message
        : job.message;
    setProcess((current) => ({
      status: job.status,
      progress: job.progress,
      message: detail,
      logs:
        current.logs[current.logs.length - 1] === detail
          ? current.logs
          : [...current.logs, detail]
    }));
  }

  const platformCounts = sources.reduce<Record<string, number>>(
    (counts, source) => {
      counts[source.platform] = (counts[source.platform] ?? 0) + 1;
      return counts;
    },
    {}
  );
  const platformOrder = [
    "youtube",
    "tiktok",
    "douyin",
    "x",
    "weibo",
    "xiaohongshu",
    "mock"
  ];
  const resultTabs = Object.keys(platformCounts).sort(
    (a, b) => platformOrder.indexOf(a) - platformOrder.indexOf(b)
  );
  const visibleSources = activeTab
    ? sources.filter((source) => source.platform === activeTab)
    : [];

  return (
    <>
      {inline ? null : (
        <button
          className="button button-quiet research-trigger"
          type="button"
          onClick={() => setOpen(true)}
        >
          <Search size={15} />
          跨平台检索
        </button>
      )}

      {visible ? (
        <div
          className={inline ? "research-inline-shell" : "modal-backdrop"}
          role={inline ? undefined : "presentation"}
        >
          <section
            className={`research-modal ${
              inline ? "research-inline-panel" : ""
            }`}
            role="dialog"
            aria-modal="true"
            aria-labelledby="research-title"
          >
            <header>
              <div>
                <h2 id="research-title">跨平台检索成片</h2>
                <p>
                  用 Playwright 浏览器会话获取公开页面信息。Cookies 可选，遇到登录墙时再配置。
                </p>
              </div>
              {inline ? null : (
                <button
                  className="icon-button"
                  type="button"
                  title="关闭检索"
                  aria-label="关闭检索"
                  onClick={() => setOpen(false)}
                >
                  <X size={18} />
                </button>
              )}
            </header>

            <div className="research-body">
              <div className="research-form">
                <div className="field-group">
                  <label htmlFor="research-outline">大纲</label>
                  <textarea
                    id="research-outline"
                    rows={4}
                    value={outline}
                    onChange={(event) => setOutline(event.target.value)}
                    placeholder="视频要讲什么，核心结论是什么…"
                  />
                </div>
                <div className="field-row">
                  <div className="field-group">
                    <label htmlFor="research-people">关键人物</label>
                    <input
                      id="research-people"
                      value={people}
                      onChange={(event) => setPeople(event.target.value)}
                    />
                  </div>
                  <div className="field-group">
                    <label htmlFor="research-events">关键事件</label>
                    <input
                      id="research-events"
                      value={events}
                      onChange={(event) => setEvents(event.target.value)}
                    />
                  </div>
                </div>
                <div className="field-group">
                  <label htmlFor="research-proxy">网络代理</label>
                  <div className="proxy-input-row">
                    <input
                      id="research-proxy"
                      value={proxyUrl}
                      placeholder="http://proxy-host:7899"
                      onChange={(event) => setProxyUrl(event.target.value)}
                    />
                    <button
                      className="button button-quiet"
                      type="button"
                      onClick={() => void saveProxy()}
                    >
                      保存
                    </button>
                  </div>
                </div>
                <div className="research-platforms">
                  {platforms.map((platform) => (
                    <label key={platform.id}>
                      <input
                        type="checkbox"
                        checked={selectedPlatforms.includes(platform.id)}
                        onChange={() => togglePlatform(platform.id)}
                      />
                      <span>{platform.name}</span>
                      <i
                        className={
                          platform.session_ready ? "session-ready" : "session-off"
                        }
                        title={
                          platform.session_ready
                            ? "已保存登录状态"
                            : "无登录状态，仍会尝试打开公开页面"
                        }
                      />
                    </label>
                  ))}
                </div>
                <details className="session-manager">
                  <summary>平台登录状态（可选）</summary>
                  <div className="cookie-editor">
                    <div className="cookie-editor-heading">
                      <strong>整体导入</strong>
                      <span>粘贴全部 Cookies，按域名自动分发到各平台</span>
                    </div>
                    <textarea
                      rows={6}
                      value={bulkSessionJson}
                      placeholder={'{"cookies": [...], "origins": []}'}
                      onChange={(event) => setBulkSessionJson(event.target.value)}
                    />
                    <button
                      className="button button-primary"
                      type="button"
                      disabled={!bulkSessionJson.trim()}
                      onClick={() => void importBulkSessions()}
                    >
                      <Save size={14} />
                      分发到各平台
                    </button>
                  </div>
                  <div className="session-platform-list">
                    {platforms
                      .filter((platform) => platform.id !== "mock")
                      .map((platform) => (
                        <div className="session-platform-row" key={platform.id}>
                          <button
                            className="session-platform-main"
                            type="button"
                            onClick={() => void editPlatformSession(platform.id)}
                          >
                            <span>{platform.name}</span>
                            <i
                              className={
                                platform.session_ready
                                  ? "session-ready"
                                  : "session-off"
                              }
                            />
                          </button>
                          <div className="session-platform-actions">
                            <button
                              className="button button-quiet"
                              type="button"
                              onClick={() => void editPlatformSession(platform.id)}
                            >
                              <Pencil size={13} />
                              编辑
                            </button>
                            <button
                              className="button button-quiet"
                              type="button"
                              onClick={() =>
                                sessionInputs.current[platform.id]?.click()
                              }
                            >
                              <Upload size={13} />
                              文件
                            </button>
                            {platform.session_ready ? (
                              <button
                                className="icon-button"
                                type="button"
                                title="清除登录状态"
                                aria-label={`清除 ${platform.name} 登录状态`}
                                onClick={() => void clearPlatformSession(platform.id)}
                              >
                                <Trash2 size={14} />
                              </button>
                            ) : null}
                          </div>
                          <input
                            ref={(node) => {
                              sessionInputs.current[platform.id] = node;
                            }}
                            className="sr-only"
                            type="file"
                            accept=".json,application/json"
                            onChange={(event) =>
                              void importSession(
                                platform.id,
                                event.target.files?.[0]
                              )
                            }
                          />
                          {editingSessionPlatform === platform.id ? (
                            <div className="session-inline-editor">
                              <textarea
                                rows={6}
                                value={editingSessionJson}
                                placeholder="直接粘贴 Cookie：name=value; name2=value2，或 storage_state JSON"
                                aria-label={`${platform.name} Cookies`}
                                onChange={(event) =>
                                  setEditingSessionJson(event.target.value)
                                }
                              />
                              <small className="session-editor-hint">
                                支持直接粘贴 a=b; c=d、浏览器复制的 cURL，或
                                storage_state JSON
                              </small>
                              <div>
                                <button
                                  className="button button-primary"
                                  type="button"
                                  onClick={() => void savePlatformSession()}
                                >
                                  <Save size={13} />
                                  保存 {platform.name}
                                </button>
                                <button
                                  className="button button-quiet"
                                  type="button"
                                  onClick={() => setEditingSessionPlatform(null)}
                                >
                                  取消
                                </button>
                              </div>
                            </div>
                          ) : null}
                        </div>
                      ))}
                  </div>
                </details>
                <label className="research-append">
                  <input
                    type="checkbox"
                    checked={appendMode}
                    onChange={(event) => setAppendMode(event.target.checked)}
                  />
                  保留已有资料并追加
                </label>
                <button
                  className="button button-primary research-search-button"
                  type="button"
                  disabled={busy || !outline.trim() || !selectedPlatforms.length}
                  onClick={() => void runSearch()}
                >
                  <Search size={15} />
                  {busyAction === "search" ? "检索中…" : "开始检索"}
                </button>
                <div className={`research-process process-${process.status}`} aria-live="polite">
                  <div className="research-process-heading">
                    <strong>执行过程</strong>
                    <span>
                      {process.status === "running"
                        ? "进行中"
                        : process.status === "queued"
                          ? "排队中"
                        : process.status === "succeeded"
                          ? "已完成"
                          : process.status === "failed"
                            ? "失败"
                            : process.status === "cancelled"
                              ? "已取消"
                              : "等待开始"}
                    </span>
                  </div>
                  <div className="research-process-bar">
                    <span style={{ width: `${process.progress}%` }} />
                  </div>
                  <ol>
                    {process.logs.slice(-6).map((log, index) => (
                      <li key={`${index}-${log}`}>{log}</li>
                    ))}
                  </ol>
                </div>
                <div className="research-task-history">
                  <div className="research-task-heading">
                    <strong>检索记录</strong>
                    <span>刷新后保留</span>
                  </div>
                  {tasks.slice(0, 6).map((task) => {
                    let payload: Record<string, unknown> = {};
                    try {
                      payload = JSON.parse(task.payload_json || "{}");
                    } catch {
                      payload = {};
                    }
                    const platforms = Array.isArray(payload.platforms)
                      ? payload.platforms.join(" / ")
                      : "历史任务";
                    return (
                      <div className="research-task-row" key={task.id}>
                        <div>
                          <strong>
                            {String(payload.outline ?? "历史检索").slice(0, 48)}
                          </strong>
                          <span>
                            {platforms} · {task.result_count} 条 ·{" "}
                            {task.status === "succeeded"
                              ? "已完成"
                              : task.status === "failed"
                                ? "失败"
                                : task.status === "cancelled"
                                  ? "已取消"
                                  : "进行中"}
                          </span>
                        </div>
                        <button
                          className="button button-quiet"
                          type="button"
                          onClick={() => reuseTask(task)}
                        >
                          补充
                        </button>
                      </div>
                    );
                  })}
                  {!tasks.length ? (
                    <div className="research-task-empty">还没有检索记录</div>
                  ) : null}
                </div>
              </div>

              <div className="research-results">
                <div className="research-results-heading">
                  <strong>{activeJobId ? "本次检索结果" : "检索结果"}</strong>
                  <span>已选 {selectedSources.length} 条</span>
                </div>
                <div className="research-tabs" role="tablist" aria-label="平台结果">
                  {resultTabs.map((platform) => (
                    <button
                      key={platform}
                      type="button"
                      role="tab"
                      aria-selected={activeTab === platform}
                      className={activeTab === platform ? "is-active" : ""}
                      onClick={() => setActiveTab(platform)}
                    >
                      {platforms.find((item) => item.id === platform)?.name ??
                        platform}
                      <span>{platformCounts[platform]}</span>
                    </button>
                  ))}
                </div>
                {visibleSources.map((source) => (
                  <label
                    className={`research-source ${
                      selectedSources.includes(source.id) ? "is-selected" : ""
                    }`}
                    key={source.id}
                  >
                    <input
                      type="checkbox"
                      checked={selectedSources.includes(source.id)}
                      onChange={() => toggleSource(source.id)}
                    />
                    <ResearchThumb source={source} />
                    <span className="research-source-copy">
                      <strong>{source.title || source.summary}</strong>
                      <small>
                        {source.platform} · {source.author || "未知作者"}
                      </small>
                      <span>{source.summary.slice(0, 180)}</span>
                    </span>
                    <a
                      href={source.url}
                      target="_blank"
                      rel="noreferrer"
                      title="打开来源"
                      aria-label="打开来源"
                      onClick={(event) => event.stopPropagation()}
                    >
                      <ExternalLink size={14} />
                    </a>
                  </label>
                ))}
                {!sources.length ? (
                  <div className="research-empty">
                    输入大纲并选择平台后开始检索
                  </div>
                ) : !visibleSources.length ? (
                  <div className="research-empty">该平台没有检索结果</div>
                ) : null}
              </div>
            </div>

            <footer className="research-footer">
              {busyAction === "generate" ? (
                <span>
                  正在生成 {process.progress}% · {process.message}
                </span>
              ) : message ? (
                <span>{message}</span>
              ) : (
                <span />
              )}
              <div>
                <label>
                  成片时长
                  <input
                    type="number"
                    min={10}
                    max={300}
                    value={targetDuration}
                    onChange={(event) =>
                      setTargetDuration(Number(event.target.value))
                    }
                  />
                  秒
                </label>
                <button
                  className="button button-primary"
                  type="button"
                  disabled={busy || !selectedSources.length}
                  onClick={() => void generateVideo()}
                >
                  <Sparkles size={15} />
                  {busyAction === "generate"
                    ? `正在生成 ${process.progress}%`
                    : "根据资料生成视频"}
                </button>
              </div>
            </footer>
          </section>
        </div>
      ) : null}
    </>
  );
}
