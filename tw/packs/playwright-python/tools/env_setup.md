# 环境引导（playwright-python 域）— /tw:env-setup Step 3 执行权威

> 原则：逐项体检 → 汇总报告 → 逐项用户确认 → 执行 → 复检。
> 生成文件一律"先展示内容后落盘"；已有文件只增量补（如给已有 conftest 追加钩子段），
> 禁止整体覆盖。安全红线：生成的任何文件不写明文密码/密钥，账号走环境变量。

## 体检清单（E1–E8）

| # | 项 | 缺失影响 | 缺失可否继续 |
|---|---|---|---|
| E1 | Python 依赖 | codegen/pytest 无法运行 | ❌ 阻断（录制/验证都不可用） |
| E2 | 浏览器内核 | codegen/用例启动失败 | ❌ 阻断 |
| E3 | pytest 配置 | 收集不到用例、marker 告警 | ⚠️ 可用裸命令凑合，建议补 |
| E4 | conftest 钩子/fixture | stage5/record-run 失去失败现场；登录复用降级 | ⚠️ 不阻断（有兜底） |
| E5 | 目录骨架 | 代码没地方放、产出物路径混乱 | ⚠️ 阶段命令会现建，建议一次补齐 |
| E6 | base_url | 录制/独立 record 每次都要人工答 URL | ⚠️ 不阻断 |
| E7 | Playwright MCP | 三级定位符策略降为 page_cache/录制产物 | ⚠️ 不阻断 |
| E8 | 登录方法 | 录制后处理保留原始登录代码（优先级 4） | ⚠️ 不阻断 |

### E1 Python 依赖

检测：
```bash
grep -E "playwright|pytest-playwright|pytest" requirements.txt pyproject.toml 2>/dev/null
python -c "import playwright, pytest" 2>&1
```

缺失 → 补齐动作（确认后）：
```bash
pip install playwright pytest pytest-playwright
```
项目用 requirements.txt 管理的，同步追加条目（版本以 `pip show <pkg>` 实际输出为准，
不凭空写版本号）。allure-pytest 等报告类依赖**不主动装**，用户要才加。

### E2 浏览器内核

检测：`playwright --version` 成功后检查内核缓存
（Windows：`%USERPROFILE%\AppData\Local\ms-playwright`；Linux/Mac：`~/.cache/ms-playwright`）。

缺失 → `playwright install chromium`。
项目若走 channel（chrome/msedge，看 profile.run.device 或存量配置）则
`playwright install --with-deps chromium` 之外再确认 channel 浏览器本机在位，不重复装。

### E3 pytest 配置

检测：`pytest.ini` / `pyproject.toml [tool.pytest.ini_options]` / `setup.cfg [tool:pytest]` 任一存在。

缺失 → 生成最小 pytest.ini（先展示）：
```ini
[pytest]
testpaths = <profile.paths.test_root>
addopts = -v
```
不加未经确认的 marker/addopts（allure、--browser 等由用户后续按需补）。

### E4 conftest.py（关键项）

检测（三项能力分开看，逐项报告）：
1. `pytest_runtest_makereport` 钩子或 `screenshot` 关键词 —— stage5/record-run
   失败现场抓取（截图 + DOM → screenshots/）依赖它
2. 登录态 fixture（`def auth` / `def logged_page` 等）—— 录制后处理"复用已有
   登录方法"的优先级 1
3. `base_url` / page 工厂类 fixture

补齐动作：
- 无 conftest → 按下方骨架生成（位置：profile.paths.test_root；test_root 不在
  Python 路径惯例内时放项目根，与 pytest.ini 的 rootdir 对齐）
- 已有 conftest 但缺钩子 → **只提议增量追加** makereport 段，展示 diff，不动已有内容
- 登录 fixture：默认生成**占位版**（定位符标 TODO、账号读环境变量）；用户提供了
  真实登录页信息才填实

conftest 骨架（生成前按项目实际调整占位符并展示）：
```python
"""conftest.py — TW /tw:env-setup 生成，按项目实际调整。"""
import os
from pathlib import Path

import pytest

BASE_URL = os.getenv("TW_BASE_URL", "<profile.run.base_url>")
SCREENSHOT_DIR = Path("<profile.paths.screenshot_dir，默认 screenshots/>")


# —— 失败现场抓取：失败自动存截图 + DOM（stage5/record-run 依赖）——
@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" and report.failed:
        # 项目用自研 browser fixture 时，把 "page" 换成对应 funcargs 键名
        page = item.funcargs.get("page")
        if page:
            SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
            safe = item.name.replace("[", "_").replace("]", "_").replace("/", "_")
            try:
                page.screenshot(path=str(SCREENSHOT_DIR / f"{safe}.png"))
                (SCREENSHOT_DIR / f"{safe}.html").write_text(
                    page.content(), encoding="utf-8"
                )
            except Exception:
                pass  # 页面已关闭等场景静默跳过，不影响测试报告


# —— 登录态 fixture（占位：定位符按实际登录页调整；账号走环境变量，禁明文）——
@pytest.fixture
def auth_page(page):  # 依赖 pytest-playwright 的 page fixture
    page.goto(BASE_URL)
    page.get_by_placeholder("用户名").fill(os.getenv("TW_USER", ""))
    page.get_by_placeholder("密码").fill(os.getenv("TW_PASS", ""))
    page.get_by_role("button", name="登录").click()
    # TODO: 按实际登录页调整定位符与等待
    yield page
```

