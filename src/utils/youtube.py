"""YouTube 页面解析辅助函数"""

import html
import json
import re
from collections.abc import Callable, Iterator
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from core.exceptions import ParseError
from core.interfaces import HttpClient
from utils.check import check_html_contains

# 简介文本中的 URL 提取（排除常见中文标点/引号/空白）
_DESCRIPTION_URL_RE = re.compile(r"https?://[^\s<>\"'，。；：！？）)]+")
_TRAILING_PUNCTUATION = ".,;:!?，。；：！？）)]}>\"'"
_DESCRIPTION_KEYS = ("attributedDescription", "attributedDescriptionBodyText")
YOUTUBE_POST_URL_PATTERN = "youtube.com/post/"

# YouTube redirect 链接查询参数中，位于 q 之后可能出现的参数名
_REDIRECT_PARAMS = (
    "event",
    "redir_token",
    "v",
    "feature",
    "html_redirect",
    "src",
    "t",
    "si",
    "pp",
    "ab_channel",
    "index",
)


def get_playlist_videos(
    playlist_html: str,
) -> list[tuple[str, str]]:
    """从 ytInitialData JSON 中提取播放列表视频"""
    match = re.search(
        r"var ytInitialData\s*=\s*({.*?});</script>",
        playlist_html,
        re.DOTALL,
    )
    if not match:
        raise ParseError(
            "No ytInitialData found in YouTube playlist HTML",
        )

    try:
        data = json.loads(match.group(1))
        contents = data["contents"]["twoColumnBrowseResultsRenderer"]["tabs"][0][
            "tabRenderer"
        ]["content"]["sectionListRenderer"]["contents"][0]["itemSectionRenderer"][
            "contents"
        ]

    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as e:
        raise ParseError(
            f"Failed to parse latest YouTube video: {e}",
        ) from e

    playlist = []

    for item in contents:
        renderer = item.get("lockupViewModel")
        video = parse_playlist_video_renderer(renderer)
        if video:
            playlist.append(video)
    return playlist


def parse_playlist_video_renderer(renderer: dict | None) -> tuple[str, str] | None:
    """从 lockupViewModel 提取视频 ID 和标题"""
    if not renderer:
        return None

    video_id = renderer.get("contentId")
    if video_id:
        video_id = f"https://www.youtube.com/watch?v={video_id}"
    metadata = renderer.get("metadata") or {}
    title = (
        metadata.get("lockupMetadataViewModel", {}).get("title", {}).get("content", "")
    )

    if not video_id or not title:
        return None
    return video_id, html.unescape(title)


def find_latest_video_url(
    playlist_html: str,
    keywords: tuple[str, ...],
    *,
    reverse: bool,
) -> tuple[str, str]:
    """从 YouTube 播放列表页面提取匹配关键词的视频 URL"""
    playlist = get_playlist_videos(playlist_html)
    if not playlist:
        raise ParseError("YouTube playlist contains no playable videos")
    if reverse:
        playlist = playlist[::-1]
    for video, title in playlist:
        if any(keyword in title for keyword in keywords):
            return video, title
    raise ParseError(
        f"No matching YouTube playlist video found for keywords: {', '.join(keywords)}"
    )


def find_latest_video_url_in_home(
    home_html: str,
) -> tuple[str, str]:
    """从 YouTube 主页页面提取匹配关键词的视频 URL"""
    match = re.search(r"【每日更新】.*?\"", home_html)
    if not match:
        raise ParseError("YouTube home not find videos")
    title = match.group(0)
    st_index = home_html.index(title)
    match = re.search(r"/watch\?v=(.*?)\"", home_html[st_index:])
    if not match:
        raise ParseError("YouTube home not find videos url")
    video_id = match.group(1)
    video = f"https://www.youtube.com/watch?v={video_id}"
    return video, title


def _extract_json_assignment(page_html: str, variable: str) -> Any | None:
    """从页面脚本中解析 `var <variable> = {...};` 的 JSON 对象"""
    marker = f"var {variable}"
    marker_index = page_html.find(marker)
    if marker_index == -1:
        return None

    eq_index = page_html.find("=", marker_index)
    if eq_index == -1:
        return None

    start = page_html.find("{", eq_index)
    if start == -1:
        return None

    try:
        data, _ = json.JSONDecoder().raw_decode(page_html, start)
    except json.JSONDecodeError:
        return None
    return data


def _iter_description_nodes(obj: Any) -> Iterator[dict]:
    """递归查找 ytInitialData 中的 attributedDescription 节点"""
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key in _DESCRIPTION_KEYS and isinstance(value, dict):
                yield value
            else:
                yield from _iter_description_nodes(value)
    elif isinstance(obj, list):
        for item in obj:
            yield from _iter_description_nodes(item)


def _iter_url_values(obj: Any) -> Iterator[str]:
    """递归提取节点内所有 url 字段的值"""
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key == "url" and isinstance(value, str):
                yield value
            else:
                yield from _iter_url_values(value)
    elif isinstance(obj, list):
        for item in obj:
            yield from _iter_url_values(item)


def _is_youtube_host(hostname: str | None) -> bool:
    if not hostname:
        return False
    host = hostname.lower()
    return host == "youtube.com" or host.endswith(".youtube.com")


