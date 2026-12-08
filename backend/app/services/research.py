from __future__ import annotations

import json
import logging
import os
import re
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote_plus

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.adapters.media import ImageRequest, SpeechRequest
from app.adapters.registry import resolve_image_model, resolve_speech_model
from app.models import Asset, Job, Project, ResearchSource, TimelineClip, utcnow
from app.schemas import ResearchPlatformStatus, ResearchSearchRequest
from app.services.jobs import enqueue_job, ensure_current_revision
from app.services.app_settings import get_setting
from app.services.media import _media_url

logger = logging.getLogger(__name__)

PLATFORMS = {
    "youtube": {
        "name": "YouTube",
        "url": "https://www.youtube.com/results?search_query={query}",
        "item": "ytd-video-renderer",
        "link": "a#video-title",
        "title": "#video-title",
        "thumbnail": "img",
        "author": "#channel-name a",
    },
    "tiktok": {
        "name": "TikTok",
        "url": "https://www.tiktok.com/search?q={query}",
        "item": 'div[id^="grid-item-container-"]',
        "link": 'a[href*="/video/"]',
        "title": '[data-e2e="search-card-desc"], img[alt]',
        "thumbnail": "img",
        "author": '[data-e2e="search-card-user-unique-id"]',
        "text_title": True,
    },
    "douyin": {
        "name": "抖音",
        # The search page itself returns a slider captcha, so we load the
        # curated page to get Douyin's signer and call the signed search API.
        "url": "https://www.douyin.com/jingxuan",
        "item": "[data-aweme-id]",
        "link": "",
        "title": "",
        "thumbnail": "img",
        "author": "",
        "feed": True,
    },
    "x": {
        "name": "X",
        "url": "https://x.com/search?q={query}&src=typed_query&f=top",
        "item": 'article[data-testid="tweet"]',
        "link": 'a[href*="/status/"]',
        "title": '[data-testid="tweetText"]',
        "thumbnail": "img",
        "author": '[data-testid="User-Name"]',
    },
    "weibo": {
        "name": "微博",
        "url": (
            "https://m.weibo.cn/search?containerid=100103type%3D1%26q%3D{query}"
        ),
        "item": ".card9",
        "link": "",
        "title": ".weibo-text",
        "thumbnail": "img",
        "author": ".m-text-cut",
        "mobile": True,
    },
    "xiaohongshu": {
        "name": "小红书",
        "url": "https://www.xiaohongshu.com/search_result?keyword={query}&type=51",
        "item": "section.note-item, .note-item",
        "link": 'a[href*="/explore/"], a[href*="/discovery/item/"]',
        "title": ".title, .note-title",
        "thumbnail": "img",
        "author": ".author, .name",
    },
    "mock": {
        "name": "示例检索",
        "url": "",
        "item": "",
        "link": "",
        "title": "",
        "thumbnail": "",
        "author": "",
    },
}

PLATFORM_DOMAINS = {
    "youtube": ("youtube.com", "google.com"),
    "tiktok": ("tiktok.com",),
    "douyin": ("douyin.com",),
    "x": ("x.com", "twitter.com"),
    "weibo": ("weibo.com", "weibo.cn"),
    "xiaohongshu": ("xiaohongshu.com",),
}

DESKTOP_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "Version/17.0 Mobile/15E148 Safari/604.1"
)

ITEM_EXTRACT_JS = """(nodes, selectors) => nodes.slice(0, 80).map((node) => {
    const pick = (selector) => selector ? node.querySelector(selector) : null;
    const linkNode = pick(selectors.link) || node.querySelector('a[href]');
    const titleNode = pick(selectors.title);
    const imageNode = pick(selectors.thumbnail) || node.querySelector('img');
    const authorNode = pick(selectors.author);
    const href = linkNode?.getAttribute('href') || '';
    const textTitle = selectors.text_title
      ? (node.innerText || '').split('\\n').map((line) => line.trim())
          .filter((line) => line && !/^\\d+(\\.\\d+)?[KMB万]?$/.test(line))[0] || ''
      : '';
    return {
      url: href ? new URL(href, location.href).href : '',
      title: (textTitle || titleNode?.getAttribute('title') || titleNode?.textContent || imageNode?.getAttribute('alt') || '').trim(),
      summary: (titleNode?.textContent || node.textContent || '').trim().slice(0, 800),
      author: (authorNode?.textContent || '').trim(),
      thumbnail_url: imageNode?.currentSrc || imageNode?.src || null
    };
  }).filter((item) => item.url && item.title)"""

