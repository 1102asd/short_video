import { describe, expect, it } from "vitest";

import {
  defaultProtocolForCapability,
  formatDuration,
  groupProviderConfigs,
  groupModels,
  nextAction,
  protocolLabel,
  protocolOptionsForCapability,
  providerGroupKey,
  statusLabel
} from "./utils";

describe("formatDuration", () => {
  it("formats short video durations as minutes and seconds", () => {
    expect(formatDuration(6)).toBe("0:06");
    expect(formatDuration(95)).toBe("1:35");
  });
});

describe("status helpers", () => {
  it("maps every production stage to a readable next action", () => {
    expect(statusLabel("story_ready")).toBe("故事已就绪");
    expect(nextAction("visuals_ready")).toBe("生成旁白和字幕");
  });
});

describe("groupModels", () => {
  it("keeps capabilities separate", () => {
    const grouped = groupModels([
      {
        id: "mock-text",
        capability: "text",
        provider: "mock",
        display_name: "离线文本",
        protocol: "local",
        available: true,
        model: null,
        is_default: true
      },
      {
        id: "mock-image",
        capability: "image",
        provider: "mock",
        display_name: "离线图片",
        protocol: "local",
        available: true,
        model: null,
        is_default: true
      }
    ]);
    expect(grouped.text).toHaveLength(1);
    expect(grouped.image).toHaveLength(1);
    expect(grouped.video).toHaveLength(0);
  });
});

describe("provider groups", () => {
  it("keeps legacy routes in singleton groups", () => {
    expect(providerGroupKey({ id: "old-route", group_id: null })).toBe(
      "old-route"
    );
    expect(providerGroupKey({ id: "new-route", group_id: "supplier-1" })).toBe(
      "supplier-1"
    );
  });

  it("chooses a usable protocol for each capability", () => {
    expect(
      defaultProtocolForCapability("text", "https://api.anthropic.com/v1")
    ).toBe("anthropic_messages");
    expect(defaultProtocolForCapability("image")).toBe("openai_images");
    expect(defaultProtocolForCapability("speech")).toBe("openai_speech");
    expect(defaultProtocolForCapability("video")).toBe("custom_video");
  });

  it("aggregates every capability route under its supplier", () => {
    const shared = {
      group_id: "supplier-1",
      vendor: "openai",
      display_name: "OpenAI",
      base_url: "https://api.openai.com/v1",
      has_api_key: true,
      headers_json: "{}",
      options_json: "{}",
      enabled: true,
      is_default: false,
      created_at: "2026-12-08T00:00:00Z",
      updated_at: "2026-12-08T00:00:00Z"
    };
    const groups = groupProviderConfigs([
      {
        ...shared,
        id: "text-route",
        capability: "text",
        protocol: "openai_chat",
        model: "gpt-4.1"
      },
      {
        ...shared,
        group_id: "supplier-2",
        id: "mock-image",
        capability: "image",
        protocol: "mock",
        model: null
      },
      {
        ...shared,
        id: "image-route",
        capability: "image",
        protocol: "openai_images",
        model: "gpt-image-1"
      }
    ]);

    expect(groups).toHaveLength(2);
    expect(groups[0].map((provider) => provider.id)).toEqual([
      "text-route",
      "image-route"
    ]);
    expect(groups[1].map((provider) => provider.id)).toEqual(["mock-image"]);
  });
});

describe("protocol labels", () => {
  it("names Chat, image recognition, image generation, speech, and video", () => {
    expect(protocolLabel("openai_chat")).toBe("Chat 补全");
    expect(protocolLabel("openai_vision")).toBe("图片识别");
    expect(protocolLabel("openai_images")).toBe("生图");
    expect(protocolLabel("openai_speech")).toBe("语音合成");
    expect(protocolLabel("custom_video")).toBe("自定义视频");
  });

  it("only offers protocols compatible with a capability", () => {
    expect(
      protocolOptionsForCapability("image").map((option) => option.value)
    ).toEqual(["mock", "openai_images"]);
    expect(
      protocolOptionsForCapability("text").map((option) => option.value)
    ).toEqual([
      "mock",
      "openai_chat",
      "anthropic_messages",
      "gemini_generate_content"
    ]);
    expect(
      protocolOptionsForCapability("vision").map((option) => option.value)
    ).toEqual([
      "mock",
      "openai_vision",
      "anthropic_messages",
      "gemini_generate_content"
    ]);
    expect(
      protocolOptionsForCapability("speech").map((option) => option.value)
    ).toEqual(["mock", "openai_speech"]);
    expect(
      protocolOptionsForCapability("video").map((option) => option.value)
    ).toEqual(["mock", "happywan", "custom_video"]);
    expect(
      protocolOptionsForCapability("text").map((option) => option.value)
    ).not.toContain("openai_images");
  });
});
