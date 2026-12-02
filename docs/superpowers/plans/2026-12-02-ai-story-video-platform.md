# AI 故事短视频平台实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 交付一个可本地启动的 AI 故事短视频创作台，能够从故事主题生成分镜、画面、配音、字幕并导出竖屏 MP4。

**Architecture:** FastAPI + SQLite + 本地文件存储 + 进程内任务执行器提供后端；React 18 + Vite 4 提供三栏创作工作台；模型层按 text/image/video/speech 四类能力拆分，默认使用离线 Mock，可通过环境变量接入 OpenAI 兼容端点。

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy 2, Pydantic 2, SQLite, FFmpeg, React 18, TypeScript, Vite 4, Lucide, Pytest, Vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-02-ai-story-video-platform-design.md`

## Global Constraints

- 前端必须支持桌面和 390px 窄屏，无文字溢出、遮挡或横向滚动。
- 无模型密钥时必须能完整演示。
- 模型密钥只能从后端环境变量读取。
- 生成任务必须异步执行并支持轮询恢复。
- 首版画面采用 9:16 图片分镜和轻动效。
- 不以营销首页代替创作工作台。
- 所有新增中文产品文案使用中文。
- 首版为单机个人版，不实现登录或多用户所有权。
- 修改镜头后必须递增项目 revision，并使配音、字幕和成片失效。
- 镜头渲染时长跟随旁白音频，不截断旁白。
- 首版不开放背景音乐功能。

## Review Focus

- 空项目、生成中、部分镜头失败和渲染失败时，工作台仍要给出明确下一步。
- 刷新或服务重启后，不能把失败任务永久卡在运行中。
- 中文旁白、长提示词和长项目名不能撑破三栏布局。
- 缺少 FFmpeg、字体或存储目录时，错误要指向具体环境问题。
- Mock 数据必须让用户理解真实模型接入后的流程，不伪装成真实模型结果。

---

### Task 1: 后端底座、数据库与项目 API

**Files:**
- Create: `environment.yml`
- Create: `backend/requirements.txt`
- Create: `backend/app/__init__.py`
- Create: `backend/app/config.py`
- Create: `backend/app/db.py`
- Create: `backend/app/models.py`
- Create: `backend/app/schemas.py`
- Create: `backend/app/main.py`
- Create: `backend/app/api/__init__.py`
- Create: `backend/app/api/routes.py`
- Create: `backend/tests/conftest.py`
- Create: `backend/tests/test_projects.py`

**Interfaces:**
- Produces: `GET /api/health`, `GET /api/projects`, `POST /api/projects`, `GET /api/projects/{project_id}`, `PATCH /api/projects/{project_id}`.
- Produces: SQLAlchemy models `Project`, `Scene`, `Job`, `ModelConfig`.
- Produces: `Project.revision` increments on any storyboard edit.

- [ ] **Step 1: 写失败测试，覆盖健康检查、创建项目、读取项目和更新项目**

测试使用临时 SQLite 文件，验证标题、主题、默认时长和镜头列表为空。

- [ ] **Step 2: 运行 `pytest backend/tests/test_projects.py -q`**

Expected: FAIL，应用模块和路由尚不存在。

- [ ] **Step 3: 创建 Conda 环境文件与 Python 依赖**

`environment.yml` 固定 Python 3.12，并包含 `ffmpeg`、`espeak-ng`；
`requirements.txt` 包含 FastAPI、Uvicorn、SQLAlchemy、Pydantic、httpx、
pytest、Pillow 和 python-multipart。

- [ ] **Step 4: 实现配置、数据库会话、ORM 模型和项目 API**

配置从环境变量读取数据库路径、存储目录、模型配置；默认存储到
`storage/`。项目创建时生成 UUID、当前时间和 revision 0。项目更新
输入变化时递增 revision。

- [ ] **Step 5: 再运行 `pytest backend/tests/test_projects.py -q`**

Expected: PASS。

- [ ] **Step 6: 提交后端底座**

```bash
git add environment.yml backend
git commit -m "feat: add story video backend foundation"
```

### Task 2: 故事生成、模型能力注册表与任务系统

**Files:**
- Create: `backend/app/adapters/__init__.py`
- Create: `backend/app/adapters/base.py`
- Create: `backend/app/adapters/mock.py`
- Create: `backend/app/adapters/openai_compatible.py`
- Create: `backend/app/adapters/registry.py`
- Create: `backend/app/services/__init__.py`
- Create: `backend/app/services/jobs.py`
- Create: `backend/app/services/story.py`
- Create: `backend/tests/test_story_generation.py`
- Create: `backend/tests/test_jobs.py`
- Modify: `backend/app/api/routes.py`
- Modify: `backend/app/schemas.py`

**Interfaces:**
- Produces: `GET /api/models`.
- Produces: `POST /api/projects/{project_id}/generate/story` returning `JobRead`.
- Produces: `GET /api/jobs/{job_id}`.
- Produces: `StoryModel.generate_story(request: StoryRequest) -> StoryDraft`.

- [ ] **Step 1: 写失败测试，要求生成故事后项目包含 6 到 12 个镜头**

测试调用真实服务层，断言镜头序号连续、旁白非空、提示词非空、目标时长
按镜头分配，并断言任务从 queued 变为 succeeded。

- [ ] **Step 2: 运行 `pytest backend/tests/test_story_generation.py backend/tests/test_jobs.py -q`**

Expected: FAIL。

- [ ] **Step 3: 实现能力模型、Mock 文本适配器和 OpenAI 兼容文本适配器**

Mock 生成稳定中文故事。OpenAI 兼容适配器从 `api_key_env` 读取密钥，
请求失败时返回明确领域错误。未配置的适配器不出现在可用能力中。

- [ ] **Step 4: 实现任务执行器和故事生成服务**

任务执行器在进程内后台线程运行，任务状态写数据库。服务启动时把残留
`running` 任务标记为失败。任务保存起始 revision，写回项目前重新读取；
revision 变化时只记录任务完成，不覆盖新状态。

- [ ] **Step 5: 再运行测试**

Expected: PASS。

- [ ] **Step 6: 提交**

```bash
git add backend
git commit -m "feat: generate story scenes with model adapters"
```

### Task 3: 画面、配音、字幕与 MP4 渲染

**Files:**
- Create: `backend/app/services/media.py`
- Create: `backend/app/services/rendering.py`
- Create: `backend/tests/test_media.py`
- Create: `backend/tests/test_rendering.py`
- Modify: `backend/app/api/routes.py`
- Modify: `backend/app/adapters/mock.py`
- Modify: `backend/app/schemas.py`

**Interfaces:**
- Produces: `POST /api/projects/{project_id}/generate/images`.
- Produces: `POST /api/projects/{project_id}/generate/speech`.
- Produces: `POST /api/projects/{project_id}/render`.
- Produces: `GET /api/projects/{project_id}/export`.
- Produces: `render_project(project: Project, storage: Path) -> Path`.

- [ ] **Step 1: 写失败测试，用两镜头项目生成图片、静音配音和 720p MP4**

使用 FFprobe 断言输出文件存在、包含视频流和音频流、分辨率为竖屏。

- [ ] **Step 2: 运行 `pytest backend/tests/test_media.py backend/tests/test_rendering.py -q`**

Expected: FAIL。

- [ ] **Step 3: 实现 Mock 图片生成**

为每个镜头生成本地 720x1280 PNG，使用项目 ID 和镜头序号稳定配色；
不依赖远程网络。

- [ ] **Step 4: 实现配音和字幕**

优先使用配置的语音模型；Mock 使用环境中的 `espeak-ng` 生成中文音频，
不可用时生成等长静音。为每个镜头输出 WAV 和项目级 SRT。

- [ ] **Step 5: 实现 FFmpeg 渲染**

逐镜头生成带轻推近或平移的片段，拼接旁白音频并烧录字幕，输出
`storage/projects/<project_id>/export/final.mp4`。镜头时长取
`max(scene.duration, narration_audio_duration + 0.4s)`。

- [ ] **Step 6: 再运行测试**

Expected: PASS。

- [ ] **Step 7: 提交**

```bash
git add backend
git commit -m "feat: render story videos with captions and speech"
```

### Task 4: React 创作工作台

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/package-lock.json` (generated)
- Create: `frontend/tsconfig.json`
- Create: `frontend/tsconfig.node.json`
- Create: `frontend/vite.config.ts`
- Create: `frontend/index.html`
- Create: `frontend/src/main.tsx`
- Create: `frontend/src/App.tsx`
- Create: `frontend/src/api.ts`
- Create: `frontend/src/types.ts`
- Create: `frontend/src/styles.css`
- Create: `frontend/src/components/WorkbenchHeader.tsx`
- Create: `frontend/src/components/StoryPanel.tsx`
- Create: `frontend/src/components/VideoStage.tsx`
- Create: `frontend/src/components/SceneStrip.tsx`
- Create: `frontend/src/components/SceneEditor.tsx`
- Create: `frontend/src/components/JobPanel.tsx`
- Create: `frontend/src/components/ModelPanel.tsx`
- Create: `frontend/src/components/EmptyProject.tsx`

