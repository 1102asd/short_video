import { describe, expect, it } from "vitest";

import { formatDuration, groupModels, nextAction, statusLabel } from "./utils";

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
