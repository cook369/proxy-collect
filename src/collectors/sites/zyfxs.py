"""资源分享师站点采集器"""

from collectors.base import YouTubePasteToCollector, register_collector
from core.models import DownloadTask
from utils.extractors import create_download_tasks_from_regex_rules
from utils.youtube import (
    YOUTUBE_POST_URL_PATTERN,
    extract_redirect_url_via_description_pages,
)


@register_collector
class ZYFXSCollector(YouTubePasteToCollector):
    """资源分享师站点采集器"""

    name = "zyfxs"
    home_page = (
        "https://www.youtube.com/playlist?list=PLFF7T03a7nnF-5POF9QxmABrzSKGy8fhC"
    )
    playlist_keywords = ("免费节点",)

    def extract_redirect_url(self, video_html: str) -> str:
        """视频页没有 paste.to 时，从简介中的 YouTube 帖子页继续提取"""
        return extract_redirect_url_via_description_pages(
            video_html,
            self.redirect_target_host,
            link_patterns=(YOUTUBE_POST_URL_PATTERN,),
            fetch_html=self.fetch_html,
        )

    def parse_subscription_tasks(self, content: str) -> list[DownloadTask]:
        """从解密后的分享内容提取订阅链接"""
        patterns = {
            "v2ray.txt": r"v2ray.*?(https?://[^\s<>'\"，）)]+)(?:\\n|\n|$)",
            "clash.yaml": r"clash.*?(https?://[^\s<>'\"，）)]+)(?:\\n|\n|$)",
        }
        return create_download_tasks_from_regex_rules(content, patterns)
