# Android App 页面自动化指南（域包 references，自 base_page_app 提炼）

> 项目事实（设备串号、账号、元素 ID 配置）在 profile；本文件只留栈模式与坑。
>
> **风格优先级（三档，冲突时按此序）**：① **本指南硬规则不可覆盖**（Poco 优先、元素 ID
> 走配置不写死、图像模板基准分辨率、滚轮走精确滑动、权限弹窗必处理、PO 无断言）——
> 存量冲突时新代码按硬规则写，差异记进 profile「项目现状偏差」；② profile「项目约定」只决定
> 可变点（用例结构/命名/fixture/数据放置/目录）；③ **§0 默认风格基线兜底**（profile 缺项或
> greenfield），首个 feature 收尾（阶段 8）回填 profile。

## 0. 默认风格基线（profile「项目约定」缺项时的兜底）

| 维度 | 默认值 | 为什么是这个 | 什么情况改（改了就写进 profile） |
|---|---|---|---|
| 定位 | **Poco 首选**（ID 走 `conf.XXX_ID` 注入，不写死；稳定 text 可直用）> **图像**（阈值 0.7、1080×2244 基准模板）> **位置链**逐级降级 | 配置化才能跨环境；图像是自绘控件唯一解 | 项目以图像为主 → 沿用，但模板基准与阈值必须写进 profile |
| PO 结构 | demo_mobile 模式：`__init__(self, poco, conf)` + `super().__init__(poco)`，元素属性在 `__init__` 绑定 | 与项目基类契约一致，定位符集中 | 项目已用别的构造签名 → 沿用 |
| 方法职责 | 只操作不断言；页面到达用 `wait_for_page(indicator)`；**权限弹窗先处理** | 断言在测试层；弹窗不处理后续全挂 | 项目有统一弹窗处理 → 沿用 |
| 等待 | `wait_for_page(indicator)` / 显式存在判断；禁裸 `sleep` | 等状态才稳定 | 项目统一 wait 封装 → 沿用 |
| fixture | `<页面名>_page`（英文 snake_case）+ 设备 fixture（session 级，`connect_device` 后复用） | 设备稀缺，重建慢 | 项目按函数级连接 → 沿用 |
| 用例结构 | `class Test<功能>` + `@allure.title("模块--功能")` + parametrize；数据 `XXX_DATA` 放文件顶部 | 报告可读、失败能定位到组 | 项目有数据层 → 从数据层取 |
| 命名 | 文件 `test_<模块>_<功能>.py`；PO `<页面>_page.py` / 类 `<页面>Page`；方法英文 snake_case | 跨平台/CI 稳 | 存量中文场景名 → 沿用（一致性优先） |
| 目录 | `<page_objects>/<模块>/<页面>_page.py` + `<test_root>/<模块>/test_*.py`；H5 页面单独子目录 | 原生/H5 混排时影响面可查 | 项目按端+业务流组织 → 沿用 |
| 图像模板 | 1080×2244 基准、阈值 0.7 起、命名带页面/元素语义，模板进项目资源目录 | 换设备靠 scale，模板过期是识别失败第一因 | 项目已有模板库 → 沿用并记录基准 |
| 日期/时间滚轮 | 走基类精确滑动方法，**不手写大滑动** | 手写参数在设备间不稳 | 项目已有可用封装 → 沿用 |

## 1. 双定位模式与选择
| 模式 | API | 适用 |
|---|---|---|
| **Poco 控件**（首选） | poco_click / poco_input / poco_exists / poco_get_text；定位用 ID（配置注入）或 text | 原生控件、有稳定 ID/text |
| **Airtest 图像**（兜底） | airtest_click / airtest_input / airtest_exists；DEFAULT_THRESHOLD=0.7 | 无 ID 的自绘控件/Canvas/图标 |
| **位置链**（再兜底） | poco_pos_click / airtest_pos_click（locator 数组逐级降级） | 单一方式不稳时 |

元素 ID 从环境配置读（conf.XXX_ID），**不写死进 PO**（SIT/UAT 包名/ID 可能不同）。

## 2. 图像模板规范
- 模板按 **1080×2244** 基准分辨率截取；运行时 scale_template 按设备分辨率缩放
- 阈值默认 0.7；识别不稳时**先查模板是否过期**（App 改版后 UI 变化），再调阈值
- 截图模板进项目资源目录，命名带页面/元素语义

## 3. PO 结构（demo_mobile 模式）
```python
class XxxPage(BasePage):
    def __init__(self, poco, conf):
        super().__init__(poco)
        self.conf = conf
        self.username_input = self.poco(self.conf.USERNAME_INPUT_ID)  # ID 走配置
        self.login_btn = self.poco(text='登录')                        # 稳定文本可直接 text
```
- 方法只操作不断言；wait_for_page(indicator) 做页面到达确认
- 登录后**权限弹窗必处理**（"允许"/"仅使用期间允许"），否则后续全挂

## 4. App 内 H5 页面
- h5_pages_app 类页面：vconsole 调试按钮会遮挡 → handle_vconsole_operation /
  drag_vconsole_to_top_left 先移开
- H5 内元素 Poco 可能拿不到 → 图像模式或坐标链

## 5. 原生控件特殊交互
- 日期/时间滚轮：_select_year/month/day/hour/minute_with_precise_swipe（精确滑动，
  自适应参数 adaptive_swipe_parameters）——**不要用手写大滑动碰滚轮**
- _sibling label 定位输入框：click_input_by_sibling_label（label 文本 + 偏移）

## 6. 设备与环境
- 设备连接：connect_device（conftest session 级）；G.DEVICE 全局
- 运行环境检测：detect_execution_environment（本地真机/云设备行为差异）
- App 安装/清理：start_app/stop_app/clear_app（airtest api）

## 7. 审查清单
ID 走配置 / text 定位确认唯一 / 权限弹窗处理 / H5 vconsole 处理 /
图像模板分辨率基准正确 / 阈值有注释 / wait_for_page 到位 / PO 无断言 /
日期滚轮用精确滑动 / teardown 回主界面

## 8. 页面元素获取（stage4 前置）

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
adb shell uiautomator dump /sdcard/ui.xml && adb pull /sdcard/ui.xml .
```

分析 ui.xml：
- 原生控件：找 `resource-id`（如 `com.example.demo.uat:id/xxx`）和 `text`
- H5 区域：WebView 节点（内部元素拿不到 → 图像模式）
- 自绘控件：无 ID 且无稳定文本 → 图像模板兜底

**禁止凭空猜测 locator**，必须基于 dump 结果设计定位符。

详细配置说明见 `references/android_mcp_setup.md`。