DOUYIN_FEED_JS = """(nodes) => nodes.slice(0, 160).map((node) => {
    const id = node.getAttribute('data-aweme-id');
    if (!id) return null;
    const lines = (node.innerText || '').split('\\n')
      .map((line) => line.trim()).filter(Boolean);
    const isMeta = (line) =>
      /^\\d{1,2}:\\d{2}$/.test(line)
      || /^[\\d.]+(万|亿)?$/.test(line)
      || line.startsWith('@')
      || line.startsWith('·')
      || line === '共创';
    const title = lines.filter((line) => !isMeta(line))
      .sort((a, b) => b.length - a.length)[0] || '';
    const author = (lines.find((line) => line.startsWith('@')) || '')
      .replace(/^@/, '');
    const image = node.querySelector('img');
    return {
      url: `https://www.douyin.com/video/${id}`,
      title: title.slice(0, 120),
      summary: lines.join(' · ').slice(0, 800),
      author,
      thumbnail_url: image?.currentSrc || image?.src || null,
      media_type: 'video'
    };
  }).filter((item) => item && item.title)"""


def _rank_by_query(items: list[dict], query: str) -> list[dict]:
    tokens = [
        token.lower()
        for token in re.split(r"[\s,，。;；]+", query)
        if len(token) >= 2
    ]

    def score(item: dict) -> int:
        text = f"{item.get('title', '')} {item.get('summary', '')}".lower()
        total = 5 if query.strip() and query.strip().lower() in text else 0
        total += sum(1 for token in tokens if token in text)
        return total

    return sorted(items, key=score, reverse=True)


DOUYIN_SIGN_JS = """async (params) => {
    const query = new URLSearchParams(params).toString();
    const base = 'https://www.douyin.com/aweme/v1/web/general/search/stream/?' + query;
    const acrawler = window.byted_acrawler;
    if (!acrawler || typeof acrawler.frontierSign !== 'function') {
      return {status: 0, text: '', error: 'signer unavailable'};
    }
    const signed = acrawler.frontierSign({url: base});
    const target = signed.URL || signed.url || base;
    const response = await fetch(target, {credentials: 'include'});
    const text = await response.text();
    return {status: response.status, text};
  }"""


def _douyin_search_items(text: str, limit: int) -> list[dict]:
    """Parse Douyin's chunked search stream into research items."""
    decoder = json.JSONDecoder()
    items: list[dict] = []
    seen: set[str] = set()
    position = 0
    while len(items) < limit:
        start = text.find("{", position)
        if start < 0:
            break
        try:
            payload, end = decoder.raw_decode(text, start)
        except json.JSONDecodeError:
            position = start + 1
            continue
        position = end
        if not isinstance(payload, dict) or payload.get("status_code") != 0:
            continue
        for entry in payload.get("data") or []:
            info = entry.get("aweme_info") or {}
            aweme_id = str(info.get("aweme_id") or "")
            if not aweme_id or aweme_id in seen:
                continue
            video = info.get("video") or {}
            covers = (
                (video.get("cover") or {}).get("url_list")
                or (video.get("origin_cover") or {}).get("url_list")
                or []
            )
            created = info.get("create_time")
            published = None
            if created:
                try:
                    published = datetime.fromtimestamp(
                        int(created), tz=timezone.utc
                    ).isoformat()
                except (TypeError, ValueError, OSError):
                    published = None
            desc = (info.get("desc") or "").strip()
            seen.add(aweme_id)
            items.append(
                {
                    "url": f"https://www.douyin.com/video/{aweme_id}",
                    "title": desc.splitlines()[0][:120] if desc else "抖音视频",
                    "summary": desc[:800],
                    "author": ((info.get("author") or {}).get("nickname") or "").strip(),
                    "thumbnail_url": covers[0] if covers else None,
                    "published_at": published,
                    "media_type": "video",
                }
            )
            if len(items) >= limit:
                break
    return items


