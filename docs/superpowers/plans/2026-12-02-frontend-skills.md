# 前端技能安装实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将选定的五个前端技能以可追溯、项目级、可验证的方式安装到当前仓库。

**Architecture:** 从已核对的上游提交复制技能目录到 `.agents/skills/`，
增加第三方来源清单，更新根目录 `AGENTS.md`，最后验证文件一致性、来源隔离和
技能发现数量。

**Tech Stack:** Markdown、Shell、Git。

**Spec:** `docs/superpowers/specs/2026-12-02-frontend-skills-design.md`

## Global Constraints

- 所有技能只能安装到本仓库的 `.agents/skills/`。
- Anthropic 来源提交固定为 `6e83444ffacecd38b93d1be8381967de84a427f6`。
- Vercel 来源提交固定为 `5a37a6329fbad3666c3207392a6a7c0110e92efb`。
- 不修改任何上游 `SKILL.md` 的内容。
- 不写入全局 `/root/.codex/skills` 或 `/root/.agents/skills`。
- 不安装前端运行依赖，也不初始化业务应用。

## Review Focus

- 技能目录名与 `SKILL.md` 元数据不一致时，新会话可能无法按预期发现技能。
- 上游没有独立许可证文件时，来源和 SPDX 许可证声明可能丢失。
- 复制过程中漏文件或带入本地修改时，项目内容会与固定提交不一致。
- 误写到全局技能目录时，会破坏项目级隔离。
- 技能嵌套层级错误时，文件存在但 Codex 不会把其识别为技能。

---

### Task 1: 安装五个前端技能并记录来源

**Files:**
- Create: `.agents/skills/frontend-design/`
- Create: `.agents/skills/web-design-guidelines/`
- Create: `.agents/skills/react-best-practices/`
- Create: `.agents/skills/composition-patterns/`
- Create: `.agents/skills/webapp-testing/`
- Create: `.agents/skills/THIRD_PARTY_NOTICES.md`

**Interfaces:**
- Consumes: `/tmp/anthropic-skills` 和 `/tmp/vercel-agent-skills` 中已核对提交的工作树。
- Produces: 五个可被 Codex 发现的 `.agents/skills/<name>/SKILL.md` 技能目录。

- [ ] **Step 1: 运行安装前检查，确认目标技能尚不存在**

```bash
for skill in frontend-design web-design-guidelines react-best-practices composition-patterns webapp-testing; do
  test ! -e ".agents/skills/$skill/SKILL.md"
done
```

Expected: PASS，五个目标 `SKILL.md` 均不存在。

- [ ] **Step 2: 校验临时源仓库的提交**

```bash
test "$(git -C /tmp/anthropic-skills rev-parse HEAD)" = "6e83444ffacecd38b93d1be8381967de84a427f6"
test "$(git -C /tmp/vercel-agent-skills rev-parse HEAD)" = "5a37a6329fbad3666c3207392a6a7c0110e92efb"
```

Expected: PASS，两个源提交与设计文档一致。

- [ ] **Step 3: 复制 Anthropic 技能**

```bash
cp -a /tmp/anthropic-skills/skills/frontend-design .agents/skills/
cp -a /tmp/anthropic-skills/skills/webapp-testing .agents/skills/
```

Expected: 两个目录复制成功，并各自保留 Apache-2.0 `LICENSE.txt`。

- [ ] **Step 4: 复制 Vercel 技能**

```bash
cp -a /tmp/vercel-agent-skills/skills/web-design-guidelines .agents/skills/
cp -a /tmp/vercel-agent-skills/skills/react-best-practices .agents/skills/
cp -a /tmp/vercel-agent-skills/skills/composition-patterns .agents/skills/
```

Expected: 三个目录复制成功。

- [ ] **Step 5: 创建第三方来源清单**

在 `.agents/skills/THIRD_PARTY_NOTICES.md` 记录五个技能、上游仓库、固定提交、
许可证和项目目录。Vercel 固定提交没有独立许可证文件，因此记录其
`SKILL.md` 元数据和 README 中声明的 MIT 许可证，并注明上游未附带独立文件。

- [ ] **Step 6: 验证技能入口和许可证信息**

```bash
test -f .agents/skills/frontend-design/SKILL.md
test -f .agents/skills/web-design-guidelines/SKILL.md
test -f .agents/skills/react-best-practices/SKILL.md
test -f .agents/skills/composition-patterns/SKILL.md
test -f .agents/skills/webapp-testing/SKILL.md
test -f .agents/skills/frontend-design/LICENSE.txt
test -f .agents/skills/webapp-testing/LICENSE.txt
test -f .agents/skills/THIRD_PARTY_NOTICES.md
```

