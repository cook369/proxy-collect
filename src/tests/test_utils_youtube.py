"""YouTube 采集辅助函数测试"""

import json
from unittest.mock import Mock

import pytest

from core.exceptions import ParseError
from utils.youtube import (
    extract_description_links,
    extract_description_urls,
    extract_redirect_url_via_description_pages,
    extract_youtube_redirect_url,
    find_latest_video_url,
    get_playlist_videos,
    normalize_youtube_url,
)


def test_get_playlist_videos_rejects_compact_renderer_html():
    html = (
        '"playlistVideoRenderer":{"videoId":"OLDER",'
        '"title":{"runs":[{"text":"旧视频 免费节点"}]}}'
    )

    with pytest.raises(ParseError, match="ytInitialData"):
        get_playlist_videos(html)


def test_find_latest_video_url_can_reverse_initial_data_order():
    data = {
        "contents": {
            "twoColumnBrowseResultsRenderer": {
                "tabs": [
                    {
                        "tabRenderer": {
                            "content": {
                                "sectionListRenderer": {
                                    "contents": [
                                        {
                                            "itemSectionRenderer": {
                                                "contents": [
                                                    {
                                                        "lockupViewModel": {
                                                            "contentId": "OLDER",
                                                            "metadata": {
                                                                "lockupMetadataViewModel": {
                                                                    "title": {
                                                                        "content": "节点分享 免费节点"
                                                                    }
                                                                }
                                                            },
                                                        }
                                                    },
                                                    {
                                                        "lockupViewModel": {
                                                            "contentId": "LATEST",
                                                            "metadata": {
                                                                "lockupMetadataViewModel": {
                                                                    "title": {
                                                                        "content": "资源分享师 节点分享 免费节点"
                                                                    }
                                                                }
                                                            },
                                                        }
                                                    },
                                                ]
                                            }
                                        }
                                    ]
                                }
                            }
                        }
                    }
                ]
            }
        }
    }
    html = f"<script>var ytInitialData = {json.dumps(data)};</script>"

    assert find_latest_video_url(
        html,
        ("节点分享", "免费节点"),
        reverse=True,
    ) == (
        "https://www.youtube.com/watch?v=LATEST",
        "资源分享师 节点分享 免费节点",
    )


def test_find_latest_video_url_matches_all_keywords():
    data = {
        "contents": {
            "twoColumnBrowseResultsRenderer": {
                "tabs": [
                    {
                        "tabRenderer": {
                            "content": {
                                "sectionListRenderer": {
                                    "contents": [
                                        {
                                            "itemSectionRenderer": {
                                                "contents": [
                                                    {
                                                        "lockupViewModel": {
                                                            "contentId": "MATCH",
                                                            "metadata": {
                                                                "lockupMetadataViewModel": {
                                                                    "title": {
                                                                        "content": "最新节点分享 免费节点"
                                                                    }
                                                                }
                                                            },
                                                        }
                                                    }
                                                ]
                                            }
                                        }
                                    ]
                                }
                            }
                        }
                    }
                ]
            }
        }
    }
    html = f"<script>var ytInitialData = {json.dumps(data)};</script>"

    assert find_latest_video_url(
        html,
        ("最新节点分享", "免费节点"),
        reverse=False,
    ) == (
        "https://www.youtube.com/watch?v=MATCH",
        "最新节点分享 免费节点",
    )


def test_find_latest_video_url_raises_parse_error_when_no_match():
    data = {
        "contents": {
            "twoColumnBrowseResultsRenderer": {
                "tabs": [
                    {
                        "tabRenderer": {
                            "content": {
                                "sectionListRenderer": {
                                    "contents": [
                                        {
                                            "itemSectionRenderer": {
                                                "contents": [
                                                    {
                                                        "lockupViewModel": {
                                                            "contentId": "IGNORE",
                                                            "metadata": {
                                                                "lockupMetadataViewModel": {
                                                                    "title": {
                                                                        "content": "其它视频 节点分享"
                                                                    }
                                                                }
                                                            },
                                                        }
                                                    }
                                                ]
                                            }
                                        }
                                    ]
                                }
                            }
                        }
                    }
                ]
            }
        }
    }
    html = f"<script>var ytInitialData = {json.dumps(data)};</script>"

    with pytest.raises(ParseError, match="No matching YouTube playlist video"):
        find_latest_video_url(
            html,
            ("最新节点分享", "免费节点"),
            reverse=False,
        )


def test_extract_youtube_redirect_url_decodes_target_url():
    html = (
        r'<a href="/redirect?q=https%3A%2F%2Fpaste.to%2F%3Fabc123'
        r'%23FragmentKey\u0026redir_token=x">'
    )

    assert (
        extract_youtube_redirect_url(
            html,
            "paste.to",
        )
        == "https://paste.to/?abc123#FragmentKey"
    )


def test_extract_youtube_redirect_url_stops_at_quote_boundary():
    html = (
        r'"url":"https://www.youtube.com/redirect?event=backstage_event'
        r"\u0026q=https%3A%2F%2Fpaste.to%2F%3Fabc123%235jcLGtArjmGNKi"
        r'","target":"TARGET_NEW_WINDOW"'
    )

    assert (
        extract_youtube_redirect_url(html, "paste.to")
        == "https://paste.to/?abc123#5jcLGtArjmGNKi"
    )