def _douyin_api_search(page, query: str, limit: int) -> list[dict]:
    params = {
        "aid": "6383",
        "channel": "channel_pc_web",
        "count": "10",
        "device_platform": "webapp",
        "keyword": query,
        "offset": "0",
        "search_channel": "aweme_general",
        "search_source": "normal_search",
        "query_correct_type": "1",
        "is_filter_search": "0",
        "from_group_id": "",
        "list_type": "single",
        "browser_language": "zh-CN",
        "browser_name": "Chrome",
        "browser_platform": "Win32",
        "browser_version": "134.0.0.0",
        "platform": "PC",
        "pc_client_type": "1",
        "pc_libra_divert": "Windows",
        "support_h265": "1",
        "support_dash": "1",
        "version_code": "190600",
        "version_name": "19.6.0",
        "cookie_enabled": "true",
        "screen_width": "1280",
        "screen_height": "800",
        "browser_online": "true",
        "engine_name": "Blink",
        "engine_version": "134.0.0.0",
        "os_name": "Windows",
        "os_version": "10",
        "cpu_core_num": "14",
        "device_memory": "8",
        "downlink": "10",
        "effective_type": "4g",
        "round_trip_time": "50",
    }
    result = page.evaluate(DOUYIN_SIGN_JS, params)
    text = (result or {}).get("text") or ""
    if not text and (result or {}).get("error"):
        raise RuntimeError("抖音签名组件未加载")
    if '"status_code":2483' in text or '"status_code": 2483' in text:
        raise RuntimeError("抖音搜索需要登录 Cookies")
    return _douyin_search_items(text, limit)


def _douyin_feed_results(page, selector: str, query: str) -> list[dict]:
    items = _rank_by_query(
        page.eval_on_selector_all(selector, DOUYIN_FEED_JS), query
    )
    terms = [
        query.strip().lower(),
        *[
            token.lower()
            for token in re.split(r"[\s,，。;；]+", query)
            if len(token) >= 2
        ],
    ]
    matched = any(
        term and term in f"{item['title']} {item['summary']}".lower()
        for item in items
        for term in terms
    )
    if not matched:
        for item in items:
            item["summary"] = f"精选推荐 · {item['summary']}"
    return items


