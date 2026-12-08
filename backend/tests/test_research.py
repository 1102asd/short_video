from __future__ import annotations

from helpers import wait_for_job


def test_research_mock_pipeline_creates_sources_and_timeline(client):
    project = client.post(
        "/api/projects",
        json={
            "title": "研究速览",
            "premise": "整理关键人物和事件并生成短视频",
            "target_duration": 30,
            "width": 360,
            "height": 640,
        },
    ).json()

    search_job = client.post(
        f"/api/projects/{project['id']}/research/search",
        json={
            "outline": "一场改变城市交通规划的事件",
            "key_people": "规划师、通勤者",
            "key_events": "地铁新线开通",
            "platforms": ["mock"],
            "max_results": 3,
        },
    ).json()
    assert wait_for_job(client, search_job["id"])["status"] == "succeeded"

    sources = client.get(
        f"/api/projects/{project['id']}/research/sources"
    ).json()
    assert len(sources) == 3
    assert all(source["platform"] == "mock" for source in sources)

    generate_job = client.post(
        f"/api/projects/{project['id']}/research/generate",
        json={
            "source_ids": [source["id"] for source in sources],
            "target_duration": 24,
        },
    ).json()
    assert wait_for_job(client, generate_job["id"], timeout=30)["status"] == "succeeded"

    refreshed = client.get(f"/api/projects/{project['id']}").json()
    assert len(refreshed["clips"]) >= 6
    assert any(clip["track"] == "primary" for clip in refreshed["clips"])
    assert any(clip["track"] == "text" for clip in refreshed["clips"])


def test_research_tasks_persist_and_append(client):
    project = client.post(
        "/api/projects",
        json={
            "title": "持久检索",
            "premise": "跟踪检索任务",
            "width": 360,
            "height": 640,
        },
    ).json()

    def run_search(outline: str, replace: bool = False):
        job = client.post(
            f"/api/projects/{project['id']}/research/search",
            json={
                "outline": outline,
                "key_people": "",
                "key_events": "",
                "platforms": ["mock"],
                "max_results": 2,
                "replace_existing": replace,
            },
        ).json()
        return wait_for_job(client, job["id"])

    first = run_search("第一次检索")
    second = run_search("第二次检索")
    assert first["status"] == "succeeded"
    assert second["status"] == "succeeded"

    sources = client.get(
        f"/api/projects/{project['id']}/research/sources"
    ).json()
    assert len(sources) == 4

    tasks = client.get(
        f"/api/projects/{project['id']}/research/tasks"
    ).json()
    assert len(tasks) == 2
    assert tasks[0]["result_count"] == 2
    assert "第二次检索" in tasks[0]["payload_json"]

    run_search("清空重检", replace=True)
    replaced = client.get(
        f"/api/projects/{project['id']}/research/sources"
    ).json()
    assert len(replaced) == 2


def test_browser_session_state_can_be_saved(client):
    saved = client.post(
        "/api/research/platforms/youtube/session",
        json=[{"name": "SID", "value": "demo", "domain": ".youtube.com", "path": "/"}],
    )
    assert saved.status_code == 204

    statuses = client.get("/api/research/platforms").json()
    youtube = next(item for item in statuses if item["id"] == "youtube")
    assert youtube["session_ready"] is True

    removed = client.delete("/api/research/platforms/youtube/session")
    assert removed.status_code == 204


def test_bulk_cookies_are_distributed_by_domain(client):
    result = client.post(
        "/api/research/platforms/sessions/bulk",
        json={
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
        },
    )
    assert result.status_code == 200
    assert result.json() == {"youtube": 1, "tiktok": 1}

    youtube = client.get("/api/research/platforms/youtube/session").json()
    assert youtube["cookies"][0]["domain"] == ".youtube.com"
    tiktok = client.get("/api/research/platforms/tiktok/session").json()
    assert tiktok["cookies"][0]["domain"] == ".tiktok.com"


def test_browser_session_accepts_pasted_cookie_header(client):
    raw = (
        "fg_uid=RID20260701174731F877BF2C3D1E221F3373; "
        "__ac_nonce=06b1651bc003cf1c1dec\\\n"
        "sessionid=login-session"
    )
    saved = client.post("/api/research/platforms/douyin/session", json=raw)
    assert saved.status_code == 204

    state = client.get("/api/research/platforms/douyin/session").json()
    cookies = {cookie["name"]: cookie for cookie in state["cookies"]}
    assert cookies["fg_uid"]["value"] == "RID20260701174731F877BF2C3D1E221F3373"
    assert cookies["__ac_nonce"]["value"] == "06b1651bc003cf1c1dec"
    assert cookies["sessionid"]["domain"] == ".douyin.com"
    assert client.delete("/api/research/platforms/douyin/session").status_code == 204


def test_browser_session_accepts_pasted_curl(client):
    curl = (
        "curl 'https://www.douyin.com/aweme/v1/web/general/search/stream/?aid=6383' \\\n"
        "  -H 'cookie: sessionid=abc123; ttwid=def456' \\\n"
        "  -H 'user-agent: Mozilla/5.0'\n"
    )
    saved = client.post("/api/research/platforms/douyin/session", json=curl)
    assert saved.status_code == 204
    state = client.get("/api/research/platforms/douyin/session").json()
    cookies = {cookie["name"]: cookie for cookie in state["cookies"]}
    assert cookies["sessionid"]["value"] == "abc123"
    assert cookies["ttwid"]["value"] == "def456"
    assert client.delete("/api/research/platforms/douyin/session").status_code == 204


