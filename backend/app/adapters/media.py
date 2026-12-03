from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import random
import shutil
import subprocess
import sys
import wave
from dataclasses import dataclass
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageFilter

from app.adapters.base import ModelRequestError, ModelUnavailableError


@dataclass(slots=True)
class ImageRequest:
    prompt: str
    output_path: Path
    width: int
    height: int
    ordinal: int


@dataclass(slots=True)
class SpeechRequest:
    text: str
    output_path: Path
    voice: str = "alloy"
    speed: float = 1.0


@dataclass(slots=True)
class MediaResult:
    path: Path
    duration: float | None = None
    notice: str | None = None


def estimate_speech_duration(text: str) -> float:
    visible = "".join(char for char in text if not char.isspace())
    return round(max(2.4, min(12.0, len(visible) / 4.2)), 2)


def probe_duration(path: Path) -> float:
    ffprobe = Path(sys.prefix) / "bin" / "ffprobe"
    result = subprocess.run(
        [
            str(ffprobe),
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return round(float(json.loads(result.stdout)["format"]["duration"]), 2)


class MockImageModel:
    def generate_image(self, request: ImageRequest) -> MediaResult:
        request.output_path.parent.mkdir(parents=True, exist_ok=True)
        seed = int(hashlib.sha256(request.prompt.encode("utf-8")).hexdigest()[:12], 16)
        rand = random.Random(seed + request.ordinal)
        width, height = request.width, request.height
        palettes = [
            ((11, 22, 35), (57, 82, 99), (225, 146, 82)),
            ((22, 18, 27), (81, 55, 48), (229, 173, 96)),
            ((9, 28, 35), (31, 84, 90), (218, 187, 116)),
            ((23, 22, 35), (54, 66, 91), (205, 105, 77)),
        ]
        top, bottom, accent = palettes[(request.ordinal - 1) % len(palettes)]
        image = Image.new("RGB", (width, height), top)
        draw = ImageDraw.Draw(image)
        for y in range(height):
            ratio = y / max(1, height - 1)
            color = tuple(int(top[i] * (1 - ratio) + bottom[i] * ratio) for i in range(3))
            draw.line((0, y, width, y), fill=color)

        horizon = int(height * rand.uniform(0.53, 0.68))
        glow_x = int(width * rand.uniform(0.28, 0.72))
        glow_y = int(height * rand.uniform(0.28, 0.46))
        glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        glow_draw = ImageDraw.Draw(glow)
        for radius in range(int(width * 0.42), 0, -8):
            alpha = int(3 + (1 - radius / (width * 0.42)) * 5)
            glow_draw.ellipse(
                (
                    glow_x - radius,
                    glow_y - radius,
                    glow_x + radius,
                    glow_y + radius,
                ),
                fill=(*accent, alpha),
            )
        glow = glow.filter(ImageFilter.GaussianBlur(width // 30))
        image = Image.alpha_composite(image.convert("RGBA"), glow)
        draw = ImageDraw.Draw(image)

        draw.ellipse(
            (
                glow_x - width * 0.055,
                glow_y - width * 0.055,
                glow_x + width * 0.055,
                glow_y + width * 0.055,
            ),
            fill=(245, 214, 159),
        )
        for layer in range(3):
            base_y = horizon + layer * height * 0.035
            points = [(0, height)]
            step = max(20, width // 9)
            for x in range(0, width + step, step):
                wave = math.sin((x / width) * math.pi * (2.0 + layer) + seed % 7)
                points.append(
                    (
                        x,
                        base_y
                        - height * (0.09 - layer * 0.018)
                        - wave * height * (0.035 + layer * 0.012),
                    )
                )
            points.append((width, height))
            fill = (
                max(8, top[0] - layer * 2),
                max(12, top[1] - layer * 2),
                max(18, top[2] - layer * 2),
            )
            draw.polygon(points, fill=fill)

        for _ in range(90):
            x = rand.randint(0, width)
            y = rand.randint(0, int(height * 0.55))
            alpha = rand.randint(40, 150)
            radius = rand.choice((1, 1, 1, 2))
            draw.ellipse((x, y, x + radius, y + radius), fill=(235, 226, 203, alpha))

        lantern_x = int(width * rand.uniform(0.2, 0.8))
        lantern_y = int(height * rand.uniform(0.66, 0.78))
        for radius in range(int(width * 0.12), 0, -4):
            alpha = int(2 + (1 - radius / (width * 0.12)) * 7)
            draw.ellipse(
                (
                    lantern_x - radius,
                    lantern_y - radius,
                    lantern_x + radius,
                    lantern_y + radius,
                ),
                fill=(*accent, alpha),
            )
        draw.rounded_rectangle(
            (
                lantern_x - width * 0.012,
                lantern_y - width * 0.018,
                lantern_x + width * 0.012,
                lantern_y + width * 0.018,
            ),
            radius=max(2, width // 80),
            fill=(255, 209, 130),
        )
        noise = Image.effect_noise((width, height), 26).convert("L")
        image = Image.composite(
            Image.new("RGB", (width, height), (235, 225, 205)),
            image.convert("RGB"),
            noise.point(lambda value: int(value * 0.055)),
        )
        image.save(request.output_path, format="PNG", optimize=True)
        return MediaResult(path=request.output_path)


class MockSpeechModel:
    def synthesize(self, request: SpeechRequest) -> MediaResult:
        request.output_path.parent.mkdir(parents=True, exist_ok=True)
        voice_binary = shutil.which("espeak-ng") or shutil.which("espeak")
        if voice_binary:
            try:
                subprocess.run(
                    [
                        voice_binary,
                        "-v",
                        "cmn",
                        "-s",
                        "150",
                        "-w",
                        str(request.output_path),
                        request.text,
                    ],
                    check=True,
                    capture_output=True,
                    timeout=30,
                )
                return MediaResult(
                    path=request.output_path,
                    duration=probe_duration(request.output_path),
                )
            except (OSError, subprocess.SubprocessError):
                pass

        duration = estimate_speech_duration(request.text)
        sample_rate = 22050
        frames = int(duration * sample_rate)
        with wave.open(str(request.output_path), "wb") as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(sample_rate)
            audio.writeframes(b"\x00\x00" * frames)
        return MediaResult(
            path=request.output_path,
            duration=duration,
            notice="离线环境缺少中文语音引擎，已生成静音旁白轨",
        )


class OpenAICompatibleImageModel:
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

    def generate_image(self, request: ImageRequest) -> MediaResult:
        if not self.available:
            raise ModelUnavailableError("OpenAI 兼容图片模型未配置完整")
        try:
            with httpx.Client(timeout=180) as client:
                response = client.post(
                    f"{self.base_url}/images/generations",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        **self.headers,
                    },
                    json={
                        "model": self.model,
                        "prompt": request.prompt,
                        "size": self.options.get("size", "1024x1536"),
                    },
                )
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ModelRequestError(f"图片模型请求失败：{exc}") from exc

        item = response.json()["data"][0]
        request.output_path.parent.mkdir(parents=True, exist_ok=True)
        if item.get("b64_json"):
            request.output_path.write_bytes(base64.b64decode(item["b64_json"]))
        else:
            with httpx.Client(timeout=120) as client:
                media = client.get(item["url"])
                media.raise_for_status()
                request.output_path.write_bytes(media.content)
        image = Image.open(request.output_path).convert("RGB")
        image = image.resize((request.width, request.height), Image.Resampling.LANCZOS)
        image.save(request.output_path, format="PNG")
        return MediaResult(path=request.output_path)


class OpenAICompatibleSpeechModel:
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

    def synthesize(self, request: SpeechRequest) -> MediaResult:
        if not self.available:
            raise ModelUnavailableError("OpenAI 兼容配音模型未配置完整")
        try:
            with httpx.Client(timeout=180) as client:
                response = client.post(
                    f"{self.base_url}/audio/speech",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        **self.headers,
                    },
                    json={
                        "model": self.model,
                        "voice": self.options.get("voice", request.voice),
                        "input": request.text,
                        "response_format": "mp3",
                        "speed": request.speed,
                    },
                )
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ModelRequestError(f"配音模型请求失败：{exc}") from exc

        request.output_path.parent.mkdir(parents=True, exist_ok=True)
        request.output_path.write_bytes(response.content)
        return MediaResult(
            path=request.output_path,
            duration=probe_duration(request.output_path),
        )
