# AGENTS.md

本文件为仓库内 AI 编程代理提供工作约定。项目使用 Python 3.13 + uv，从各站点采集免费代理订阅并生成 Clash / V2Ray 配置；GitHub Actions 定时运行，结果发布到独立的 `dist` 分支。

## 常用命令

所有命令在 `src/` 下执行（`pyproject.toml` 在仓库根目录，uv 会自动向上查找）：

```bash
cd src
uv sync --locked
uv run main.py
uv run main.py --proxy
uv run main.py --list
uv run main.py --site cfmeme nodefree
uv run main.py --workers 8
uv run pytest
```

- 调试日志：`LOG_LEVEL=DEBUG uv run main.py --proxy`
- 强制刷新代理缓存：`uv run main.py --proxy --no-proxy-cache`
- 配置定义在 `src/config/settings.py`，支持 `.env` 和环境变量，前缀为 `APP_` / `PROXY_` / `COLLECTOR_`

## 架构速览

- `core/`: Protocol 接口、数据模型、异常
- `config/`: Pydantic 配置
- `services/`: HTTP 与代理池、代理验证/缓存、manifest、Paste.to 解密、文件后处理、README 生成
- `collectors/`: 采集器基类、Mixin 和 `sites/` 站点插件
- `utils/`: XPath/正则提取、HTML 校验、YouTube 解析、Paste.to 与口令爆破工具
- `dist/`: 输出 `{site}/clash.yaml`、`{site}/v2ray.txt`、`manifest.json`、`proxy_cache.json`

主流程：`main.py` 并发运行采集器 → 下载并校验文件 → `FileProcessor` 在 `clash.yaml` 注入订阅信息节点/代理组 → 更新 `manifest.json` → `ReadmeService` 更新根目录 `README.md`。

## 采集器约定

- 新采集器放在 `src/collectors/sites/`，继承 `BaseCollector` 并用 `@register_collector` 注册；`name` 必须唯一（用于目录名和 CLI）。
- 输出文件名统一为 `clash.yaml` / `v2ray.txt`，通过 `DownloadTask` 返回。
- 两步采集（首页 → 今日页 → 下载）优先使用 `TwoStepCollectorMixin`：实现 `get_today_url()` 和 `parse_download_tasks()`；`today_page`、`title` 由 Mixin 自动维护，`title` 默认取 `<title>`，可用 `title_xpath` 覆盖。
- HTML 解析使用 `HtmlParser`（缓存解析树）；`xpath()` 返回首个匹配或默认值，`xpath_all()` 返回列表。
- 选择器按**当前站点结构**编写：优先通用/隐式规则，特殊站点无法匹配时才写专用规则；只采集最新页面，取第一条匹配，不写多路径回退、隐式 `urljoin` 或旧结构兼容。站点改版时直接更新对应采集器。
- `fetch_html()` 已封装代理轮换、重试和 `check_html` 校验；需要页面关键字校验时传 `check_html=check_html_contains("关键字")`。二进制下载用 `fetch_data()`。
- 缓存：设置 `today_page` 后调用 `skip_if_cached()`；命中时抛出 `CachedCollectorResult`，由 `BaseCollector.run()` 转为 `from_cache=True` 的结果，主流程跳过 `FileProcessor`。
- `DownloadTask.processor` 可用于下载后内容转换（例如 `create_regex_extractor()`）。

### 特殊采集模式

- YouTube 播放列表：继承 `YouTubePasteToCollector`（`xqkxw`、`zyfxs`）；需要自定义首页提取或中间页链接时继承 `YouTubeBaseCollector`（`fxrj`）。
  - 播放列表解析基于 `ytInitialData` 中的 `lockupViewModel`（旧 `playlistVideoRenderer` 不再使用）；`utils.youtube.get_playlist_html()` 使用 `check_html_contains("lockupViewModel")` 校验，`YouTubeBaseCollector` 默认用 `home_check_keyword="免费节点"` 校验首页。
  - `zyfxs` 视频页没有 `paste.to` 时，通过 `extract_redirect_url_via_description_pages()` 跟随简介中的 YouTube 帖子页；`link_patterns` 为空时直接失败，不抓取全部简介 URL。
- Paste.to 解密统一走 `PasteToService`；固定口令设置 `paste_to_password`，否则默认 4 位数字并发爆破，可通过 `paste_to_password_strategy` 覆盖。`xz168` 是 `TwoStepCollectorMixin + PasteToService` 的站点示例。
- 其他口令爆破（如 `jcnode`、`yudou`）复用 `utils.passwords.brute_force_password()` 和策略类，并发数由 `COLLECTOR_HTTP_PASSWORD_WORKERS` 控制。
- 直接按日期构造 URL 的站点参考 `jichangx.py`，不需要额外 Mixin。

## 输出与后处理

- `FileProcessor` 在 `clash.yaml` 注入“更新时间/站点/采集地址”占位节点和“订阅信息”代理组，重复处理会先移除旧注入，避免重复。
- `ReadmeService` 根据 manifest 生成根目录 README 的采集状态表和订阅链接。
- 仓库通过 `.gitattributes` 统一 LF 行尾。

## GitHub Actions

- `.github/workflows/collect.yml`：推送 `develop`、定时任务（凌晨加密时段每 30 分钟 + 其余每 2 小时）及手动触发（可指定 `source-branch` 默认 `develop`、`target-branch` 默认 `dist`）。运行前从目标分支恢复 `dist/` 和 `README.md`，运行 `main.py --proxy` 后将 `dist/`、`README.md`、`.github/` 强制推送到孤儿目标分支，源码分支不受影响。
- `.github/workflows/clean.yml`：每日清理超过 3 天的旧 workflow 运行记录，至少保留 20 条。
- `.github/workflows/codeql.yml`：对 `develop` 的 push/PR（涉及 `src/**`、`pyproject.toml`、`uv.lock`）执行 CodeQL Python 分析。

## 添加新采集器

1. 在 `src/collectors/sites/` 新建文件并实现采集器，使用 `@register_collector`。
2. 选择合适的 `BaseCollector` / `TwoStepCollectorMixin` / YouTube 基类。
3. 按当前站点结构编写 XPath/正则，返回 `clash.yaml`、`v2ray.txt` 任务。
4. 在 `src/tests/` 添加对应单测，运行 `cd src && uv run pytest`。