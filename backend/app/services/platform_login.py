from __future__ import annotations

import threading
import time
import uuid
from pathlib import Path

from app.services.research import session_path

LOGIN_URLS = {
    "xiaohongshu": "https://www.xiaohongshu.com/login",
    "douyin": "https://www.douyin.com/",
    "tiktok": "https://www.tiktok.com/login",
    "weibo": "https://passport.weibo.com/sso/signin",
    "x": "https://x.com/i/flow/login",
}

SESSION_COOKIE = {
    "xiaohongshu": "web_session",
    "douyin": "sessionid",
    "tiktok": "sessionid",
    "weibo": "SUB",
    "x": "auth_token",
}

PROBE_URLS = {
    "xiaohongshu": "https://www.xiaohongshu.com/explore",
    "douyin": "https://www.douyin.com/jingxuan",
}

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/134.0.0.0 Safari/537.36"
)

_SESSIONS: dict[str, "LoginFlow"] = {}
_LOCK = threading.Lock()


class LoginFlow:
    def __init__(self, settings, platform: str, proxy_url: str | None):
        self.settings = settings
        self.platform = platform
        self.proxy_url = proxy_url
        self.id = uuid.uuid4().hex
        self.status = "starting"
        self.error: str | None = None
        self.qr_path = settings.storage_dir / "login_qr" / f"{self.id}.png"
        self.updated = time.time()

    def start(self) -> None:
        thread = threading.Thread(target=self._run, daemon=True)
        thread.start()

    def _run(self) -> None:
        from playwright.sync_api import sync_playwright

        self.qr_path.parent.mkdir(parents=True, exist_ok=True)
        launch = {
            "executable_path": "/usr/bin/google-chrome",
            "headless": True,
            "args": ["--no-sandbox", "--disable-dev-shm-usage"],
        }
        if self.proxy_url:
            server = (
                self.proxy_url
                if "://" in self.proxy_url
                else f"http://{self.proxy_url}"
            )
            launch["proxy"] = {"server": server}
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(**launch)
            context = browser.new_context(
                user_agent=USER_AGENT,
                locale="zh-CN",
                viewport={"width": 520, "height": 760},
            )
            page = context.new_page()
            try:
                page.goto(
                    LOGIN_URLS[self.platform],
                    wait_until="domcontentloaded",
                    timeout=60_000,
                )
            except Exception as exc:
                self.status = "failed"
                self.error = str(exc)[:200]
                browser.close()
                return
            self.status = "waiting"
            deadline = time.time() + 300
            while time.time() < deadline:
                try:
                    page.screenshot(path=str(self.qr_path), full_page=False)
                except Exception:
                    pass
                self.updated = time.time()
                cookies = _cookie_map(context)
                if _is_logged_in(self.platform, cookies, page.url):
                    probe = PROBE_URLS.get(self.platform)
                    if probe:
                        try:
                            page.goto(probe, timeout=30_000)
                            page.wait_for_timeout(2500)
                            cookies = _cookie_map(context)
                        except Exception:
                            pass
                    if _is_logged_in(self.platform, cookies, page.url):
                        try:
                            context.storage_state(
                                path=str(session_path(self.settings, self.platform))
                            )
                            self.status = "logged_in"
                            break
                        except Exception as exc:
                            self.status = "failed"
                            self.error = str(exc)[:200]
                            break
                page.wait_for_timeout(2000)
            else:
                self.status = "expired"
            try:
                browser.close()
            except Exception:
                pass

    def snapshot(self) -> dict:
        return {
            "status": self.status,
            "error": self.error,
            "qr_url": (
                f"/api/research/platforms/{self.platform}/login/{self.id}/qr"
                if self.qr_path.exists()
                else None
            ),
        }


def start_login(settings, platform: str, proxy_url: str | None) -> LoginFlow:
    if platform not in LOGIN_URLS:
        raise ValueError("该平台暂不支持扫码登录")
    with _LOCK:
        for session_id, flow in list(_SESSIONS.items()):
            if flow.status in {"logged_in", "expired", "failed"} and (
                time.time() - flow.updated > 120
            ):
                _SESSIONS.pop(session_id, None)
        flow = LoginFlow(settings, platform, proxy_url)
        _SESSIONS[flow.id] = flow
    flow.start()
    return flow


def _cookie_map(context) -> dict[str, str]:
    return {
        cookie["name"]: cookie["value"] for cookie in context.cookies()
    }


def _is_logged_in(
    platform: str, cookies: dict[str, str], page_url: str = ""
) -> bool:
    value = cookies.get(SESSION_COOKIE[platform])
    if not value:
        return False
    if platform == "xiaohongshu":
        # XHS drops a visitor web_session immediately; real logins also add
        # an SSO or user-id cookie.
        if cookies.get("customer-sso-sid") or cookies.get("access-token"):
            return True
        if any(name.startswith("x-user-id-") for name in cookies):
            return True
        # A confirmed scan navigates away from the login page; anonymous
        # visitors stay there.
        return bool(page_url) and "/login" not in page_url
    return True


def get_login(session_id: str) -> LoginFlow | None:
    with _LOCK:
        return _SESSIONS.get(session_id)
