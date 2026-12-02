# 项目级前端技能设计

## 目标

为 AI 短视频创作平台增加一层仅在本项目生效的前端技能，覆盖视觉方向、
React 实现质量、界面审查、组件组合和浏览器验收。

这些技能属于开发工具，不会成为前端或后端的运行依赖。

## 范围

- 所有前端技能只安装到本仓库的 `.agents/skills/` 目录。
- 覆盖视觉设计、UI 无障碍审查、React 性能、组件架构和 Playwright 验收。
- 保留上游来源、版本、提交和许可证信息。
- 不与全局安装的 Codex 技能或插件混用。
- 确保新会话能够发现这些技能。

## 非目标

- 不安装 React Native、部署工具或其他无关技能。
- 安装时不修改上游技能说明。
- 不安装前端运行依赖，也不初始化业务应用。
- 不依赖全局 Superpowers 或 Playwright 插件。

## 方案对比

### A. 完整工作台组合

安装以下五个项目级技能：

1. Anthropic 的 `frontend-design`。
2. Vercel 的 `web-design-guidelines`。
3. Vercel 的 `react-best-practices`。
4. Vercel 的 `composition-patterns`。
5. Anthropic 的 `webapp-testing`。

这套组合覆盖完整的前端生命周期，为最终采用方案。

### B. 轻量组合

只安装 `frontend-design` 和 `react-best-practices`。上下文开销较小，但缺少
独立的界面审查和浏览器验收能力。

### C. 全量组合

额外加入页面转场、React Native 和部署技能。这些能力与当前的浏览器端视频
工作台关系不够紧密，会增加不必要的上下文负担。

## 安装映射

| 项目目录 | 上游技能 | 来源 |
| --- | --- | --- |
| `.agents/skills/frontend-design` | `frontend-design` | `anthropics/skills` |
| `.agents/skills/web-design-guidelines` | `web-design-guidelines` | `vercel-labs/agent-skills` |
| `.agents/skills/react-best-practices` | `react-best-practices` | `vercel-labs/agent-skills` |
| `.agents/skills/composition-patterns` | `composition-patterns` | `vercel-labs/agent-skills` |
| `.agents/skills/webapp-testing` | `webapp-testing` | `anthropics/skills` |

选型时已核对的上游提交：

- `anthropics/skills`：`6e83444ffacecd38b93d1be8381967de84a427f6`
- `vercel-labs/agent-skills`：`5a37a6329fbad3666c3207392a6a7c0110e92efb`

Anthropic 技能使用 Apache-2.0 许可证，Vercel 技能使用 MIT 许可证。每个技能
目录都会保留上游许可证文件。

## 项目集成

更新根目录的 `AGENTS.md`，加入以下内容：

- 五个前端技能及其用途。
- 上游仓库和修订版本。
- 设计用户界面时优先使用 `frontend-design`。
- 审查界面质量时使用 `web-design-guidelines`。
- 实现 React 代码时应用两个 React 技能。
- 浏览器功能和视觉检查使用 `webapp-testing`。

现有 Superpowers 启动流程仍然是项目的工作流入口。这些前端技能在设计评审
通过后提供实现和审查指导。

## 验证方式

- 将每个复制后的目录与上游源文件逐项比较。
- 确认每个技能目录都包含可读取的 `SKILL.md`。
- 确认每个技能都保留上游许可证。
- 确认没有向前端相关的全局 Codex 技能目录写入文件。
- 启动新的 Codex 会话，确认五个技能都能被发现。

## 已接受的取舍

- 将技能随仓库保存会增加仓库体积，后续需要主动同步上游。
- 浏览器测试开始前，需要可用的 Node 和 Playwright 运行环境。
- 选择 `webapp-testing` 而不是 OpenAI 的 Playwright 技能，是因为后者将脚本
  路径固定到全局 `$CODEX_HOME/skills/playwright`，与项目级隔离目标冲突。
