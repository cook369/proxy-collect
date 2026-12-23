"""青枫资源分享站点采集器

站点已从 YouTube + paste.to 迁移到独立博客（Hugo），每日订阅链接直接
以静态 HTML 形式发布在最新文章页中，不再需要口令或 paste.to 解密。
"""

import html
import re
from urllib.parse import urljoin

from collectors.base import BaseCollector, register_collector
from collectors.mixins import HtmlParser, TwoStepCollectorMixin
from core.models import DownloadTask

# 文章链接形如 /posts/2026-12-23-node/
_POST_LINK_RE = re.compile(
    r"""href=["']([^"']*?/posts/(\d{4}-\d{2}-\d{2})-node/?)["']"""
)

_CLASH_LINK_XPATH = (
    'string((//strong[contains(translate(., "CLASH", "clash"), "clash")]'
    '/parent::*//span[contains(@class, "node-url")])[1])'
)
_V2RAY_LINK_XPATH = (
    'string((//strong[contains(translate(., "V2RAY", "v2ray"), "v2ray")]'
    '/parent::*//span[contains(@class, "node-url")])[1])'
)


@register_collector
class QFZYFXCollector(TwoStepCollectorMixin, BaseCollector):
    """青枫资源分享站点采集器"""

    name = "qfzyfx"
    home_page = "https://www.qfnode.dpdns.org/"

    def get_today_url(self, home_html: str) -> str | None:
        """从首页提取最新文章链接"""
        candidates = _POST_LINK_RE.findall(home_html)
        if not candidates:
            return None

        # 选择日期最新的一篇，避免依赖首页排序
        href, _ = max(candidates, key=lambda item: item[1])
        return urljoin(self.home_page, html.unescape(href))

    def parse_download_tasks(self, today_html: str) -> list[DownloadTask]:
        """从文章页解析 Clash / V2Ray 订阅链接"""
        parser = HtmlParser(today_html, self.name)
        clash_url = (parser.xpath(_CLASH_LINK_XPATH) or "").strip()
        v2ray_url = (parser.xpath(_V2RAY_LINK_XPATH) or "").strip()

        if not clash_url and not v2ray_url:
            raise ValueError("No subscription links found on today page")

        missing = [
            label
            for label, url in (("Clash", clash_url), ("V2Ray", v2ray_url))
            if not url
        ]
        if missing:
            raise ValueError(f"Missing subscription link(s): {', '.join(missing)}")

        return [
            DownloadTask(filename="clash.yaml", url=clash_url),
            DownloadTask(filename="v2ray.txt", url=v2ray_url),
        ]