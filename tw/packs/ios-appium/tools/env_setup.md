# 环境引导（ios-appium 域）— /tw:env-setup Step 3 执行权威

> 原则：逐项体检 → 汇总报告 → 逐项用户确认 → 执行 → 复检。
> 生成文件一律"先展示内容后落盘"；已有文件只增量补（如给已有 conftest 追加钩子段），
> 禁止整体覆盖。安全红线：生成的任何文件不写明文密码/密钥，账号走环境变量或密文配置，
> profile 只记"配置位置 + 加密方案 + 环境变量名"。

## 体检清单（E1–E11）

| # | 项 | 缺失影响 | 缺失可否继续 |
|---|---|---|---|
| E1 | Python 依赖 | pytest / Appium 客户端不可用 | ❌ 阻断（验证不可用） |
| E2 | Xcode / Command Line Tools | WDA 无法构建，会话起不来 | ❌ 阻断 |
| E3 | 模拟器 / 真机 | 无设备可跑 | ❌ 阻断 |
| E4 | Appium Server 探活 | 会话创建失败 | ❌ 阻断 |
| E5 | XCUITest 驱动 / WDA | 会话创建失败 | ❌ 阻断 |
| E6 | pytest 配置 | 收集不到用例、marker 告警 | ⚠️ 可用裸命令凑合，建议补 |
| E7 | conftest 钩子 / fixture | stage5 失去失败现场；登录复用降级 | ⚠️ 不阻断（有兜底） |
| E8 | App 包 / bundle id | 启动失败或装了旧包 | ❌ 阻断 |
| E9 | 目录骨架 | 代码没地方放、产出物路径混乱 | ⚠️ 阶段命令会现建，建议一次补齐 |
| E10 | 移动端 MCP | dump-page 降级为独立脚本/Appium Inspector | ⚠️ 不阻断 |
| E11 | profile 运行字段 | 命令不可复现、换机即失效 | ⚠️ 不阻断 |

### E1 Python 依赖

检测：
```bash
grep -Ei "appium-python-client|selenium|pytest|dynaconf|allure" requirements.txt appium/requirements.txt 2>/dev/null
python -c "import appium, selenium, pytest" 2>&1
python -m pytest --version 2>&1
```

缺失 → 补齐动作（确认后）：
```bash
pip install appium-python-client selenium pytest
# 项目用 settings.toml（dynaconf）管理配置时才追加：pip install dynaconf
```
- 优先项目已存在的虚拟环境（如 `.venv`）；系统解释器与 venv 都检查，报告实际可用的是哪个。
- 项目用 `requirements.txt` 管理的，同步追加条目；版本以 `pip show <pkg>` 实际输出为准，不凭空写版本号。
- `allure-pytest` / `allure-python-commons` 等报告类依赖**不主动装**，用户要才加（注意包名是
  `allure-python-commons`，不是 `allure-commons`）。

### E2 Xcode / Command Line Tools

检测：
```bash
xcode-select -p
xcodebuild -version
```

缺失 → 提示（阻断，不自动安装）：
```
🧰 未检测到可用的 Xcode / CLT
  xcode-select --install        # 只装 CLT 时 WDA 仍可能构建失败
  或安装完整 Xcode 并执行：sudo xcode-select -s /Applications/Xcode.app/Contents/Developer
首次使用还需：sudo xcodebuild -license accept
```
记录 Xcode 版本到体检报告，供 WDA 构建失败时对照。

### E3 模拟器 / 真机

检测：
```bash
xcrun simctl list devices available
xcrun simctl list devices booted
echo "<profile.run.device 中的 UDID>" | xargs -I{} xcrun simctl list devices | grep -F {}
```

判定：
1. `profile.run.device` / `settings.toml` 配置的 UDID 在本机存在 → 直接用。
2. UDID 不存在但按 `device_name` 能找到 → 报告"配置 UDID 已失效，将按设备名解析"，
   建议回写 profile（Step 4）。
3. 多台同名设备且未指定 UDID → **不猜测**，列出来让用户选；多路并发场景要求显式
   `APPIUM_UDID` / `PORTAL_LANE` 一类严格模式，禁止按名字回退。
4. 无 booted 设备 → `xcrun simctl boot <udid>` + `open -a Simulator`（确认后执行）。
5. 真机 → `idevice_id -l`（如有 libimobiledevice）；无则提示用 Xcode Devices 面板确认。

### E4 Appium Server 探活

