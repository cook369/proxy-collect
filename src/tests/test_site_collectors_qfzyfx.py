"""青枫资源分享采集器测试"""

from unittest.mock import Mock

import pytest

from collectors.sites.qfzyfx import QFZYFXCollector
from core.interfaces import HttpClient

HOME_HTML = """
<html><body>
<a aria-label="post link to 2026年12月23日更新 308+ 免费节点订阅" href="https://www.qfnode.dpdns.org/posts/2026-12-23-node/">12-23</a>
<a aria-label="post link to 2026年12月22日更新 307+ 免费节点订阅" href="https://www.qfnode.dpdns.org/posts/2026-12-22-node/">12-22</a>
<a aria-label="other post" href="https://www.qfnode.dpdns.org/posts/2026-12-24-other/">other</a>
</body></html>
"""

POST_HTML = """
<html><head><title>2026年12月23日更新 青枫资源分享</title></head><body>
<div class="secret-content">
  <div><strong>Clash订阅：</strong> <span class="node-url">https://shz.al/JQs6</span></div>
  <div><strong>V2Ray订阅：</strong> <span class="node-url">https://shz.al/3Sww</span></div>
</div>
</body></html>
"""


def test_get_today_url_selects_first_matching_post():
    collector = QFZYFXCollector(http_client=Mock(spec=HttpClient))

    assert (
        collector.get_today_url(HOME_HTML)
        == "https://www.qfnode.dpdns.org/posts/2026-12-23-node/"
    )


def test_get_today_url_returns_none_without_post_link():
    collector = QFZYFXCollector(http_client=Mock(spec=HttpClient))

    assert collector.get_today_url("<html><body>empty</body></html>") is None


def test_parse_download_tasks_extracts_hidden_node_urls():
    collector = QFZYFXCollector(http_client=Mock(spec=HttpClient))

    tasks = collector.parse_download_tasks(POST_HTML)

    assert [(task.filename, task.url) for task in tasks] == [
        ("clash.yaml", "https://shz.al/JQs6"),
        ("v2ray.txt", "https://shz.al/3Sww"),
    ]


def test_parse_download_tasks_raises_when_no_links_found():
    collector = QFZYFXCollector(http_client=Mock(spec=HttpClient))

    with pytest.raises(ValueError, match="No subscription links"):
        collector.parse_download_tasks("<html><body>no links</body></html>")


def test_parse_download_tasks_does_not_steal_link_from_next_section():
    collector = QFZYFXCollector(http_client=Mock(spec=HttpClient))
    html = """
    <html><body>
      <div><strong>Clash订阅：</strong></div>
      <div><strong>V2Ray订阅：</strong> <span class="node-url">https://shz.al/3Sww</span></div>
    </body></html>
    """

    with pytest.raises(ValueError, match="Missing subscription link"):
        collector.parse_download_tasks(html)


def test_get_download_tasks_fetches_post_page():
    mock_http_client = Mock(spec=HttpClient)
    mock_http_client.get.side_effect = [HOME_HTML, POST_HTML]
    collector = QFZYFXCollector(http_client=mock_http_client)
    collector.skip_if_cached = Mock()

    tasks = collector.get_download_tasks()

    assert collector.today_page == "https://www.qfnode.dpdns.org/posts/2026-12-23-node/"
    assert collector.title == "2026年12月23日更新 青枫资源分享"
    assert [task.url for task in tasks] == ["https://shz.al/JQs6", "https://shz.al/3Sww"]