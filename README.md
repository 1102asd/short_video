# 幕间

通用的 AI 短视频生成与剪辑平台。项目不限定内容类型，故事、口播、产品介绍、
知识分享和 Vlog 都从同一个素材库与多轨时间轴开始。

## 通用能力

- 空白项目、上传素材和 AI 生成素材。
- 图片、视频、音频素材库。
- 主视频轨、文字轨、音频轨时间轴。
- 片段移动、裁剪、分割、复制和删除。
- 单张图片、单段旁白生成，以及任意主题的首版自动剪辑。
- 大纲、关键人物、关键事件的跨平台检索和资料驱动成片。
- Playwright 浏览器会话管理，支持保存平台 Cookies 登录状态。
- 9:16、16:9、1:1 画布。
- 文字按时间烧录，主视频轨与音频轨导出 MP4。
- 文本、图片、视频、配音四类模型能力。
- 无密钥时使用离线 Mock 引擎。

故事讲解保留为一种生成模板，不再是产品结构。

## 技术栈

- 前端：React 18、TypeScript、Vite 4
- 后端：Python 3.12、FastAPI、SQLAlchemy、SQLite
- 媒体：FFmpeg、Pillow
- 环境：Conda 环境 `short_video`

## 启动

```bash
conda env create -f environment.yml
cd frontend && npm install
cd ..
./scripts/dev.sh
```

- 创作台：<http://127.0.0.1:5173>
- API 文档：<http://127.0.0.1:8000/docs>

默认监听 `0.0.0.0`，也可通过服务器 IP 访问：

```text
http://<服务器IP>:5173
```

自定义监听地址和端口：

```bash
SHORT_VIDEO_HOST=0.0.0.0 \
SHORT_VIDEO_FRONTEND_PORT=5173 \
SHORT_VIDEO_BACKEND_PORT=8000 \
./scripts/dev.sh
```

首次启动会创建一个“雨夜城市”通用示例项目，包含主视频轨、文字轨和音频轨。

## 编辑流程

1. 新建空白项目，或使用示例项目。
2. 上传本地图片、视频、音频，或输入提示词生成素材。
3. 点击素材右上角加号加入主视频轨或音频轨。
4. 在时间轴拖动片段，在右侧检查器调整开始时间、时长、入点、文字和音量。
5. 用“分割”“复制”“删除”继续剪辑。
6. 导出当前时间轴。

“生成首版”会把任意主题拆成镜头、图片、旁白和文字片段，直接写入时间轴，
之后可以继续逐段修改。

## 检索成片

左侧“跨平台检索”支持输入大纲、关键人物和关键事件，选择 YouTube、TikTok、
抖音、X、微博、小红书或示例检索平台。平台数据通过 Playwright 浏览器会话获取，
不使用平台大模型 API。

- 平台需要登录时，在“平台登录状态”中导入 Playwright `storage_state` JSON。
- 需要代理时，在检索面板填写 Playwright 网络代理地址，例如
  `http://proxy-host:7899`，设置保存在服务端数据库。
- 检索结果带有平台、作者、标题、摘要和原始链接。
- 选择最多 8 条资料后，系统生成图片、旁白、字幕和引用文字，并自动写入时间轴。
- 当前内置“示例检索”，没有外部网络或登录态时也能完整验证流程。

Playwright 仍然会受到平台登录、验证码、风控和页面结构变化影响。平台连接器失败时
会返回错误，不会伪造检索结果。

## 真实模型

模型不再依赖启动环境变量。右上角“模型能力”打开配置面板，可以添加多个厂商：

- 文本：`openai_chat`、`anthropic_messages`、`gemini_generate_content`
- 图片识别：`openai_vision`、`anthropic_messages`、`gemini_generate_content`
- 图片：`openai_images`
- 配音：`openai_speech`
- 视频：`custom_video` 配置入口

每个供应商共享 Base URL、API Key、请求头和扩展参数，并可同时启用 Chat 文本、
图片识别、生图、配音和视频中的任意几种能力。每种能力独立选择协议和模型，也可以分别设为该
能力的默认模型。
模型配置分为“模型厂商”和“各功能默认使用模型”两个子页，协议下拉框会区分
Chat、图片识别、生图、语音合成和视频等类型。
API Key 使用服务端本地密钥加密后写入 SQLite，查询接口只返回“是否已配置”，
不会把明文密钥发回浏览器。

DeepSeek、通义、Moonshot、OpenRouter、自建网关等 OpenAI 兼容供应商，可以选择
`openai_chat` 并填写各自的 Base URL 和模型名。可以同时保存多个厂商，并把其中一个
设为某类能力的默认模型。

## 测试

```bash
conda run -n short_video pytest backend/tests -q
cd frontend && npm test && npm run build
./scripts/e2e.sh
```

端到端脚本会启动真实前后端，用 Chrome 验证上传、素材入库、文字片段、成片导出、
长标题、桌面和 390px 布局。截图输出到 `output/playwright/`。

## 当前边界

- 单机个人使用，无登录和团队协作。
- 叠加轨数据已保留，但首版渲染只处理主视频轨、文字轨和音频轨。
- 真实生成质量取决于所接入模型。
- 如果系统有 `espeak` / `espeak-ng`，Mock 旁白会尝试生成语音；否则使用静音轨并
  在任务消息中提示。