def test_extract_description_urls_from_yt_initial_data():
    data = {
        "contents": {
            "attributedDescription": {
                "content": "节点信息见帖子",
                "commandRuns": [
                    {
                        "onTap": {
                            "innertubeCommand": {
                                "urlEndpoint": {
                                    "url": "https://www.youtube.com/post/UgkABC"
                                },
                                "commandMetadata": {
                                    "webCommandMetadata": {
                                        "url": (
                                            "https://www.youtube.com/redirect"
                                            "?q=https%3A%2F%2Fwww.qfnode.dpdns.org%2F"
                                        )
                                    }
                                },
                            }
                        }
                    }
                ],
            }
        }
    }
    html = f"<script>var ytInitialData = {json.dumps(data)};</script>"

    assert extract_description_urls(html) == [
        "https://www.youtube.com/post/UgkABC",
        "https://www.qfnode.dpdns.org/",
    ]
    assert extract_description_links(html, ("youtube.com/post/",)) == [
        "https://www.youtube.com/post/UgkABC"
    ]
    # 仅按 host[/path] 匹配，查询参数中的同名子串不应命中
    data_with_query = {
        "attributedDescription": {
            "content": "https://example.com/?next=youtube.com/post/x",
        }
    }
    html_with_query = (
        f"<script>var ytInitialData = {json.dumps(data_with_query)};</script>"
    )
    assert extract_description_links(html_with_query, ("youtube.com/post/",)) == []


def test_extract_youtube_redirect_url_falls_back_to_description_content():
    data = {
        "attributedDescription": {
            "content": "下载地址：https://paste.to/?abc123#FragmentKey",
        }
    }
    html = f"<script>var ytInitialData = {json.dumps(data)};</script>"

    assert (
        extract_youtube_redirect_url(html, "paste.to")
        == "https://paste.to/?abc123#FragmentKey"
    )


def test_extract_youtube_redirect_url_from_player_short_description():
    data = {"videoDetails": {"shortDescription": "https://paste.to/?xyz#key。"}}
    html = f"<script>var ytInitialPlayerResponse = {json.dumps(data)};</script>"

    assert (
        extract_youtube_redirect_url(html, "paste.to") == "https://paste.to/?xyz#key"
    )


def test_normalize_youtube_url_expands_redirect_and_strips_punctuation():
    assert (
        normalize_youtube_url(
            "https://www.youtube.com/redirect?q=https%3A%2F%2Fexample.com%2Fa%2F"
        )
        == "https://example.com/a/"
    )
    assert (
        normalize_youtube_url("/redirect?q=https%3A%2F%2Fexample.com%2Frel")
        == "https://example.com/rel"
    )
    assert normalize_youtube_url('"https://example.com/a/",') == "https://example.com/a/"
    assert (
        normalize_youtube_url("https://evilyoutube.com/redirect?q=https%3A%2F%2Fx")
        == "https://evilyoutube.com/redirect?q=https%3A%2F%2Fx"
    )


def test_extract_redirect_url_via_description_pages_follows_matching_page():
    data = {
        "attributedDescription": {
            "content": "帖子：https://www.youtube.com/post/UgkABC",
        }
    }
    html = f"<script>var ytInitialData = {json.dumps(data)};</script>"
    post_html = (
        r'"url":"https://www.youtube.com/redirect?q='
        r'https%3A%2F%2Fpaste.to%2F%3Fabc%23key"'
    )
    fetched = []

    def fetch_html(url: str) -> str:
        fetched.append(url)
        return post_html

    assert (
        extract_redirect_url_via_description_pages(
            html,
            "paste.to",
            link_patterns=("youtube.com/post/",),
            fetch_html=fetch_html,
        )
        == "https://paste.to/?abc#key"
    )
    assert fetched == ["https://www.youtube.com/post/UgkABC"]


def test_extract_redirect_url_via_description_pages_raises_without_match():
    html = "<script>var ytInitialData = {};</script>"

    with pytest.raises(ParseError, match="No paste.to URL found"):
        extract_redirect_url_via_description_pages(
            html,
            "paste.to",
            link_patterns=("youtube.com/post/",),
            fetch_html=lambda _: "",
        )


def test_extract_redirect_url_via_description_pages_skips_fallback_without_patterns():
    html = "<script>var ytInitialData = {};</script>"
    fetch_html = Mock()

    with pytest.raises(ParseError, match="No paste.to URL found"):
        extract_redirect_url_via_description_pages(
            html,
            "paste.to",
            link_patterns=(),
            fetch_html=fetch_html,
        )
    fetch_html.assert_not_called()


def test_extract_youtube_redirect_url_keeps_raw_query_params():
    html = (
        'href="/redirect?q=https://paste.to/?a=1&b=2'
        '&redir_token=xyz&v=abc">'
    )

    assert extract_youtube_redirect_url(html, "paste.to") == (
        "https://paste.to/?a=1&b=2"
    )