def _strip_html(value: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", value or "")
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _weibo_items(payloads: list[dict], limit: int) -> list[dict]:
    """Parse the mobile search response that the Weibo page loads itself."""
    items: list[dict] = []
    seen: set[str] = set()
    for payload in payloads:
        cards = (payload.get("data") or {}).get("cards") or []
        for card in cards:
            mblog = card.get("mblog")
            if not mblog or not mblog.get("id"):
                continue
            url = f"https://m.weibo.cn/detail/{mblog['id']}"
            if url in seen:
                continue
            text = _strip_html(mblog.get("text", ""))
            user = (mblog.get("user") or {}).get("screen_name") or ""
            page_info = mblog.get("page_info") or {}
            media_type = (
                "video"
                if page_info.get("type") == "video"
                or "微博视频" in text
                else "text"
            )
            seen.add(url)
            items.append(
                {
                    "url": url,
                    "title": (text.splitlines()[0] if text else f"微博 @{user}")[:80],
                    "summary": text[:800],
                    "author": user,
                    # Weibo image hosts reject hotlinked thumbnails, so the UI
                    # falls back to its platform placeholder instead.
                    "thumbnail_url": None,
                    "media_type": media_type,
                }
            )
            if len(items) >= limit:
                return items
    return items


def _xhs_items(payloads: list[dict], limit: int) -> list[dict]:
    """Parse the note search response that the XHS page loads itself."""
    items: list[dict] = []
    seen: set[str] = set()
    for payload in payloads:
        for entry in (payload.get("data") or {}).get("items") or []:
            card = entry.get("note_card") or {}
            note_id = str(entry.get("id") or card.get("note_id") or "")
            if not note_id or note_id in seen:
                continue
            cover = card.get("cover") or {}
            desc = (card.get("desc") or "").strip()
            title = (card.get("display_title") or "").strip() or (
                desc.splitlines()[0] if desc else "小红书笔记"
            )
            seen.add(note_id)
            items.append(
                {
                    "url": f"https://www.xiaohongshu.com/explore/{note_id}",
                    "title": title[:120],
                    "summary": desc or title,
                    "author": ((card.get("user") or {}).get("nickname") or "").strip(),
                    "thumbnail_url": cover.get("url_default")
                    or cover.get("url_pre")
                    or None,
                    "media_type": "video"
                    if card.get("type") == "video"
                    else "text",
                }
            )
            if len(items) >= limit:
                return items
    return items


def _xhs_error(payloads: list[dict]) -> str | None:
    for payload in payloads:
        code = payload.get("code")
        if code not in (0, None):
            return str(payload.get("msg") or f"接口返回 {code}")
    return None


def _xhs_api_search(
    state_path: Path,
    query: str,
    limit: int,
) -> list[dict]:
    """Call XHS search directly with signed headers; no browser involved."""
    import httpx
    from xhshow import Xhshow

    if not state_path.exists():
        raise RuntimeError("小红书未登录：请粘贴包含 web_session 的 Cookies")
    state = json.loads(state_path.read_text(encoding="utf-8"))
    cookies = {
        cookie["name"]: cookie["value"]
        for cookie in state.get("cookies") or []
    }
    if not cookies.get("web_session"):
        raise RuntimeError("小红书未登录：请粘贴包含 web_session 的 Cookies")

    payload = {
        "keyword": query,
        "page": 1,
        "page_size": max(20, limit),
        "search_id": uuid.uuid4().hex[:20],
        "sort": "general",
        "note_type": 0,
        "ext_flags": [],
        "geo": "",
        "image_formats": ["jpg", "webp", "avif"],
        "message_id": "sending",
        "session_id": str(uuid.uuid4()),
    }
    uri = "/api/sns/web/v2/search/notes"
    headers = Xhshow().sign_headers("POST", uri, cookies, payload=payload)
    headers.update(
        {
            "content-type": "application/json;charset=UTF-8",
            "origin": "https://www.xiaohongshu.com",
            "referer": "https://www.xiaohongshu.com/",
        }
    )
    with httpx.Client(timeout=30) as client:
        response = client.post(
            f"https://so.xiaohongshu.com{uri}",
            headers=headers,
            cookies=cookies,
            json=payload,
        )
    try:
        data = response.json()
    except ValueError as exc:
        raise RuntimeError(f"小红书返回了无法解析的响应：{response.status_code}") from exc
    if data.get("code") != 0:
        message = data.get("msg") or f"接口返回 {data.get('code')}"
        raise RuntimeError(
            f"小红书搜索失败：{message}。请重新复制浏览器里的完整 Cookies"
        )
    items = _xhs_items([data], limit)
    if not items:
        raise RuntimeError("小红书没有返回可解析的笔记")
    return items


def list_platform_statuses(settings) -> list[ResearchPlatformStatus]:
    include_mock = os.getenv("SHORT_VIDEO_ENABLE_MOCK_RESEARCH") == "1"
    return [
        ResearchPlatformStatus(
            id=platform_id,
            name=config["name"],
            session_ready=_session_ready(settings, platform_id),
        )
        for platform_id, config in PLATFORMS.items()
        if platform_id != "mock" or include_mock
    ]


def _session_ready(settings, platform: str) -> bool:
    path = session_path(settings, platform)
    if not path.exists():
        return False
    if platform != "xiaohongshu":
        return True
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return False
    names = {
        cookie.get("name") for cookie in state.get("cookies") or []
    }
    if "id_token" in names or "customer-sso-sid" in names:
        return True
    return any(name.startswith("x-user-id-") for name in names if name)


def cleanup_mock_research_sources(session_factory, settings) -> None:
    with session_factory() as session:
        session.execute(
            delete(ResearchSource).where(ResearchSource.platform == "mock")
        )
        session.commit()
    session_path(settings, "mock").unlink(missing_ok=True)


def _cookies_from_header(raw: str, platform: str) -> list[dict]:
    """Turn a pasted Cookie header into Playwright storage cookies."""
    text = raw.strip()
    if text.lower().startswith("curl "):
        match = re.search(r"-H\s+['\"]cookie:\s*(.*?)['\"]", text, re.S | re.I)
        if match:
            text = match.group(1)
    if text.lower().startswith("cookie:"):
        text = text[7:].strip()
    # Terminal copy/paste often leaves trailing backslash line continuations.
    text = re.sub(r"\\\r?\n\s*", "\n", text)
    text = re.sub(r"\\+\s*$", "", text)
    domains = PLATFORM_DOMAINS.get(platform, ())
    domain = f".{domains[0]}" if domains else ""
    cookies: list[dict] = []
    for part in re.split(r"[;\n]+", text):
        part = part.strip()
        if not part or "=" not in part:
            continue
        name, value = part.split("=", 1)
        name = name.strip()
        if not name:
            continue
        cookies.append(
            {
                "name": name,
                "value": value.strip().strip('"'),
                "domain": domain,
                "path": "/",
                "expires": -1,
                "httpOnly": False,
                "secure": True,
                "sameSite": "Lax",
            }
        )
    return cookies


def _cookies_from_netscape(raw: str) -> list[dict]:
    """Parse cookies.txt exported by common browser extensions."""
    cookies: list[dict] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        fields = line.split("\t")
        if len(fields) != 7:
            continue
        domain, _flag, path, secure, expiry, name, value = fields
        try:
            expires = int(float(expiry))
        except ValueError:
            expires = -1
        cookies.append(
            {
                "name": name,
                "value": value,
                "domain": domain,
                "path": path or "/",
                "expires": expires,
                "httpOnly": False,
                "secure": secure.upper() == "TRUE",
                "sameSite": "Lax",
            }
        )
    return cookies


def save_browser_session(settings, platform: str, state: dict | list | str) -> None:
    if platform not in PLATFORMS:
        raise ValueError("未知平台")
    if isinstance(state, str):
        text = state.strip()
        if text.startswith("{") or text.startswith("["):
            try:
                state = json.loads(text)
            except json.JSONDecodeError:
                pass
        if isinstance(state, str):
            cookies = (
                _cookies_from_netscape(state)
                if "\t" in state
                else _cookies_from_header(state, platform)
            )
            if not cookies:
                raise ValueError(
                    "没有识别到 Cookie，请粘贴 name=value; name2=value2 格式"
                )
            state = {"cookies": cookies, "origins": []}
    if isinstance(state, list):
        state = {"cookies": state, "origins": []}
    if not isinstance(state, dict):
        raise ValueError("Cookies 必须是字符串、数组或 storage_state 对象")
    path = session_path(settings, platform)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")


def load_browser_session(settings, platform: str) -> dict:
    if platform not in PLATFORMS:
        raise ValueError("未知平台")
    path = session_path(settings, platform)
    if not path.exists():
        return {"cookies": [], "origins": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return {"cookies": data, "origins": []}
    return data


def save_bulk_browser_sessions(settings, state: dict | list) -> dict[str, int]:
    if isinstance(state, str):
        raise ValueError(
            "批量导入需要带 domain 的 Cookies JSON；"
            "单个平台可直接在平台编辑中粘贴 Cookie 字符串"
        )
    if isinstance(state, list):
        cookies = state
        origins: list[dict] = []
    elif isinstance(state, dict):
        cookies = state.get("cookies") or []
        origins = state.get("origins") or []
    else:
        raise ValueError("Cookies 必须是数组或 storage_state 对象")
    if not isinstance(cookies, list):
        raise ValueError("cookies 字段必须是数组")

    counts: dict[str, int] = {}
    for platform, domains in PLATFORM_DOMAINS.items():
        matched = [
            cookie
            for cookie in cookies
            if _domain_matches(str(cookie.get("domain", "")), domains)
        ]
        matched_origins = [
            origin
            for origin in origins
            if _domain_matches(str(origin.get("origin", "")), domains)
        ]
        if not matched:
            continue
        save_browser_session(
            settings,
            platform,
            {"cookies": matched, "origins": matched_origins},
        )
        counts[platform] = len(matched)
    return counts


def delete_browser_session(settings, platform: str) -> None:
    if platform not in PLATFORMS:
        raise ValueError("未知平台")
    session_path(settings, platform).unlink(missing_ok=True)


def session_path(settings, platform: str) -> Path:
    return settings.storage_dir / "browser_sessions" / f"{platform}.json"


def _domain_matches(domain: str, candidates: tuple[str, ...]) -> bool:
    normalized = domain.lower().lstrip(".")
    return any(
        normalized == candidate or normalized.endswith("." + candidate)
        for candidate in candidates
    )


def start_research(
    app,
    project_id: str,
    payload: ResearchSearchRequest,
) -> Job:
    settings = app.state.settings
    return enqueue_job(
        app,
        project_id,
        "research",
        lambda session, project, job: _run_research(
            session, project, job, settings, payload
        ),
        payload=payload.model_dump(),
    )


def _run_research(
    session: Session,
    project: Project,
    job: Job,
    settings,
    payload: ResearchSearchRequest,
) -> None:
    query = " ".join(
        part.strip()
        for part in (payload.outline, payload.key_people, payload.key_events)
        if part.strip()
    )
    proxy_url = get_setting(session, "network_proxy", "")
    collected: list[dict] = []
    messages: list[str] = []
    for index, platform in enumerate(payload.platforms, start=1):
        if platform not in PLATFORMS:
            continue
        job.progress = max(5, int((index - 1) / len(payload.platforms) * 85))
        job.message = f"正在检索 {PLATFORMS[platform]['name']}"
        session.commit()
        try:
            items = search_platform(
                platform,
                query,
                payload.max_results,
                session_path(settings, platform),
                proxy_url=proxy_url,
            )
            collected.extend(items)
            messages.append(f"{PLATFORMS[platform]['name']} {len(items)} 条")
        except Exception as exc:
            logger.warning(
                "research platform %s failed: %s", platform, exc, exc_info=False
            )
            messages.append(f"{PLATFORMS[platform]['name']}：{exc}")
    ensure_current_revision(session, project, job)
    if not collected:
        raise RuntimeError("；".join(messages) or "没有检索结果")
    if payload.replace_existing:
        session.execute(
            delete(ResearchSource).where(ResearchSource.project_id == project.id)
        )
    existing_urls = set(
        session.scalars(
            select(ResearchSource.url).where(
                ResearchSource.project_id == project.id
            )
        ).all()
    )
    added = 0
    for item in collected:
        if item["url"] in existing_urls:
            continue
        existing_urls.add(item["url"])
        session.add(
            ResearchSource(
                project_id=project.id,
                job_id=job.id,
                platform=item["platform"],
                url=item["url"],
                title=item.get("title", ""),
                summary=item.get("summary", ""),
                author=item.get("author", ""),
                published_at=item.get("published_at"),
                thumbnail_url=item.get("thumbnail_url"),
                media_url=item.get("media_url"),
                media_type=item.get("media_type", "video"),
                duration=item.get("duration"),
                rights_status="unknown",
                metadata_json=json.dumps(item.get("metadata", {}), ensure_ascii=False),
            )
        )
        added += 1
    project.revision += 1
    project.updated_at = utcnow()
    job.result_count = added
    job.message = (
        f"检索完成：新增 {added} 条；" + "；".join(messages)
        if messages
        else f"检索完成：新增 {added} 条"
    )
    job.progress = 95


def search_platform(
    platform: str,
    query: str,
    limit: int,
    state_path: Path,
    proxy_url: str | None = None,
) -> list[dict]:
    if platform == "mock":
        return [
            {
                "platform": "mock",
                "url": (
                    f"https://example.com/research/{quote_plus(query)}/{index}"
                ),
                "title": f"{query} 的示例资料 {index}",
                "summary": f"这是围绕“{query}”检索到的第 {index} 条示例资料，用于演示资源收集、筛选和自动成片流程。",
                "author": "幕间示例数据",
                "media_type": "text",
                "metadata": {"demo": True},
            }
            for index in range(1, min(limit, 4) + 1)
        ]
    if platform == "xiaohongshu":
        return _xhs_api_search(state_path, query, limit)
    config = PLATFORMS[platform]
    from playwright.sync_api import sync_playwright

    captured_weibo: list[dict] = []
    captured_xhs: list[dict] = []

    with sync_playwright() as playwright:
        launch_options = {
            "executable_path": "/usr/bin/google-chrome",
            "headless": True,
            "args": ["--no-sandbox", "--disable-dev-shm-usage"],
        }
        if proxy_url:
            normalized_proxy = (
                proxy_url if "://" in proxy_url else f"http://{proxy_url}"
            )
            launch_options["proxy"] = {"server": normalized_proxy}
        browser = playwright.chromium.launch(
            **launch_options
        )
        mobile = bool(config.get("mobile"))
        context_options = {
            "user_agent": MOBILE_UA if mobile else DESKTOP_UA,
            "locale": "zh-CN",
        }
        if mobile:
            context_options["viewport"] = {"width": 414, "height": 896}
        if state_path.exists():
            context_options["storage_state"] = str(state_path)
        context = browser.new_context(**context_options)
        page = context.new_page()
        if platform == "weibo":

            def capture_weibo(response) -> None:
                if (
                    "/api/container/getIndex" in response.url
                    and "100103" in response.url
                ):
                    try:
                        captured_weibo.append(response.json())
                    except Exception:
                        pass

            page.on("response", capture_weibo)
        if platform == "xiaohongshu":

            def capture_xhs(response) -> None:
                if "/api/sns/web/v2/search/notes" in response.url:
                    try:
                        captured_xhs.append(response.json())
                    except Exception:
                        pass

            page.on("response", capture_xhs)
        url = config["url"].format(query=quote_plus(query))
        page.goto(url, wait_until="domcontentloaded", timeout=45_000)
        if config.get("feed"):
            page.wait_for_timeout(5000)
            for _ in range(4):
                page.mouse.wheel(0, 1800)
                page.wait_for_timeout(1500)
        page.wait_for_timeout(2500)
        page.mouse.wheel(0, 1400)
        page.wait_for_timeout(1200)
        body_text = page.locator("body").inner_text(timeout=5000)[:3000]
        issue = detect_platform_issue(
            platform,
            page.url,
            page.title(),
            body_text,
        )
        if issue:
            logger.warning(
                "%s blocked: url=%s title=%s", platform, page.url, page.title()
            )
            raise RuntimeError(issue)
        if platform == "douyin":
            try:
                results = _douyin_api_search(page, query, limit)
            except Exception as exc:
                logger.warning("douyin signed search failed: %s", exc)
                results = _douyin_feed_results(page, config["item"], query)
        elif platform == "weibo":
            results = _weibo_items(captured_weibo, limit)
        elif platform == "xiaohongshu" and captured_xhs:
            results = _xhs_items(captured_xhs, limit)
            if not results:
                error = _xhs_error(captured_xhs)
                if error:
                    raise RuntimeError(
                        f"小红书搜索失败：{error}。请重新登录后导入完整 Cookies"
                    )
        else:
            results = page.eval_on_selector_all(config["item"], ITEM_EXTRACT_JS, config)
        if not results:
            # Search pages render their empty/error state later than the shell.
            page.wait_for_timeout(4000)
            late_body = page.locator("body").inner_text(timeout=5000)[:3000]
            late_issue = detect_platform_issue(
                platform, page.url, page.title(), late_body
            )
            if late_issue:
                logger.warning(
                    "%s blocked after wait: url=%s title=%s",
                    platform,
                    page.url,
                    page.title(),
                )
                raise RuntimeError(late_issue)
            if platform == "weibo":
                results = _weibo_items(captured_weibo, limit)
            elif platform == "xiaohongshu" and captured_xhs:
                results = _xhs_items(captured_xhs, limit)
            elif platform == "douyin":
                try:
                    results = _douyin_api_search(page, query, limit)
                except Exception as exc:
                    logger.warning("douyin signed search failed: %s", exc)
                    results = _douyin_feed_results(page, config["item"], query)
            else:
                results = page.eval_on_selector_all(
                    config["item"], ITEM_EXTRACT_JS, config
                )
        try:
            context.storage_state(path=str(state_path))
        except Exception:
            pass
        context.close()
        browser.close()
    unique: list[dict] = []
    seen: set[str] = set()
    for item in results:
        if item["url"] in seen:
            continue
        seen.add(item["url"])
        if not item.get("author") and platform == "tiktok":
            handle = re.search(r"@([^/]+)/video", item["url"])
            if handle:
                item["author"] = f"@{handle.group(1)}"
        unique.append(
            {
                **item,
                "platform": platform,
                "media_type": item.get("media_type", "video"),
            }
        )
        if len(unique) >= limit:
            break
    if not unique:
        raise RuntimeError(
            f"{config['name']} 页面已打开但没有解析到结果，"
            "可能被风控、需要登录或页面结构已变更"
        )
    return unique


def detect_platform_issue(
    platform: str,
    url: str,
    title: str,
    body: str,
) -> str | None:
    lowered = body.lower()
    if platform == "tiktok" and (
        "/hk/about" in url
        or "discontinued operating tiktok in hong kong" in lowered
    ):
        return "TikTok 代理出口位于香港，TikTok 已停止香港服务，请切换非香港代理"
    if platform == "tiktok" and (
        "something went wrong" in lowered
        or "something wrong with the server" in lowered
        or "服务器出现问题" in body
    ):
        return (
            "TikTok 搜索接口被风控：当前代理 IP 被拒绝返回搜索结果，"
            "请切换住宅/移动网络代理，或导入已登录的 TikTok Cookies"
        )
    if platform == "tiktok" and (
        "drag the slider" in lowered or "拖动滑块" in body
    ):
        return "TikTok 触发滑块验证码，需要人工验证或导入有效登录 Cookies"
    if platform == "douyin" and (
        "验证码中间页" in title
        or "点击两个形状相同的物体" in body
        or "请完成验证" in body
    ):
        return (
            "抖音触发人机验证码：需要登录后的完整 Cookies"
            "（含 sessionid、ttwid），或先在浏览器人工完成验证"
        )
    if platform == "x" and (
        "/i/flow/login" in url
        or "/i/jf/onboarding" in url
        or "redirect_after_login" in url
    ):
        return "X 登录状态无效或缺少 auth_token，请重新登录并导入完整 Cookies"
    if platform == "weibo" and "passport.weibo.com" in url:
        return "微博登录状态已失效，页面被重定向到登录页"
    if platform == "xiaohongshu" and (
        "登录后查看搜索结果" in body
        or "手机号登录" in body
        or "扫码" in body
    ):
        return (
            "小红书未登录或登录已失效："
            "请在“平台登录状态”里点小红书旁边的“扫码”完成登录"
        )
    return None


def start_research_video(
    app,
    project_id: str,
    source_ids: list[str],
    target_duration: int,
    text_model_id: str | None,
    image_model_id: str | None,
    speech_model_id: str | None,
) -> Job:
    settings = app.state.settings
    return enqueue_job(
        app,
        project_id,
        "research-video",
        lambda session, project, job: _build_research_video(
            session,
            project,
            job,
            settings,
            source_ids,
            target_duration,
            text_model_id,
            image_model_id,
            speech_model_id,
        ),
    )


def _build_research_video(
    session: Session,
    project: Project,
    job: Job,
    settings,
    source_ids: list[str],
    target_duration: int,
    text_model_id: str | None,
    image_model_id: str | None,
    speech_model_id: str | None,
) -> None:
    sources = list(
        session.scalars(
            select(ResearchSource).where(
                ResearchSource.project_id == project.id,
                ResearchSource.id.in_(source_ids),
            )
        ).all()
    )
    if not sources:
        raise ValueError("没有选中的检索资源")
    image_model = resolve_image_model(session, image_model_id, settings)
    speech_model = resolve_speech_model(session, speech_model_id, settings)
    run_id = str(uuid.uuid4())
    base_dir = settings.projects_dir / project.id / "research" / run_id
    duration = max(3.0, target_duration / len(sources))
    cursor = 0.0
    new_assets: list[Asset] = []
    new_clips: list[TimelineClip] = []

    for index, source in enumerate(sources, start=1):
        job.progress = max(5, int(index / len(sources) * 85))
        job.message = f"正在编排资料 {index}/{len(sources)}"
        session.commit()
        prompt = (
            f"围绕以下资料生成电影感画面：{source.title}。"
            f"{source.summary}。来源 {source.platform}。画面不出现文字。"
        )
        image_path = base_dir / "images" / f"source-{index:02d}.png"
        image_model.generate_image(
            ImageRequest(
                prompt=prompt,
                output_path=image_path,
                width=project.width,
                height=project.height,
                ordinal=index,
            )
        )
        image_asset = Asset(
            project_id=project.id,
            kind="image",
            name=source.title[:120],
            url=_media_url(image_path, settings),
            mime_type="image/png",
            size_bytes=image_path.stat().st_size,
            width=project.width,
            height=project.height,
            source="generated",
            prompt=prompt,
        )
        session.add(image_asset)
        session.flush()
        narration = source.summary or source.title
        audio_path = base_dir / "audio" / f"source-{index:02d}.wav"
        speech_model.synthesize(SpeechRequest(text=narration, output_path=audio_path))
        audio_asset = Asset(
            project_id=project.id,
            kind="audio",
            name=f"资料旁白 {index}",
            url=_media_url(audio_path, settings),
            mime_type="audio/wav",
            size_bytes=audio_path.stat().st_size,
            source="generated",
            prompt=narration,
        )
        session.add(audio_asset)
        session.flush()
        new_assets.extend([image_asset, audio_asset])
        new_clips.extend(
            [
                TimelineClip(
                    project_id=project.id,
                    asset_id=image_asset.id,
                    track="primary",
                    kind="image",
                    name=source.title[:120],
                    start_time=cursor,
                    duration=duration,
                    source_url=image_asset.url,
                    transition="fade",
                ),
                TimelineClip(
                    project_id=project.id,
                    asset_id=audio_asset.id,
                    track="audio",
                    kind="audio",
                    name=f"资料旁白 {index}",
                    start_time=cursor,
                    duration=duration,
                    source_url=audio_asset.url,
                ),
                TimelineClip(
                    project_id=project.id,
                    track="text",
                    kind="text",
                    name=f"来源 {index}",
                    start_time=cursor,
                    duration=duration,
                    text=f"{narration}\n来源：{source.platform} {source.author}".strip(),
                ),
            ]
        )
        cursor += duration

    ensure_current_revision(session, project, job)
    for clip in project.clips:
        session.delete(clip)
    for asset in new_assets:
        session.add(asset)
    for clip in new_clips:
        session.add(clip)
    project.status = "timeline_ready"
    project.target_duration = round(cursor)
    project.export_url = None
    project.subtitle_url = None
    project.revision += 1
    project.updated_at = utcnow()
    job.progress = 95
    job.message = f"已根据 {len(sources)} 条资料生成时间轴"
