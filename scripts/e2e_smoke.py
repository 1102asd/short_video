from __future__ import annotations

import json
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output" / "playwright"
OUTPUT.mkdir(parents=True, exist_ok=True)


def assert_no_horizontal_overflow(page, label: str, viewport_width: int) -> None:
    metrics = page.evaluate(
        """() => ({
          scrollWidth: document.documentElement.scrollWidth,
          clientWidth: document.documentElement.clientWidth
        })"""
    )
    assert metrics["clientWidth"] <= viewport_width + 1, (
        f"{label} viewport expands: {metrics}"
    )
    assert metrics["scrollWidth"] <= metrics["clientWidth"] + 1, (
        f"{label} horizontally overflows: {metrics}"
    )
    for selector in (".app-header", ".canvas-frame", ".timeline-panel"):
        box = page.locator(selector).first.bounding_box()
        assert box is not None
        assert box["x"] >= -1
        assert box["x"] + box["width"] <= metrics["clientWidth"] + 1


def main() -> None:
    console_errors: list[str] = []
    page_errors: list[str] = []
    upload_path = Path("/tmp/mujian-e2e-upload.png")
    Image.new("RGB", (96, 128), (45, 80, 120)).save(upload_path)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path="/usr/bin/google-chrome",
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        desktop = browser.new_context(viewport={"width": 1440, "height": 900})
        page = desktop.new_page()
        page.on(
            "console",
            lambda message: console_errors.append(message.text)
            if message.type == "error"
            else None,
        )
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.goto("http://127.0.0.1:5173", wait_until="domcontentloaded")
        page.get_by_text("素材库", exact=True).wait_for()
        assert_no_horizontal_overflow(page, "desktop", 1440)
        page.screenshot(path=str(OUTPUT / "desktop-editor.png"), full_page=True)

        page.get_by_role("tab", name="模型配置", exact=True).click()
        page.get_by_role("heading", name="模型配置", exact=True).wait_for()
        page.get_by_role("button", name="添加供应商", exact=True).click()
        page.locator("#provider-name").fill("E2E OpenAI")
        page.locator("#provider-vendor").fill("openai")
        page.locator("#provider-base-url").fill("https://api.openai.com/v1")
        page.get_by_role("checkbox", name="生图", exact=True).check()
        page.get_by_role("checkbox", name="配音", exact=True).check()
        page.locator("#provider-model-text").fill("e2e-chat-model")
        page.locator("#provider-model-image").fill("e2e-image-model")
        page.locator("#provider-model-speech").fill("e2e-speech-model")
        page.locator("#provider-api-key").fill("sk-e2e-secret")
        page.get_by_role("button", name="保存供应商", exact=True).click()
        page.get_by_text("E2E OpenAI", exact=True).first.wait_for()
        assert page.get_by_text("E2E OpenAI", exact=True).count() == 1
        page.get_by_role(
            "tab", name="各功能默认使用模型", exact=True
        ).click()
        assert (
            page.locator("#default-model-text option")
            .filter(has_text="e2e-chat-model")
            .count()
            == 1
        )
        image_options = page.locator("#default-model-image option")
        image_value = ""
        for index in range(image_options.count()):
            option = image_options.nth(index)
            if "e2e-image-model" in (option.text_content() or ""):
                image_value = option.get_attribute("value") or ""
                break
        assert image_value
        page.locator("#default-model-image").select_option(image_value)
        page.get_by_text("生图默认模型已切换为", exact=False).wait_for()
        providers = page.evaluate(
            "async () => (await fetch('/api/providers')).json()"
        )
        image_default = next(
            item
            for item in providers
            if item["capability"] == "image" and item["is_default"]
        )
        assert image_default["display_name"] == "E2E OpenAI"
        page.get_by_role("tab", name="编辑", exact=True).click()

        page.get_by_role("tab", name="获取资料", exact=True).click()
        page.get_by_role("heading", name="跨平台检索成片").wait_for()
        page.locator(".session-manager summary").click()
        page.locator(".cookie-editor textarea").fill(
            json.dumps(
                {
                    "cookies": [
                        {
                            "name": "SID",
                            "value": "demo",
                            "domain": ".youtube.com",
                            "path": "/",
                        },
                        {
                            "name": "sessionid",
                            "value": "demo",
                            "domain": ".tiktok.com",
                            "path": "/",
                        },
                    ],
                    "origins": [],
                }
            )
        )
        page.get_by_role("button", name="分发到各平台", exact=True).click()
        page.get_by_text("已按域名分发", exact=False).wait_for()
        page.locator(".research-platforms label", has_text="YouTube").locator(
            "input"
        ).uncheck()
        page.locator(".research-platforms label", has_text="示例检索").locator(
            "input"
        ).check()
        page.locator("#research-outline").fill(
            "城市交通规划变化，关键人物是规划师和通勤者，关键事件是新地铁开通"
        )
        page.get_by_role("button", name="开始检索", exact=True).click()
        page.locator(".research-source").first.wait_for(timeout=60_000)
        page.screenshot(
            path=str(OUTPUT / "research-results.png"),
            full_page=True,
        )
        page.reload(wait_until="domcontentloaded")
        page.get_by_text("素材库", exact=True).wait_for()
        page.get_by_role("tab", name="获取资料", exact=True).click()
        page.locator(".research-source").first.wait_for(timeout=30_000)
        page.get_by_text("检索记录", exact=True).wait_for()
        page.get_by_role("button", name="根据资料生成视频", exact=True).click()
        page.get_by_text("已根据", exact=False).first.wait_for(timeout=120_000)
        page.get_by_role("tab", name="编辑", exact=True).click()

        page.locator('input[type="file"]').set_input_files(str(upload_path))
        page.get_by_text("mujian-e2e-upload.png", exact=False).wait_for()
        page.get_by_role(
            "button", name="将 mujian-e2e-upload.png 加入时间轴", exact=True
        ).click()
        page.wait_for_timeout(600)

        page.get_by_role("button", name="添加文字", exact=True).click()
        page.wait_for_timeout(600)
        page.get_by_role("button", name="导出成片", exact=True).click()
        page.wait_for_function(
            """() => {
              const link = document.querySelector('a[download]');
              return Boolean(link && link.getAttribute('href'));
            }""",
            timeout=120_000,
        )
        page.wait_for_timeout(800)
        page.screenshot(path=str(OUTPUT / "desktop-rendered.png"), full_page=True)

        projects = page.evaluate(
            "async () => (await fetch('/api/projects')).json()"
        )
        project = projects[0]
        assert project["export_url"]
        download = page.request.get(
            f"http://127.0.0.1:5173{project['export_url']}"
        )
        assert download.ok
        assert len(download.body()) > 10_000

        project_id = project["id"]
        long_title = "通用视频工程与多轨时间轴" * 12
        assert page.request.patch(
            f"http://127.0.0.1:8000/api/projects/{project_id}",
            headers={"Content-Type": "application/json"},
            data=json.dumps({"title": long_title}, ensure_ascii=False),
        ).ok
        page.reload(wait_until="domcontentloaded")
        page.get_by_text("素材库", exact=True).wait_for()
        assert_no_horizontal_overflow(page, "desktop-long-title", 1440)
        assert page.request.patch(
            f"http://127.0.0.1:8000/api/projects/{project_id}",
            headers={"Content-Type": "application/json"},
            data=json.dumps({"title": "雨夜城市"}, ensure_ascii=False),
        ).ok
        desktop.close()

        mobile = browser.new_context(
            viewport={"width": 390, "height": 844},
            is_mobile=True,
            has_touch=True,
        )
        mobile_page = mobile.new_page()
        mobile_page.on(
            "console",
            lambda message: console_errors.append(message.text)
            if message.type == "error"
            else None,
        )
        mobile_page.on("pageerror", lambda error: page_errors.append(str(error)))
        mobile_page.goto("http://127.0.0.1:5173", wait_until="domcontentloaded")
        mobile_page.get_by_text("素材库", exact=True).wait_for()
        assert_no_horizontal_overflow(mobile_page, "mobile", 390)
        mobile_page.screenshot(
            path=str(OUTPUT / "mobile-editor.png"),
            full_page=True,
        )
        mobile_page.get_by_role("tab", name="模型配置", exact=True).click()
        mobile_page.get_by_role(
            "tab", name="各功能默认使用模型", exact=True
        ).click()
        assert mobile_page.locator(".model-default-item").count() == 5
        assert_no_horizontal_overflow(mobile_page, "mobile-model-defaults", 390)
        mobile_page.screenshot(
            path=str(OUTPUT / "mobile-model-defaults.png"),
            full_page=True,
        )
        mobile.close()
        browser.close()

    if page_errors:
        raise AssertionError(f"page errors: {page_errors}")
    relevant_console_errors = [
        error
        for error in console_errors
        if "favicon" not in error.lower()
        and "failed to load resource" not in error.lower()
    ]
    if relevant_console_errors:
        raise AssertionError(f"console errors: {relevant_console_errors}")
    print(f"screenshots: {OUTPUT}")


if __name__ == "__main__":
    main()
