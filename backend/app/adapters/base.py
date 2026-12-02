from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(slots=True)
class StoryRequest:
    title: str
    premise: str
    genre: str
    tone: str
    target_duration: int


@dataclass(slots=True)
class StorySceneDraft:
    narration: str
    image_prompt: str
    duration: float
    transition: str = "push"


@dataclass(slots=True)
class StoryDraft:
    summary: str
    character_bible: str
    style_prompt: str
    scenes: list[StorySceneDraft] = field(default_factory=list)


class StoryModel(Protocol):
    def generate_story(self, request: StoryRequest) -> StoryDraft: ...


class ModelUnavailableError(RuntimeError):
    pass


class ModelRequestError(RuntimeError):
    pass
