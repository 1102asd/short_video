import { describe, expect, it } from "vitest";

import {
  defaultProtocolForCapability,
  formatDuration,
  groupModels,
  nextAction,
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
});