生成后把 `SCREENSHOT_DIR` 加入**项目根** `.gitignore`（screenshots/ 不进 git）。
`page_cache/` 由 `/tw:new-feature` 写进 `.claude/workflows/.gitignore`——**存量项目
（已接入、不会重跑 new-feature）在此顺带补一次**：检查 `.claude/workflows/.gitignore`
是否含 `page_cache/`，缺则追加（录制工作流同理查 `.claude/record-workflows/.gitignore`，
并顺带确认含 `storage_state.json`——阶段 1 `--save-storage` 产出的登录态文件含
auth token，不进 git）。
见 `tw/protocols/dump-artifact-protocol.md` §7。

### E5 目录骨架

按 profile.paths 检测并创建（含 `.gitkeep`）：`test_root` / `page_objects` / `utils` /
`data`（可选）/ `screenshot_dir`（默认 `screenshots/`）。
profile.paths 有空位 → 先问用户目录放哪，回写 profile 后再建（Step 4 落盘）。

### E6 base_url

检测 `profile.run.base_url`。缺失 → 询问用户被测系统入口地址 → Step 4 回写
`run.base_url`。同时确认环境变量兜底名（骨架 conftest 用 `TW_BASE_URL`，
项目已有自己的方案就沿用项目的）。

### E7 Playwright MCP（web 端）

检测：项目 `.mcp.json` 是否含 playwright MCP（`@playwright/mcp`），或
`claude mcp list` 输出中有无 playwright 条目。

缺失 → 提示（不强制安装）：
```
🌐 未检测到 Playwright MCP
━━━━━━━━━━━━━━━━━━━━━━━━━━
推荐配置（阶段 3/4 实时 a11y 树 + 定位符生成 + dump-page 首选通道）：
  claude mcp add playwright -- npx -y @playwright/mcp@latest
配置后重启 Claude Code 生效。

若暂不配置：三级定位符策略自动降级为 page_cache/录制产物提取
（先跑 /tw:dump-page 独立脚本直连抓页面），工作流不阻断。
━━━━━━━━━━━━━━━━━━━━━━━━━━
```

### E8 登录方法

检测：
```bash
grep -rn "class LoginPage" --include="*.py" .
grep -rn "def login(" --include="*.py" .
grep -rn "def auth" --include="conftest.py" .
```

缺失 → **只提示不强行生成**（E4 的占位 fixture 已给出台阶）：
录制后处理将走优先级 4（保留录制的登录代码原样），建议阶段 3 开发时封装成
auth fixture 或 `pages/login_page.py` 的 `LoginPage.login()`。

## 补齐报告格式（Step 3 结束时输出）

```
🩺 环境体检报告（playwright-python）
━━━━━━━━━━━━━━━━━━━━━━━━━━
| # | 项 | 状态 | 动作/影响 |
| E1 | Python 依赖 | ✅已具备 / 🔧已补 / ⏭️跳过(影响) | ... |
| ...E2–E8 同格式 |
━━━━━━━━━━━━━━━━━━━━━━━━━━
待回写 profile：<字段清单>（Step 4 展示 diff 后落盘）
```

## 出口标准

- E1 + E2 必须通过——用户拒绝安装时明确告知：录制工作流与阶段 5 验证**不可用**
- E4 钩子缺失只降级现场抓取（兜底走 MCP snapshot / `pytest --trace`），不阻断
- E7 缺失只降级定位符来源（page_cache），不阻断
- 全部处理完 → 提示重新调用原来被"缺环境"卡住的命令（如 `/tw:record-capture`）

## Exit Gate 输入（回传给 /tw:env-setup Step 4/5）

- profile 回写字段清单（base_url / test_command / screenshot_dir / device...）
- 坑点候选：环境补齐中暴露的**项目特有**问题（如内网 pip 源、代理、特殊浏览器
  channel）→ 路由建议：项目层（写入 profile 坑点表）