检测（host/port 以 `profile.run` 或 `settings.toml` 为准）：
```bash
curl -s -m 3 http://localhost:4723/status
appium --version
```

缺失 → 提示（确认后执行）：
```bash
npm i -g appium
appium driver install xcuitest
appium --address 127.0.0.1 --port 4723
```
- 探活成功要记录 build version；与 profile 记录的 Appium 大版本不一致时提示（3.x 与 2.x 的
  `mobile:` 命令参数有差异）。
- 服务已由外部（Jenkins / start_env.sh）常驻时，不重复启动，只记录地址。

### E5 XCUITest 驱动 / WDA

检测：
```bash
appium driver list --installed
```

缺失 → `appium driver install xcuitest`（确认后）。
WDA 构建失败（会话创建时报 `Unable to build WebDriverAgent`）：
- 引导用户打开 Xcode 一次并信任开发者证书；
- 模拟器场景可删 `~/Library/Developer/Xcode/DerivedData/WebDriverAgent-*` 后重试；
- **不自动修改 Xcode 工程 / 签名配置**，只输出诊断命令。

### E6 pytest 配置

检测：`pytest.ini` / `pyproject.toml [tool.pytest.ini_options]` / `setup.cfg [tool:pytest]` 任一存在。

缺失 → 生成最小 pytest.ini（先展示）：
```ini
[pytest]
testpaths = <profile.paths.test_root>
python_files = test_*.py
python_classes = Test*
python_functions = test_*
```
不加未经确认的 marker（`smoke` / `regression` / `critical` 等由用户按需补），
不写死 `--alluredir`（报告目录以 profile.paths.screenshot_dir / 用户选择为准）。

### E7 conftest.py（关键项）

检测（三项能力分开看，逐项报告）：
1. `pytest_runtest_makereport` 钩子或 `screenshot` / `page_source` 关键词 —— stage5 失败现场抓取
   （截图 + 页面 XML）依赖它
2. driver fixture（`appium_driver` / `driver` / `session_login` 等）—— 会话创建与复用
3. 登录 fixture / 模块级登录复用（`_LOGGED_IN` 一类）—— 跨用例复用登录态

补齐动作：
- 无 conftest → 按下方骨架生成（位置：`profile.paths.test_root`；test_root 不在 Python 路径
  惯例内时放项目根，与 pytest.ini 的 rootdir 对齐）
- 已有 conftest 但缺钩子 → **只提议增量追加** makereport 段，展示 diff，不动已有内容
- 登录 fixture：默认生成**占位版**（定位符标 TODO、账号读环境变量）；用户提供真实登录页
  信息才填实

conftest 骨架（生成前按项目实际调整占位符并展示）：
```python
"""conftest.py — TW /tw:env-setup 生成，按项目实际调整。"""
import os
from pathlib import Path

import pytest

SCREENSHOT_DIR = Path("<profile.paths.screenshot_dir，默认 screenshots/>")


# —— 失败现场抓取：失败自动存截图 + 页面 XML（stage5 依赖）——
@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when != "call" or not report.failed:
        return
    # 项目 fixture 名不同则改这里的键名
    driver = item.funcargs.get("driver") or item.funcargs.get("appium_driver")
    if driver is None:
        return
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    safe = item.name.replace("[", "_").replace("]", "_").replace("/", "_")
    try:
        driver.save_screenshot(str(SCREENSHOT_DIR / f"{safe}.png"))
    except Exception:
        pass  # 会话已退出等场景静默跳过，不影响测试报告
    try:
        (SCREENSHOT_DIR / f"{safe}.xml").write_text(
            driver.page_source, encoding="utf-8"
        )
    except Exception:
        pass  # iOS page_source 偶发超时，失败现场以截图为准


# —— 登录态 fixture（占位：定位符按实际登录页调整；账号走环境变量，禁明文）——
@pytest.fixture(scope="session")
def logged_driver(driver):
    from page_objects.login_page import LoginPage  # TODO: 按项目实际路径调整

    LoginPage(driver).login(
        work_no=os.getenv("TW_WORK_NO", ""),
        password=os.getenv("TW_PASSWORD", ""),
    )
    yield driver
```

生成后把 `SCREENSHOT_DIR` 加入**项目根** `.gitignore`（截图与 XML 不进 git）。
`page_cache/` 由 `/tw:new-feature` 写进 `.claude/workflows/.gitignore`——**存量项目
（已接入、不会重跑 new-feature）在此顺带补一次**：检查 `.claude/workflows/.gitignore`
是否含 `page_cache/`，缺则追加。见 `tw/protocols/dump-artifact-protocol.md` §7。

