"""两步采集器测试 - CFMem 和 La85"""

from unittest.mock import Mock

from collectors.sites.cfmeme import CfmemeCollector
from collectors.sites.s_85la import S85LaCollector
from core.interfaces import HttpClient


class TestCfmemeCollector:
    """CfmemeCollector 测试类"""

    def test_get_today_url(self):
        """测试从首页获取今日链接"""
        mock_http_client = Mock(spec=HttpClient)
        collector = CfmemeCollector(http_client=mock_http_client)

        home_html = """
        <html>
            <body>
                <a href="/categories/free/">免费节点</a>
                <a href="/nodes/2026-12-24-0800/">2026年12月24日免费节点订阅（08:00）</a>
                <a href="/nodes/2026-12-23-2000/">2026年12月23日免费节点订阅（20:00）</a>
            </body>
        </html>
        """

        today_url = collector.get_today_url(home_html)
        assert today_url == "https://www.cfmem.com/nodes/2026-12-24-0800/"

    def test_get_today_url_not_found(self):
        """测试首页未找到链接的情况"""
        mock_http_client = Mock(spec=HttpClient)
        collector = CfmemeCollector(http_client=mock_http_client)

        home_html = "<html><body>No links</body></html>"

        # 现在返回 None 而不是抛出异常
        result = collector.get_today_url(home_html)
        assert result is None

    def test_parse_download_tasks_nodebuf_links(self):
        """测试解析新版 nodebuf 订阅链接"""
        mock_http_client = Mock(spec=HttpClient)
        collector = CfmemeCollector(http_client=mock_http_client)
        collector.today_page = "https://www.cfmem.com/nodes/2026-12-24-0800/"
        token = "2a4f3a180e8af52cecffa87b2efe69aa1875248d7d87fa2ce5c37b24b3ed5122"
        today_html = f"""
        <html><body>
            <a href="https://nodebuf.com/node-sub/{token}/mihomo">Clash / Mihomo</a>
            <a href="https://nodebuf.com/node-sub/{token}/v2ray">V2Ray</a>
            <a href="https://nodebuf.com/node-sub/{token}/singbox">sing-box</a>
        </body></html>
        """

        tasks = collector.parse_download_tasks(today_html)

        assert [(task.filename, task.url) for task in tasks] == [
            ("v2ray.txt", f"https://nodebuf.com/node-sub/{token}/v2ray"),
            ("clash.yaml", f"https://nodebuf.com/node-sub/{token}/mihomo"),
        ]
        assert all(task.processor is None for task in tasks)

    def test_parse_download_tasks_ignores_other_label_links(self):
        """测试仅按精确标签选择下载链接，忽略包含关键字的其它链接"""
        mock_http_client = Mock(spec=HttpClient)
        collector = CfmemeCollector(http_client=mock_http_client)
        collector.today_page = "https://www.cfmem.com/nodes/2026-12-24-0800/"
        today_html = """
        <html><body>
            <a href="https://example.com/v2ray-guide">V2Ray 教程</a>
            <a href="https://example.com/v2ray">其它站点</a>
            <a href="https://nodebuf.com/node-sub/token/mihomo">Clash / Mihomo</a>
            <a href="https://nodebuf.com/node-sub/token/v2ray">V2Ray</a>
        </body></html>
        """

        tasks = collector.parse_download_tasks(today_html)

        assert {task.filename: task.url for task in tasks} == {
            "v2ray.txt": "https://nodebuf.com/node-sub/token/v2ray",
            "clash.yaml": "https://nodebuf.com/node-sub/token/mihomo",
        }

    def test_collector_name(self):
        """测试采集器名称"""
        mock_http_client = Mock(spec=HttpClient)
        collector = CfmemeCollector(http_client=mock_http_client)

        assert collector.name == "cfmeme"
        assert collector.home_page == "https://www.cfmem.com"


class TestLa85Collector:
    """La85Collector 测试类"""

    def test_get_today_url(self):
        """测试从首页获取今日链接"""
        mock_http_client = Mock(spec=HttpClient)
        collector = S85LaCollector(http_client=mock_http_client)

        home_html = """
        <html>
            <body>
                <a href="https://www.85la.com/2026/01/today.html">免费节点 高速节点</a>
            </body>
        </html>
        """

        today_url = collector.get_today_url(home_html)
        assert today_url == "https://www.85la.com/2026/01/today.html"

    def test_get_today_url_not_found(self):
        """测试首页未找到链接的情况"""
        mock_http_client = Mock(spec=HttpClient)
        collector = S85LaCollector(http_client=mock_http_client)

        home_html = "<html><body>No links</body></html>"

        # 现在返回 None 而不是抛出异常
        result = collector.get_today_url(home_html)
        assert result is None

    def test_parse_download_tasks(self):
        """测试解析下载任务"""
        mock_http_client = Mock(spec=HttpClient)
        collector = S85LaCollector(http_client=mock_http_client)

        today_html = """
        <html>
            <body>
                <h3>V2ray 订阅地址</h3>
                <a href="https://example.com/v2ray.txt">V2Ray Link</a>
                <h3>Clash.Mihomo 订阅地址</h3>
                <a href="https://example.com/clash.yaml">Clash Link</a>
            </body>
        </html>
        """

        tasks = collector.parse_download_tasks(today_html)

        assert len(tasks) == 2
        filenames = [t.filename for t in tasks]
        urls = [t.url for t in tasks]
        assert "v2ray.txt" in filenames
        assert "clash.yaml" in filenames
        assert "https://example.com/v2ray.txt" in urls
        assert "https://example.com/clash.yaml" in urls

    def test_collector_name(self):
        """测试采集器名称"""
        mock_http_client = Mock(spec=HttpClient)
        collector = S85LaCollector(http_client=mock_http_client)

        assert collector.name == "85la"
        assert collector.home_page == "https://www.85la.com"
