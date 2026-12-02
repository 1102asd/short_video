# 幕间

面向个人创作者的 AI 故事短视频创作台，首版专注抖音竖屏故事讲解视频。

用户输入一个故事方向，平台生成故事、分镜、画面、旁白、字幕，并导出 MP4。
没有模型密钥时，项目内置离线 Mock 引擎，可以直接体验完整流程。

## 功能

- 中文故事和 8 到 12 个镜头分镜。
- 统一人物设定、画风和镜头提示词。
- 9:16 图片分镜与轻推近、淡入、横移预览。
- 单镜头旁白、提示词、时长和运动方式编辑。
- 镜头编辑后自动使配音、字幕和成片失效。
- 异步生成任务和刷新恢复。
- FFmpeg 合成 H.264 + AAC 竖屏 MP4，并烧录中文字幕。
- 文本、图片、视频、配音四类模型能力清单。
- 离线 Mock、OpenAI 兼容文本/图片/配音适配器。

## 项目结构

```text
backend/   FastAPI、SQLite、模型适配器、任务和渲染
frontend/  React 18、TypeScript、Vite 4 创作工作台
docs/      产品设计与实施计划
scripts/   本地启动和浏览器验收
storage/   本地项目、图片、音频和成片
```

## 环境

- Python 3.12 Conda 环境 `short_video`
- FFmpeg（由 Conda 环境安装）
- Node.js 16+

```bash
conda env create -f environment.yml
cd frontend
npm install
```

## 启动

```bash
./scripts/dev.sh
```

打开：

- 创作台：<http://127.0.0.1:5173>
- API 文档：<http://127.0.0.1:8000/docs>

首次启动会创建一个“雾海灯塔”示例项目，包含镜头、画面和示例旁白轨。

也可以分别启动：

```bash
conda run -n short_video uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend
npm run dev
```

## 测试

```bash
conda run -n short_video pytest backend/tests -q
cd frontend && npm test && npm run build
```

浏览器验收会显式启动和停止本地服务，并使用系统 Chrome：

```bash
./scripts/e2e.sh
```

截图输出到 `output/playwright/`。

## 真实模型

所有密钥只从后端环境变量读取。

```bash
export OPENAI_API_KEY="..."
export OPENAI_BASE_URL="https://api.openai.com/v1"
export OPENAI_TEXT_MODEL="gpt-4.1-mini"
export OPENAI_IMAGE_MODEL="gpt-image-1"
export OPENAI_SPEECH_MODEL="gpt-4o-mini-tts"
```

兼容 OpenAI Chat Completions、Images 和 Audio Speech 协议的供应商只需替换
`OPENAI_BASE_URL` 和模型名。视频能力已保留统一适配接口，首版 UI 中显示
但未接具体供应商。

页面右上角的“模型能力”面板可以选择每类能力实际使用的模型。默认使用离线
Mock；配置了真实供应商后，可切换文本、图片和配音模型。

## 离线说明

Mock 配音会优先探测系统中的 `espeak` / `espeak-ng`；不可用时使用等长静音轨，
并在任务消息中明确提示。字幕和时间轴始终正常生成。配置真实配音模型后会使用
可听旁白。浏览器中的旁白音频控件会显示对应镜头音轨。

## 首版边界

- 单机个人使用，不包含登录、团队和付费。
- 图片分镜加轻动效，不生成每镜头 AI 视频。
- 不做专业多轨剪辑和背景音乐。
- 角色一致性通过统一人物设定和画风提示词保证，不承诺像素级一致。
