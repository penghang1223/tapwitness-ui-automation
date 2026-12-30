# 阶段 4：用例开发（Android Appium 域）【强制审查门，4a→4b】

> 通用阶段注册表 tw/protocols/stage-registry.md §6.3。按 dump-artifact-protocol.md 保留现场，明确记录定位依据。

## 目标
先冻结用例大纲，再实现可独立运行的测试。

## 前置输入
stage3 产出（强制磁盘重读）；profile「项目约定」（**缺项或 greenfield → 按
references/app_page_guide.md §0 默认风格基线，plan 里标「默认（§0）」；硬规则不可被约定
覆盖，存量冲突记「项目现状偏差」，新代码不沿用））；references/app_page_guide.md（**文头
三档优先级 + §0 默认风格基线**）

## 步骤
先核对既有实现和定位证据，再按批准的计划提交代码。

## 4-pre. 获取页面元素信息【强制】

**在写任何代码之前，必须先获取目标页面的元素信息。**

> 产物落盘位置见 `tw/protocols/dump-artifact-protocol.md`（本域：`ui.xml` +
> `screenshot.png`，落 `page_cache/<slug>/`）。**不要另起位置**——阶段 5 与后续
> feature 靠该路径复用事实。

### Step 1: 尝试 MCP 工具（首选）

**若 mobile-mcp 或 appium-mcp 已配置**：

1. 确保设备已连接：`adb devices`
2. AI 自动调用 MCP 工具：
   - 优先 `mobile_inspect`（mobile-mcp）
   - 或 `mobile_get_screen`（appium-mcp）
3. 获取 UI 层级，分析元素

**输出提示**：
```
📱 正在通过 MCP 获取页面元素...
✅ 已获取 UI 层级，分析中...
```

### Step 2: MCP 不可用时的降级方案

**若 MCP 未配置**：

提示用户手动执行 dump 命令：
```
⚠️ MCP 工具未配置，需要手动 dump 页面
━━━━━━━━━━━━━━━━━━━━━━━━━━
请执行以下命令：
mkdir -p .claude/workflows/<feature>/page_cache/<slug>
adb -s <device_serial> shell uiautomator dump /sdcard/ui.xml
adb -s <device_serial> pull /sdcard/ui.xml .claude/workflows/<feature>/page_cache/<slug>/ui.xml
adb -s <device_serial> exec-out screencap -p > .claude/workflows/<feature>/page_cache/<slug>/screenshot.png

完成后告知我，我会分析元素。

💡 推荐配置 MCP 以自动化此流程：
  方式 1：运行 /tw:setup-mcp
  方式 2：claude mcp add mobile-mcp -- npx -y @mobilenext/mobile-mcp@latest
```

### Step 3: 输出元素清单

```
📋 页面元素分析结果
━━━━━━━━━━━━━━━━━━━━━━━━━━
可用 resource-id（AppiumBy.ID）：
  - <com.example.demo.uat>:id/username_input
  - <com.example.demo.uat>:id/password_input
  - <com.example.demo.uat>:id/login_btn

可用 text：
  - "登录"
  - "忘记密码"

需 XPath 兜底的元素：
  - 无 ID 的控件

注意：包名统一写默认 uat，运行时自动替换
━━━━━━━━━━━━━━━━━━━━━━━━━━
```

### Step 4: 基于元素清单设计 locator

在 4a 大纲中，locator 设计必须基于 dump 结果，**禁止凭空猜测**。

**定位符策略**：
- 有稳定 resource-id → `AppiumBy.ID`（首选）
- 有稳定 text → `AppiumBy.XPATH` with `@text`
- 复杂层级 → `AppiumBy.XPATH`（注意包名用默认 uat）

## 4a 大纲（stage4_plan.md）→ 暂停审查
必含：文件清单 / 每 Case 步骤（含 Activity 链）/ 断言逐条对 stage3 id /
定位策略（ID 含默认包名 uat + 运行时替换机制说明）/ 期望数据 JSON / 多端归属。

## 4b 实现 → stage4_files.md
### PO 层硬规范
- 定位符元组 `(AppiumBy.ID/XPATH, "<com.example.demo.uat>:id/xxx")`——**包名一律写默认 uat**，
  基类 `_resolve_locator` 运行时按 capabilities 的 appPackage 自动替换（SIT/UAT 切换零改动）
- 显式等待用 WebDriverWait+EC（基类 wait，默认 10s）；**禁隐式等待混用**（叠加不可控）
- 包名从 `driver.capabilities['appPackage']` 取，禁 PO 内写死环境包名
- 方法只操作不断言；多端 PO 按目录分（driverApp/devices/board/inout）

### 用例层硬规范
- 中文场景文件名沿用现状（如 `司机端_勤务任务_摆渡车任务.py`）或按 profile 约定
- allure.title 中文业务标题；步骤 allure.step
- 断言在 test 层；teardown：释放设备锁 + driver.quit 走基类释放流程（try/except 幂等）

### PR 清单
定位符默认包名 uat / 显式等待无隐式混用 / 包名不写死 / Activity 断言 /
多端目录正确 / PO 无断言 / teardown 释放锁 / allure 齐全

## 产出要求
提交 stage4_plan.md 和 stage4_files.md，列出实现位置及覆盖缺口。

## 审查门判据
4a 核对每一步与断言的落点，确认计划后再开发。

## 反模式（回写积累）
- ❌ 定位符写 SIT 包名 → ✅ 默认 uat + 运行时替换
- ❌ sleep 硬等 → ✅ WebDriverWait+EC
- ❌ 手动管设备占用 → ✅ 原子锁机制（base_appium）
- ❌ 跨端复用 PO → ✅ 按端分目录

## Exit Gate 输入
stage4_plan.md + 代码 + stage4_files.md；反模式回写检查（无新增也标注）