Expected: PASS。

- [ ] **Step 7: 逐项比较复制结果与上游源文件**

```bash
diff -qr /tmp/anthropic-skills/skills/frontend-design .agents/skills/frontend-design
diff -qr /tmp/anthropic-skills/skills/webapp-testing .agents/skills/webapp-testing
diff -qr /tmp/vercel-agent-skills/skills/web-design-guidelines .agents/skills/web-design-guidelines
diff -qr /tmp/vercel-agent-skills/skills/react-best-practices .agents/skills/react-best-practices
diff -qr /tmp/vercel-agent-skills/skills/composition-patterns .agents/skills/composition-patterns
```

Expected: 每个命令没有输出且退出码为 0。

- [ ] **Step 8: 提交安装结果**

```bash
git add .agents/skills/frontend-design .agents/skills/web-design-guidelines .agents/skills/react-best-practices .agents/skills/composition-patterns .agents/skills/webapp-testing .agents/skills/THIRD_PARTY_NOTICES.md
git commit -m "chore: vendor project frontend skills"
```

Expected: 生成一个只包含前端技能安装和来源清单的提交。

### Task 2: 将前端技能写入项目规范

**Files:**
- Modify: `AGENTS.md`

**Interfaces:**
- Consumes: Task 1 创建的 `.agents/skills/<name>/SKILL.md`。
- Produces: 项目级前端技能选择和使用规则。

- [ ] **Step 1: 运行文档检查，确认规范尚未登记前端技能**

```bash
test "$(rg -c '^## Frontend Skills$' AGENTS.md || true)" = "0"
```

Expected: PASS。

- [ ] **Step 2: 在 `AGENTS.md` 增加 `Frontend Skills` 小节**

小节必须列出：

- `frontend-design`：用户界面视觉方向与设计质量。
- `web-design-guidelines`：Web 界面规范、无障碍和交互审查。
- `react-best-practices`：React 性能和数据获取约束。
- `composition-patterns`：组件组合和状态边界。
- `webapp-testing`：Playwright 功能与视觉验收。
- Anthropic 提交 `6e83444ffacecd38b93d1be8381967de84a427f6`。
- Vercel 提交 `5a37a6329fbad3666c3207392a6a7c0110e92efb`。

- [ ] **Step 3: 验证登记内容**

```bash
rg -n '^## Frontend Skills$|frontend-design|web-design-guidelines|react-best-practices|composition-patterns|webapp-testing|6e83444ffacecd38b93d1be8381967de84a427f6|5a37a6329fbad3666c3207392a6a7c0110e92efb' AGENTS.md
```

Expected: 输出包含小节标题、五个技能名和两个提交哈希。

- [ ] **Step 4: 提交项目规范更新**

```bash
git add AGENTS.md
git commit -m "docs: register project frontend skills"
```

Expected: 生成一个只包含 `AGENTS.md` 更新的提交。

### Task 3: 验证项目级隔离和技能发现

**Files:**
- Test: `.agents/skills/**/SKILL.md`
- Test: `AGENTS.md`

**Interfaces:**
- Consumes: Task 1 和 Task 2 的安装及规范文件。
- Produces: 可重复执行的隔离与发现验证结果。

- [ ] **Step 1: 验证技能总数为 20**

```bash
test "$(find .agents/skills -name SKILL.md | wc -l | tr -d ' ')" = "20"
```

Expected: PASS，十五个 Superpowers 技能加五个前端技能。

- [ ] **Step 2: 验证五个技能位于一级项目技能目录**

```bash
for skill in frontend-design web-design-guidelines react-best-practices composition-patterns webapp-testing; do
  test -f ".agents/skills/$skill/SKILL.md"
done
```

Expected: PASS。

- [ ] **Step 3: 验证没有写入全局技能目录**

```bash
for skill in frontend-design web-design-guidelines react-best-practices composition-patterns webapp-testing; do
  test ! -e "/root/.codex/skills/$skill"
  test ! -e "/root/.agents/skills/$skill"
done
```

Expected: PASS。

- [ ] **Step 4: 验证 Git 工作区干净且无空白错误**

```bash
git diff --check
git status --short
```

Expected: `git diff --check` 无输出；`git status --short` 无未提交变更。

- [ ] **Step 5: 在新 Codex 会话确认五个技能可被发现**

Expected: 技能清单包含 `frontend-design`、`web-design-guidelines`、
`react-best-practices`、`composition-patterns` 和 `webapp-testing`。