### E8 App 包 / bundle id

检测（bundle id 以 `profile.run.base_url` 的 `appium://<bundle_id>` 或 `settings.toml` 为准）：
```bash
ls -d "<App 包路径>" 2>/dev/null
xcrun simctl listapps <udid> | grep "<bundle_id>"
xcrun simctl get_app_container <udid> "<bundle_id>" app
```

缺失 / 版本不确定 → 提示（确认后执行）：
```bash
xcrun simctl uninstall <udid> "<bundle_id>"   # 更新包必须先卸后装
xcrun simctl install <udid> "<App 包路径>"
```
- **禁止直接覆盖安装**：可能启动黑屏（旧数据 / 手势状态残留）。
- 真机用 `xcrun devicectl` 或 Xcode 安装，不套用 simctl 命令。
- App 包路径、bundle id 回写 profile；不把绝对路径写进域包文档。

### E9 目录骨架

按 `profile.paths` 检测并创建（含 `.gitkeep`）：`test_root` / `page_objects` / `utils` /
`data`（可选）/ `screenshot_dir`。
profile.paths 有空位 → 先问用户目录放哪，回写 profile 后再建（Step 4 落盘）。

### E10 移动端 MCP

检测：
```bash
grep -E "appium-mcp|mobile-mcp" .mcp.json 2>/dev/null
```

缺失 → 提示（不强制安装），实现细节见本包 `tools/setup_mcp.md`：
- 模拟器为主 → `mobile-mcp`（WDA 自动构建，零额外配置）
- 已有 Appium Server 常驻 / 真机 → `appium-mcp`（复用会话，免 WDA 签名）
- 两者都沾 → 列给用户选，不默认代选
- 暂不配置 → `/tw:dump-page` 走本包 `tools/dump_page_ios.md` 的非 MCP 方式
  （运行中会话直抓 / Appium Inspector），工作流不阻断

同时检查 `.mcp.json` 与 capabilities 配置里的绝对路径是否属于本机（换机会残留
`/Users/<old>/...`），失效路径要在配置时一并修正。

### E11 profile 运行字段

逐项核对并回写（Step 4 展示 diff 后落盘）：
- `run.base_url`：App 无 URL，用 `appium://<bundle_id>` 占位
- `run.test_command`：使用实际可用的解释器（虚拟环境优先），并保留 `PYTHONPATH` / 测试根目录约定
- `run.device`：设备名 + UDID（多路并发时列全 lane 及严格模式要求）
- `paths.screenshot_dir`：失败现场目录，与 E7 骨架一致

安全红线：只记配置位置、加密方案、环境变量名，禁写明文密码/密钥。

## 补齐报告格式（Step 3 结束时输出）

```
🩺 环境体检报告（ios-appium）
━━━━━━━━━━━━━━━━━━━━━━━━━━
| # | 项 | 状态 | 动作/影响 |
| E1 | Python 依赖 | ✅已具备 / 🔧已补 / ⏭️跳过(影响) | ... |
| ...E2–E11 同格式 |
━━━━━━━━━━━━━━━━━━━━━━━━━━
待回写 profile：<字段清单>（Step 4 展示 diff 后落盘）
```

## 出口标准

- **E1–E5、E8 必须通过**——用户拒绝安装/修复时明确告知：会话创建与阶段 5 验证**不可用**
- E6 缺失可用裸命令凑合；建议补但不阻断
- E7 钩子缺失只降级失败现场抓取（兜底走 MCP dump / 手工截图），不阻断
- E10 缺失只降级 dump 通道，不阻断
- 全部处理完 → 提示重新调用原来被"缺环境"卡住的命令

## Exit Gate 输入（回传给 /tw:env-setup Step 4/5）

- profile 回写字段清单（`run.base_url` / `run.test_command` / `run.device` /
  `paths.screenshot_dir`）
- 坑点候选：环境补齐中暴露的**项目特有**问题（如内网 npm/pip 源、代理、App 包必须
  先卸后装、多路 lane UDID 漂移）→ 路由建议：项目层（写入 profile 坑点表）；
  换同栈项目仍复现的（如 WDA 构建失败、page_source 超时）→ 域层
  `.claude/tw_feedback.md`
