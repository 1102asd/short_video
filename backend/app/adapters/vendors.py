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


def _story_prompt(request: StoryRequest) -> str:
    scene_count = 8 if request.target_duration <= 120 else 10
    return (
        "你是短视频导演。只输出 JSON，不要 Markdown。结构为："
        '{"summary":"", "character_bible":"", "style_prompt":"", '
        '"scenes":[{"narration":"", "image_prompt":"", "duration":6, "transition":"push"}]}。'
        f"生成 {scene_count} 个镜头，总时长约 {request.target_duration} 秒。"
        "每个画面提示词复用相同主体和画风。"
        f"主题：{request.premise}。类型：{request.genre}。语气：{request.tone}。"
    )


def _parse_story(content: str) -> StoryDraft:
    match = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", content, flags=re.DOTALL)
    data = json.loads(match.group(1) if match else content)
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
        raise ModelRequestError("模型没有返回镜头")
    return StoryDraft(
        summary=data.get("summary", ""),
        character_bible=data.get("character_bible", ""),
        style_prompt=data.get("style_prompt", ""),
        scenes=scenes,
    )


class AnthropicTextModel:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        headers: dict[str, str] | None = None,
        options: dict | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.headers = headers or {}
        self.options = options or {}

    @property
    def available(self) -> bool:
        return bool(self.base_url and self.api_key and self.model)

    def generate_story(self, request: StoryRequest) -> StoryDraft:
        if not self.available:
            raise ModelUnavailableError("Anthropic 模型配置不完整")
        try:
            with httpx.Client(timeout=120) as client:
                response = client.post(
                    f"{self.base_url}/messages",
                    headers={
                        "x-api-key": self.api_key,
                        "anthropic-version": "2023-06-01",
                        **self.headers,
                    },
                    json={
                        "model": self.model,
                        "max_tokens": int(self.options.get("max_tokens", 4096)),
                        "messages": [{"role": "user", "content": _story_prompt(request)}],
                    },
                )
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ModelRequestError(f"Anthropic 请求失败：{exc}") from exc
        blocks = response.json().get("content", [])
        content = "".join(block.get("text", "") for block in blocks if block.get("type") == "text")
        return _parse_story(content)


class GeminiTextModel:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        headers: dict[str, str] | None = None,
        options: dict | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.headers = headers or {}
        self.options = options or {}

    @property
    def available(self) -> bool:
        return bool(self.base_url and self.api_key and self.model)

    def generate_story(self, request: StoryRequest) -> StoryDraft:
        if not self.available:
            raise ModelUnavailableError("Gemini 模型配置不完整")
        try:
            with httpx.Client(timeout=120) as client:
                response = client.post(
                    f"{self.base_url}/models/{self.model}:generateContent",
                    params={"key": self.api_key},
                    headers=self.headers,
                    json={
                        "contents": [{"parts": [{"text": _story_prompt(request)}]}],
                        "generationConfig": {"responseMimeType": "application/json"},
                    },
                )
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ModelRequestError(f"Gemini 请求失败：{exc}") from exc
        parts = (
            response.json()
            .get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [])
        )
        return _parse_story("".join(part.get("text", "") for part in parts))
