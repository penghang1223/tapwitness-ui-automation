# 交互式实时验证（ios-appium 域工具）

> 用途：页面结构未知 / 定位符没把握 / 用户口述操作想现场验证时，**附着到已打开的 App**
> 真实验证一步操作或一个定位符。
>
> **边界**：不进 8 阶段、不写 `.claude/workflows/` 任何文件、不生成正式代码。要写正式用例 →
> 回 stage4（把验证过的定位符与操作序列整理进 `stage4_plan.md` 的方法清单再写码）。
> 与 dump-page 的分工：dump-page 抓**页面结构**（XML/截图），本工具做**动作验证**
> （点了/输入了是否生效）。MCP 不可用时两者搭配使用。

## 触发场景

- "我在 xx 页面，帮我验证/试试点击 xx"
- "这个定位符对不对 / 能不能找到元素"
- "帮我确认这个按钮能点 / 输入框能输入"
- 页面结构未知、定位符反复失败，需要现场逐个试

## 前置条件

1. 模拟器/真机已开，App 在前台且已登录、**停在目标页面**
2. Appium server 在跑（默认 `http://localhost:4723`）
3. 用户描述要验证的操作（自然语言即可，单步或一批）

## 硬约定：导航由用户手动完成

AI **不写导航逻辑**：导航步骤容易受页面状态影响（不在主页、登录态异常），而用户知道当前
页面状态，手动导航更快更可靠。AI 只负责验证目标操作/定位符，不承担导航责任。
用户没说清当前在哪个页面 → 先问，再写验证脚本。

## 附着脚本模板

`no_reset`：不重启 App、不清登录态，从用户当前停留的页面开始；`new_command_timeout`
防对话间隙会话掉线。

```python
# 必须 cd 到项目根（含 appium 包的目录）再运行，否则模块导入失败
from appium import webdriver
from appium.options.ios import XCUITestOptions

options = XCUITestOptions()
options.platform_name = "iOS"
options.device_name = "<profile.run.device>"
options.udid = "<设备 udid，从 profile / 环境变量读>"
options.bundle_id = "<被测 App bundle id，从 profile 读>"
options.no_reset = True                 # 附着当前 App 状态
options.new_command_timeout = 600       # 对话间隙不掉线
driver = webdriver.Remote("http://localhost:4723", options=options)
# ... 验证操作 ...
driver.quit()                           # 只断开连接，App 保持前台
```

## 执行协议

1. **先数命中再操作**：`driver.find_elements(...)`，`len == 1` 才操作；
   多个 → 加 XPath 轴限定（如
   `//XCUIElementTypeStaticText[@name="手表"]/following::XCUIElementTypeButton[@name="添加"][1]`）；
   0 个 → 先 dump 页面元素找真实 name。**name 值复制粘贴，不手打**（空格差异是高频坑）。
2. **操作 + 截图**：每步操作后 `save_screenshot`，必要时 dump 可见元素
   （tag / name / text / enabled），向用户回报页面变化。
3. **回报格式**：`✅ 步骤 N/M: 动作 "目标" → 页面变化`；失败 `❌` 立即停下报告原因，
   **不盲目重试**。
4. **留证据**：截图/XML 存临时目录，路径写进验证结论。

## AI 运行环境硬约束（都踩过）

- **Bash 30s 超时**：Appium 脚本几乎必超时 → 预期转后台任务，等完成通知后读 output 文件
  取结果；不要在前台空等
- **必须 cd 到项目根**再跑（模块导入依赖 PYTHONPATH），否则 `ModuleNotFoundError`
- **macOS 没有 `timeout` 命令**，不要写进脚本
- **禁止 `input()`**（EOFError 直接崩）；需要用户确认就打印后退出，靠对话推进
- **生成正式代码前 grep 项目基类核实方法签名**（曾幻觉 `click_element`，实际是 `click`；
  部分基类 `send_keys` 是 `(locator, text)` 两参，不需要先 find_element）

## 验证结论格式

```text
🔍 live-check 验证结论
- 目标: 点击 手表的"添加"按钮
- 定位符: XPATH //XCUIElementTypeStaticText[@name="手表"]/following::XCUIElementTypeButton[@name="添加"][1]
- 命中: 1 个元素（唯一 ✅）
- 执行: 点击成功，弹出"增加个人物品"弹窗
- 截图: <tmp>/livecheck_step3.png
- 结论: ✅ 定位符可用，可写入 Page Object
```

## 反模式

- ❌ 在脚本里写登录/导航 → ✅ 让用户手动打开目标界面，脚本只做验证
- ❌ 命中多个还直接点第一个 → ✅ 先收窄到唯一，或问用户确认
- ❌ 失败后换个写法反复重试 → ✅ 立即停下，dump 现场，报告原因
- ❌ 把验证结果直接当正式用例交付 → ✅ 回 stage4 走 4a 审查门再写码
- ❌ 生成代码时凭记忆写基类方法名 → ✅ 先 `grep "def " <基类文件>` 核对