**Interfaces:**
- Consumes: Task 1-3 的 `/api` 契约。
- Produces: 打开首页即加载项目列表并进入第一个项目。
- Produces: 生成故事、画面、配音和成片的完整按钮流。

**Required skills before this task:** read `.agents/skills/frontend-design/SKILL.md`,
`.agents/skills/react-best-practices/SKILL.md`, and
`.agents/skills/composition-patterns/SKILL.md`.

- [ ] **Step 1: 初始化 Vite 4 + React 18 + TypeScript，并安装依赖**

- [ ] **Step 2: 写前端单元测试，覆盖项目状态映射、时长格式化和 API 错误消息**

Run: `npm test -- --run`
Expected: FAIL before utilities exist.

- [ ] **Step 3: 实现 API 客户端、类型和工具函数，让单元测试通过**

- [ ] **Step 4: 实现三栏工作台**

左侧展示故事设置与步骤；中间展示 9:16 预览、镜头缩略图和主要生成按钮；
右侧编辑当前镜头与查看任务。移动端改为纵向布局。

- [ ] **Step 5: 运行 `npm test -- --run` 和 `npm run build`**

Expected: PASS，构建无 TypeScript 错误。

- [ ] **Step 6: 运行 `web-design-guidelines` 对组件和 CSS 做一次审查并修复**

- [ ] **Step 7: 提交**

```bash
git add frontend
git commit -m "feat: build story video creation workbench"
```

### Task 5: 示例项目、联调与浏览器验收

**Files:**
- Create: `backend/app/seed.py`
- Create: `frontend/public/demo/` assets if needed
- Create: `scripts/dev.sh`
- Create: `README.md`
- Create: `backend/tests/test_seed.py`

**Interfaces:**
- Consumes: 所有前序 API 和 UI。
- Produces: 首次启动自动创建一个带示例故事和音频的项目。
- Produces: 根目录 README 中的启动、模型配置和导出说明。

- [ ] **Step 1: 写失败测试，要求空数据库启动时创建完整示例项目**

- [ ] **Step 2: 实现示例数据种子**

- [ ] **Step 3: 创建本地开发脚本并启动前后端**

- [ ] **Step 4: 用 Playwright 验证桌面和移动布局**

检查首屏非空、故事生成按钮可点击、镜头切换、任务状态、无横向滚动、
截图无重叠。

- [ ] **Step 5: 生成一条示例成片并检查 MP4 可播放**

- [ ] **Step 6: 更新 README 并提交**

```bash
git add README.md scripts backend frontend
git commit -m "docs: add local studio setup and demo"
```
