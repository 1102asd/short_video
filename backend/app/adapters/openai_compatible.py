from __future__ import annotations

import json
import re

import httpx

from app.adapters.base import (
    ModelRequestError,
    ModelUnavailableError,
    StoryDraft,
    StoryRequest,
    StorySceneDraft,
)


class OpenAICompatibleTextModel:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        headers: dict[str, str] | None = None,
        options: dict | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.headers = headers or {}
        self.options = options or {}

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def generate_story(self, request: StoryRequest) -> StoryDraft:
        if not self.available:
            raise ModelUnavailableError("OpenAI 兼容文本模型未配置完整")

        scene_count = 8 if request.target_duration <= 120 else 10
        prompt = (
            "你是抖音故事短视频编剧。只输出 JSON，不要 Markdown。结构为："
            '{"summary":"", "character_bible":"", "style_prompt":"", '
            '"scenes":[{"narration":"", "image_prompt":"", "duration":6, "transition":"push"}]}。'
            f"生成 {scene_count} 个镜头，总时长约 {request.target_duration} 秒。"
            "旁白要口语、有悬念；每个画面提示词必须复用相同人物设定和画风。"
            f"标题：{request.title}。类型：{request.genre}。语气：{request.tone}。"
            f"故事方向：{request.premise}。"
        )
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": "你只返回合法 JSON。"},
                {"role": "user", "content": prompt},
            ],
            "response_format": {"type": "json_object"},
            "temperature": float(self.options.get("temperature", 0.8)),
        }
        try:
            with httpx.Client(timeout=90) as client:
                response = client.post(
                    f"{self.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        **self.headers,
                    },
                    json=payload,
                )
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ModelRequestError(f"文本模型请求失败：{exc}") from exc

        content = response.json()["choices"][0]["message"]["content"]
        data = json.loads(self._strip_fence(content))
        scenes = [
            StorySceneDraft(
                narration=item["narration"],
                image_prompt=item["image_prompt"],
                duration=float(item.get("duration", 6)),
                transition=item.get("transition", "push"),
            )
            for item in data["scenes"]
        ]
        if not scenes:
            raise ModelRequestError("文本模型没有返回镜头")
        return StoryDraft(
            summary=data.get("summary", ""),
            character_bible=data.get("character_bible", ""),
            style_prompt=data.get("style_prompt", ""),
            scenes=scenes,
        )

    @staticmethod
    def _strip_fence(value: str) -> str:
        match = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", value, flags=re.DOTALL)
        return match.group(1) if match else value
