from __future__ import annotations

import json
import os
import time
import uuid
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
        "item": '[data-e2e="search_video-item"], [data-e2e="search-card-container"]',
        "link": 'a[href*="/video/"]',
        "title": '[data-e2e="search-card-video-caption"], img[alt]',
        "thumbnail": "img",
        "author": '[data-e2e="search-card-user-unique-id"], strong',
    },
    "douyin": {
        "name": "抖音",
        "url": "https://www.douyin.com/search/{query}?type=video",
        "item": '[data-e2e="scroll-list-item"], li[data-e2e="scroll-list-item"]',
        "link": 'a[href*="/video/"]',
        "title": "p, [data-e2e='video-desc']",
        "thumbnail": "img",
        "author": '[data-e2e="video-author"], span',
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
        "url": "https://s.weibo.com/weibo?q={query}",
        "item": ".card-wrap",
        "link": ".from a",
        "title": ".txt",
        "thumbnail": "img",
        "author": ".name",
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


def list_platform_statuses(settings) -> list[ResearchPlatformStatus]:
    include_mock = os.getenv("SHORT_VIDEO_ENABLE_MOCK_RESEARCH") == "1"
    return [
        ResearchPlatformStatus(
            id=platform_id,
            name=config["name"],
            session_ready=session_path(settings, platform_id).exists(),
        )
        for platform_id, config in PLATFORMS.items()
        if platform_id != "mock" or include_mock
    ]


def cleanup_mock_research_sources(session_factory, settings) -> None:
    with session_factory() as session:
        session.execute(
            delete(ResearchSource).where(ResearchSource.platform == "mock")
        )
        session.commit()
    session_path(settings, "mock").unlink(missing_ok=True)


def save_browser_session(settings, platform: str, state: dict | list) -> None:
    if platform not in PLATFORMS:
        raise ValueError("未知平台")
    if isinstance(state, list):
        state = {"cookies": state, "origins": []}
    if not isinstance(state, dict):
        raise ValueError("Cookies 必须是数组或 storage_state 对象")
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
            messages.append(f"{PLATFORMS[platform]['name']}失败")
            job.error_message = str(exc)
    ensure_current_revision(session, project, job)
    session.execute(delete(ResearchSource).where(ResearchSource.project_id == project.id))
    for item in collected:
        session.add(
            ResearchSource(
                project_id=project.id,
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
    project.revision += 1
    project.updated_at = utcnow()
    job.message = "检索完成：" + "，".join(messages) if messages else "没有检索结果"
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
                "url": f"https://example.com/research/{index}",
                "title": f"{query} 的示例资料 {index}",
                "summary": f"这是围绕“{query}”检索到的第 {index} 条示例资料，用于演示资源收集、筛选和自动成片流程。",
                "author": "幕间示例数据",
                "media_type": "text",
                "metadata": {"demo": True},
            }
            for index in range(1, min(limit, 4) + 1)
        ]
    config = PLATFORMS[platform]
    from playwright.sync_api import sync_playwright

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
        context_options = {
            "user_agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
            "locale": "zh-CN",
        }
        if state_path.exists():
            context_options["storage_state"] = str(state_path)
        context = browser.new_context(**context_options)
        page = context.new_page()
        url = config["url"].format(query=quote_plus(query))
        page.goto(url, wait_until="domcontentloaded", timeout=45_000)
        page.wait_for_timeout(2500)
        page.mouse.wheel(0, 1400)
        page.wait_for_timeout(1200)
        results = page.eval_on_selector_all(
            config["item"],
            """(nodes, selectors) => nodes.slice(0, 80).map((node) => {
                const pick = (selector) => selector ? node.querySelector(selector) : null;
                const linkNode = pick(selectors.link) || node.querySelector('a[href]');
                const titleNode = pick(selectors.title);
                const imageNode = pick(selectors.thumbnail) || node.querySelector('img');
                const authorNode = pick(selectors.author);
                const href = linkNode?.getAttribute('href') || '';
                return {
                  url: href ? new URL(href, location.href).href : '',
                  title: (titleNode?.getAttribute('title') || titleNode?.textContent || imageNode?.getAttribute('alt') || '').trim(),
                  summary: (titleNode?.textContent || node.textContent || '').trim().slice(0, 800),
                  author: (authorNode?.textContent || '').trim(),
                  thumbnail_url: imageNode?.currentSrc || imageNode?.src || null
                };
              }).filter((item) => item.url && item.title)""",
            config,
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
        unique.append({**item, "platform": platform, "media_type": "video"})
        if len(unique) >= limit:
            break
    return unique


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