def test_browser_session_accepts_netscape_cookies(client):
    text = (
        ".xiaohongshu.com\tTRUE\t/\tTRUE\t1796636000\tweb_session\tabc123\n"
        ".xiaohongshu.com\tTRUE\t/\tTRUE\t1796636000\tid_token\tdef456\n"
    )
    saved = client.post("/api/research/platforms/xiaohongshu/session", json=text)
    assert saved.status_code == 204
    state = client.get("/api/research/platforms/xiaohongshu/session").json()
    cookies = {cookie["name"]: cookie for cookie in state["cookies"]}
    assert cookies["web_session"]["value"] == "abc123"
    assert cookies["id_token"]["domain"] == ".xiaohongshu.com"
    assert client.delete("/api/research/platforms/xiaohongshu/session").status_code == 204


def test_network_proxy_setting_roundtrip(client):
    updated = client.put(
        "/api/settings/network",
        json={"proxy_url": "http://127.0.0.1:7899"},
    )
    assert updated.status_code == 200
    loaded = client.get("/api/settings/network").json()
    assert loaded["proxy_url"] == "http://127.0.0.1:7899"


def test_platform_access_issue_detection():
    from app.services.research import detect_platform_issue

    assert "香港" in detect_platform_issue(
        "tiktok",
        "https://www.tiktok.com/hk/about",
        "TikTok",
        "we have discontinued operating TikTok in Hong Kong",
    )
    assert "风控" in detect_platform_issue(
        "tiktok",
        "https://www.tiktok.com/search?q=AI",
        "TikTok",
        "Something went wrong. Sorry, something wrong with the server.",
    )
    assert "验证码" in detect_platform_issue(
        "douyin",
        "https://www.douyin.com/search/x",
        "验证码中间页",
        "",
    )
    assert "auth_token" in detect_platform_issue(
        "x",
        "https://x.com/i/jf/onboarding/web?redirect_after_login=x",
        "X",
        "",
    )
    assert "微博" in detect_platform_issue(
        "weibo",
        "https://passport.weibo.com/sso/signin",
        "登录 - 微博",
        "",
    )
    assert "小红书" in detect_platform_issue(
        "xiaohongshu",
        "https://www.xiaohongshu.com/search_result",
        "搜索",
        "登录后查看搜索结果",
    )
    assert detect_platform_issue(
        "youtube",
        "https://www.youtube.com/results?search_query=x",
        "YouTube",
        "results",
    ) is None


def test_weibo_mobile_payload_parsing():
    from app.services.research import _weibo_items

    payloads = [
        {
            "data": {
                "cards": [
                    {
                        "card_type": 9,
                        "mblog": {
                            "id": "123",
                            "text": "人工智能进展<br />第二条",
                            "user": {"screen_name": "测试用户"},
                            "page_info": {
                                "type": "video",
                                "page_pic": {"url": "https://img.example/1.jpg"},
                            },
                        },
                    },
                    {"card_type": 11},
                ]
            }
        }
    ]
    items = _weibo_items(payloads, 10)
    assert len(items) == 1
    assert items[0]["url"] == "https://m.weibo.cn/detail/123"
    assert items[0]["author"] == "测试用户"
    assert items[0]["media_type"] == "video"
    assert "第二条" in items[0]["summary"]


def test_douyin_signed_stream_parsing():
    from app.services.research import _douyin_search_items

    stream = (
        '1a\r\n{"status_code":0,"data":[{"aweme_info":{"aweme_id":"123",'
        '"desc":"人工智能测试视频","author":{"nickname":"测试作者"},'
        '"video":{"cover":{"url_list":["https://img.example/c.jpg"]}},'
        '"create_time":1760695200}}]}\r\n0\r\n\r\n'
    )
    items = _douyin_search_items(stream, 5)
    assert len(items) == 1
    assert items[0]["url"] == "https://www.douyin.com/video/123"
    assert items[0]["author"] == "测试作者"
    assert items[0]["thumbnail_url"] == "https://img.example/c.jpg"
    assert items[0]["published_at"]


def test_xhs_search_payload_parsing():
    from app.services.research import _xhs_items

    payloads = [
        {
            "code": 0,
            "data": {
                "items": [
                    {
                        "id": "abc123",
                        "model_type": "note",
                        "note_card": {
                            "type": "video",
                            "display_title": "人工智能入门",
                            "desc": "人工智能入门笔记",
                            "user": {"nickname": "测试作者"},
                            "cover": {"url_default": "https://img.example/x.jpg"},
                        },
                    }
                ]
            },
        }
    ]
    items = _xhs_items(payloads, 5)
    assert len(items) == 1
    assert items[0]["url"] == "https://www.xiaohongshu.com/explore/abc123"
    assert items[0]["author"] == "测试作者"
    assert items[0]["media_type"] == "video"