def normalize_youtube_url(url: str) -> str:
    """规范化 YouTube 页面中提取的链接

    - 还原 HTML 实体与 JSON 转义；
    - 展开 youtube.com/redirect?q=... 包装链接（含相对路径形式）；
    - 去掉尾随标点/引号。
    """
    normalized = html.unescape(url).replace("\\u0026", "&").strip()
    normalized = normalized.strip(_TRAILING_PUNCTUATION)
    parsed = urlparse(normalized)
    is_redirect = parsed.path == "/redirect" and (
        parsed.hostname is None or _is_youtube_host(parsed.hostname)
    )
    if is_redirect:
        target = parse_qs(parsed.query).get("q")
        if target:
            return normalize_youtube_url(target[0])
    return normalized


def _host_matches(url: str, target_host: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    target = target_host.lower()
    return host == target or host.endswith(f".{target}")


def _url_matches_pattern(url: str, pattern: str) -> bool:
    """按 host[/path] 规则匹配 URL，避免仅按子串误匹配查询参数等内容"""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    pattern_host, _, pattern_path = pattern.lower().partition("/")
    if host != pattern_host and not host.endswith(f".{pattern_host}"):
        return False
    if not pattern_path:
        return True
    return parsed.path.startswith(f"/{pattern_path.lstrip('/')}")


def extract_description_urls(video_html: str) -> list[str]:
    """从 YouTube 视频页简介中提取所有链接（兼容 ytInitialData 与播放器数据）"""
    urls: list[str] = []
    seen: set[str] = set()

    def add(raw_url: str) -> None:
        url = normalize_youtube_url(raw_url)
        if url and url not in seen:
            seen.add(url)
            urls.append(url)

    initial_data = _extract_json_assignment(video_html, "ytInitialData")
    if initial_data is not None:
        for node in _iter_description_nodes(initial_data):
            content = node.get("content")
            if isinstance(content, str):
                for raw_url in _DESCRIPTION_URL_RE.findall(content):
                    add(raw_url)
            for raw_url in _iter_url_values(node):
                add(raw_url)

    player_response = _extract_json_assignment(video_html, "ytInitialPlayerResponse")
    if player_response is not None:
        description = (player_response.get("videoDetails") or {}).get(
            "shortDescription"
        )
        if isinstance(description, str):
            for raw_url in _DESCRIPTION_URL_RE.findall(description):
                add(raw_url)

    return urls


def extract_description_links(
    video_html: str,
    patterns: tuple[str, ...] = (),
) -> list[str]:
    """从视频简介中提取链接，可按 host[/path] 规则过滤"""
    urls = extract_description_urls(video_html)
    if not patterns:
        return urls
    return [
        url
        for url in urls
        if any(_url_matches_pattern(url, pattern) for pattern in patterns)
    ]


def _find_redirect_urls(video_html: str, target_host: str) -> list[str]:
    """从 YouTube redirect 包装链接中提取目标 URL（支持多种结尾边界）"""
    escaped_host = re.escape(target_host)
    redirect_params = "|".join(_REDIRECT_PARAMS)
    delimiter = rf"(?=\\u0026|&amp;|&(?:{redirect_params})=|[\"'<>\s]|$)"
    patterns = (
        rf"q=(https?%3A%2F%2F{escaped_host}(?:%2F|%3F).*?){delimiter}",
        rf"q=(https?://{escaped_host}(?:/|\?).*?){delimiter}",
    )
    matches: list[str] = []
    for pattern in patterns:
        for raw_url in re.findall(pattern, video_html):
            url = normalize_youtube_url(unquote(raw_url))
            if _host_matches(url, target_host):
                matches.append(url)
    return matches


def extract_youtube_redirect_url(
    video_html: str,
    target_host: str,
) -> str:
    """从 YouTube 页面提取指定目标站点的 URL

    优先解析 redirect 包装链接，其次从简介中的直接链接/命令链接里查找。
    """
    matches = _find_redirect_urls(video_html, target_host)
    if not matches:
        matches = [
            url
            for url in extract_description_urls(video_html)
            if _host_matches(url, target_host)
        ]
    if not matches:
        raise ParseError(f"No {target_host} URL found")

    return matches[-1]


def extract_redirect_url_via_description_pages(
    video_html: str,
    target_host: str,
    *,
    link_patterns: tuple[str, ...],
    fetch_html: Callable[[str], str],
) -> str:
    """从视频简介中的中间页面继续提取目标站点 URL

    视频页本身找不到目标链接时，按 ``link_patterns`` 筛选简介中的中间页面，
    依次抓取并再次提取目标链接。
    """
    try:
        return extract_youtube_redirect_url(video_html, target_host)
    except ParseError as e:
        if not link_patterns:
            raise
        for page_url in extract_description_links(video_html, link_patterns):
            page_html = fetch_html(page_url)
            try:
                return extract_youtube_redirect_url(page_html, target_host)
            except ParseError:
                continue
        raise ParseError(f"No {target_host} URL found") from e


check_playlist = check_html_contains("lockupViewModel")


def get_playlist_html(http_client: HttpClient, url: str) -> str:
    playlist_html = http_client.get(url, timeout=10, check_html=check_playlist)
    return playlist_html
