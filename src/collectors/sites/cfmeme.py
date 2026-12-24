"""CFMem 采集器"""

import html
from urllib.parse import urljoin

from collectors.base import BaseCollector, register_collector
from collectors.mixins import HtmlParser, TwoStepCollectorMixin
from core.models import DownloadTask


@register_collector
class CfmemeCollector(TwoStepCollectorMixin, BaseCollector):
    """CFMem 站点采集器"""

    name = "cfmeme"
    home_page = "https://www.cfmem.com"

    def get_today_url(self, home_html: str) -> str | None:
        """从首页获取今日链接"""
        parser = HtmlParser(home_html, self.name)
        href = parser.xpath('//a[text()[contains(., "免费节点订阅")]]/@href')
        if not href:
            return None
        # 首页文章链接为相对路径（页面无 <base> 标签），XPath 无法补齐域名
        return urljoin(self.home_page, html.unescape(href.strip()))

    def parse_download_tasks(self, today_html: str) -> list[DownloadTask]:
        """从今日页面解析下载任务"""
        parser = HtmlParser(today_html, self.name)
        rules = {
            "v2ray.txt": 'string((//a[normalize-space(text())="V2Ray"]/@href)[1])',
            "clash.yaml": (
                'string((//a[normalize-space(text())="Clash / Mihomo"]/@href)[1])'
            ),
        }

        tasks: list[DownloadTask] = []
        for filename, xpath_expr in rules.items():
            url = parser.xpath(xpath_expr)
            if url and url.strip():
                tasks.append(DownloadTask(filename=filename, url=url.strip()))

        return tasks
