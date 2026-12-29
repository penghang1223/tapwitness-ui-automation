# Android Appium 页面自动化指南（域包 references，自 demo_web 分支提炼）

> 项目事实（设备池/Grid 地址/账号/apk 路径）在 profile；本文件只留栈模式与坑。
>
> **风格优先级（三档，冲突时按此序）**：① **本指南硬规则不可覆盖**（包名不写死、显式等待
> 不与隐式混用、设备锁走基类、PO 无断言、PO 不跨端复用）——存量冲突时新代码按硬规则写，
> 差异记进 profile「项目现状偏差」；② profile「项目约定」只决定可变点（用例结构/命名/
> fixture/数据放置/目录）；③ **§0 默认风格基线兜底**（profile 缺项或 greenfield），
> 首个 feature 收尾（阶段 8）回填 profile。

## 0. 默认风格基线（profile「项目约定」缺项时的兜底）

| 维度 | 默认值 | 为什么是这个 | 什么情况改（改了就写进 profile） |
|---|---|---|---|
| 定位符 | `(AppiumBy.ID, "com.example.demo.uat:id/xxx")`，**包名固定写 uat**（基类 `_resolve_locator` 运行时替换）；优先级 resource-id > accessibility id > XPATH > 文本 | 换环境零改动；resource-id 最稳 | 项目以 accessibility id 为主 → 沿用，但仍不写死包名 |
| PO 基类与设备 | 继承 `base_appium`（包名替换 / wait / 设备锁 / teardown 都在基类）；**锁释放走基类，不手写** | Grid 不保证 Appium 互斥，客户端锁是正确性前提 | 项目无基类 → 先建薄基类，别在 PO 里复制锁逻辑 |
| 方法职责 | 只操作不断言；返回可断言值 | 断言在测试层，报告才看得到 | 项目有断言工具类 → 用例层调它 |
| 等待 | `WebDriverWait + expected_conditions`（基类默认 10s）；**禁隐式与显式混用**；Activity 跳转后先等目标 Activity | 混用叠加后超时不可控 | 项目已有统一 wait 封装 → 沿用 |
| fixture | `<页面名>_page`（英文 snake_case）+ 驱动/设备 fixture（session 级，锁随 fixture 释放） | 设备是稀缺资源，session 级复用 | 项目按函数级重建驱动 → 沿用（慢但不脏） |
| 用例结构 | `class Test<功能>` + `@allure.title("模块--功能")` + parametrize；数据 `XXX_DATA` 放文件顶部 | 报告可读、失败能定位到组 | 项目有数据层 → 从数据层取 |
| 命名 | 文件 `test_<模块>_<功能>.py`；PO `<页面>_page.py` / 类 `<页面>Page`；方法英文 snake_case | 跨平台/CI 稳 | 存量中文场景名 → 沿用（一致性优先） |
| 目录 | `app_pages/<端>/<模块>/<页面>_page.py` + 用例 `<test_root>/<端>/<模块>/test_*.py`；**PO 不跨端复用** | 同名按钮跨端含义不同 | 项目按端+业务流组织 → 沿用 |
| apk/环境 | apk 按环境分目录，跑前断言 installed 版本与目标环境一致 | 版本错会全线失败且现象诡异 | 项目由 CI 分发 apk → 从 CI 取 |

## 1. 定位符与包名替换（核心机制）
- 定位符元组：`(AppiumBy.ID, "com.example.demo.uat:id/xxx")` / `(AppiumBy.XPATH, ...)`
- **包名一律写默认 uat**；基类 `_resolve_locator` 读 `driver.capabilities['appPackage']`
  运行时替换为实际环境包名（SIT: com.example.demo.sit 等）——环境切换零代码改动
- 优先级：resource-id > accessibility id > XPATH > 文本

## 2. 等待策略
- WebDriverWait + expected_conditions（基类 wait 默认 10s）
- **禁隐式等待与显式等待混用**（叠加后超时不可控）
- Activity 跳转后先等目标 Activity（current_activity 轮询或 EC）

## 3. 并发与设备锁（base_appium）
- 两模式：GRID_HUB_URL 非空→Grid（Hub 发现 Node + 直连）；否则本地（adb + 临时 Appium Server）
- 互斥：`~/device_locks/<device>.lock`，os.open(O_CREAT|O_EXCL) 原子操作；锁内容=PID
- 僵尸锁回收：PID 已死 → 自动回收（psutil 检测）
- 释放：用例结束 release_device_server_client() → driver.quit + 删锁
- **Grid 3 Hub 乐观路由不保证 Appium 互斥**——客户端锁是必备兜底，不可省

## 4. 多端结构
- app_pages/ 按端分目录：driverApp（司机端）/ devices（设备端）/ board（看板）/ inout
- 同名按钮跨端含义不同 → PO 不跨端复用
- 测试用例按端+业务流组织（中文场景名现状）

## 5. 环境与 apk
- apk 按环境分（DEMO_SIT.apk / DEMO_UAT.apk，存项目 apk/ 目录）
- 安装/升级用 adb；跑前确认 installed 版本与目标环境一致

## 6. 审查清单
定位符默认包名 uat / 包名不写死 / 显式等待无隐式混用 / Activity 断言 /
多端目录正确 / 锁释放走基类 / PO 无断言 / apk 环境声明 / teardown 幂等

## 7. 页面元素获取（stage4 前置）

**在写 Page Object 之前，必须先获取目标页面的元素信息。**

### 方式 1：MCP 工具（推荐）

配置 mobile-mcp 或 appium-mcp 后，AI 可自动获取 UI 层级：

```bash
# 配置 MCP（一次性）
claude mcp add mobile-mcp -- npx -y @mobilenext/mobile-mcp@latest

# 或运行 /tw:setup-mcp
```

**核心工具**：
- `mobile_inspect` — 获取 UI 层级（类似 playwright 的 `browser_snapshot`）
- `mobile_screenshot` — 截图
- `mobile_tap` — 点击

### 方式 2：手动 dump（降级）

```bash
adb -s <device_serial> shell uiautomator dump /sdcard/ui.xml
adb -s <device_serial> pull /sdcard/ui.xml .
```

分析 ui.xml：
- 原生控件：找 `resource-id`（如 `com.example.demo.uat:id/xxx`）和 `text`
- 注意：包名统一写默认 uat，运行时自动替换

**禁止凭空猜测 locator**，必须基于 dump 结果设计定位符。

详细配置说明见 `references/android_mcp_setup.md`。
