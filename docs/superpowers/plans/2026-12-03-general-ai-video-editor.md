# 通用 AI 视频编辑器实施计划

**Goal:** 将故事专用工作台重构为素材、画布和时间轴驱动的通用 AI 视频生成与剪辑器。

**Architecture:** 保留现有 FastAPI/React 基础，新增 `Asset` 和 `TimelineClip` 领域模型；AI 生成向素材库和时间轴写结果；编辑器围绕预览、素材库、属性面板和多轨时间轴布局。

**Spec:** `docs/superpowers/specs/2026-12-03-general-ai-video-editor-design.md`

## 实施任务

1. 通用项目、素材、时间轴片段数据模型和 SQLite 兼容迁移。
2. 素材上传、AI 图片/配音生成、素材库接口。
3. 时间轴片段 CRUD、移动/裁剪/分割和快速成片生成。
4. 通用时间轴渲染器，支持主视频轨、文字轨和音频轨。
5. React 通用编辑器：素材库、画布、检查器和多轨时间轴。
6. 通用示例项目、浏览器验收、README 和分支推送。
