# 阶段 4：用例开发（Android Airtest 域）【强制审查门，4a→4b】

> 通用阶段注册表 tw/protocols/stage-registry.md §6.3。按 dump-artifact-protocol.md 保留现场，明确记录定位依据。

## 目标
先冻结用例大纲，再实现可独立运行的测试。

## 前置输入
- stage3 产出（强制磁盘重读）；profile「项目约定」（**缺项或 greenfield → 按
  references/app_page_guide.md §0 默认风格基线，plan 里标「默认（§0）」；硬规则不可被
  约定覆盖，存量冲突记「项目现状偏差」，新代码不沿用））；references/app_page_guide.md
  （**文头三档优先级 + §0 默认风格基线**）

## 步骤

### 4-pre. 获取页面元素信息【强制】

**在写任何代码之前，必须先获取目标页面的元素信息。**

> 产物落盘位置见 `tw/protocols/dump-artifact-protocol.md`（本域：`ui.xml` +
> `screenshot.png`，落 `page_cache/<slug>/`）。**不要另起位置**——阶段 5 与后续
> feature 靠该路径复用事实。

#### Step 1: 尝试 MCP 工具（首选）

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

#### Step 2: MCP 不可用时的降级方案

**若 MCP 未配置**：

提示用户手动执行 dump 命令：
```
⚠️ MCP 工具未配置，需要手动 dump 页面
━━━━━━━━━━━━━━━━━━━━━━━━━━
请执行以下命令：
mkdir -p .claude/workflows/<feature>/page_cache/<slug>
adb shell uiautomator dump /sdcard/ui.xml && adb pull /sdcard/ui.xml .claude/workflows/<feature>/page_cache/<slug>/ui.xml
adb exec-out screencap -p > .claude/workflows/<feature>/page_cache/<slug>/screenshot.png

完成后告知我，我会分析元素。

💡 推荐配置 MCP 以自动化此流程：
  方式 1：运行 /tw:setup-mcp
  方式 2：claude mcp add mobile-mcp -- npx -y @mobilenext/mobile-mcp@latest
```

#### Step 3: 输出元素清单

```
📋 页面元素分析结果
━━━━━━━━━━━━━━━━━━━━━━━━━━
可用 resource-id（Poco 控件模式）：
  - com.example.demo.uat:id/username_input
  - com.example.demo.uat:id/password_input
  - com.example.demo.uat:id/login_btn

可用 text（poco(text=...)）：
  - "登录"
  - "忘记密码"

H5 区域（需图像模式）：
  - WebView 节点

需图像兜底的自绘控件：
  - 顶部导航栏图标
━━━━━━━━━━━━━━━━━━━━━━━━━━
```

#### Step 4: 基于元素清单设计 locator

在 4a 大纲中，locator 设计必须基于 dump 结果，**禁止凭空猜测**。

**定位模式选择**：
- 有稳定 resource-id → Poco 控件模式（首选）
- 有稳定 text → `poco(text=...)`
- H5 区域 / 自绘控件 → Airtest 图像模式
- 单一方式不稳 → 位置链兜底

### 4a 大纲（stage4_plan.md）→ 暂停审查
必含：文件清单 / 每 Case 步骤摘要（含弹窗序列）/ 断言逐条对 stage3 id /
定位模式选择论证（Poco/图像/链，为什么）/ 期望数据 JSON / 基准设备声明。

## 4b 实现 → stage4_files.md
### PO 层硬规范
- 继承 base_page_app.BasePage；`__init__(self, poco, conf)`，元素 ID 走 conf 配置
- 稳定文本用 `poco(text=...)`；自绘控件用图像模板（1080×2244 基准）
- 登录后权限弹窗处理内置（允许/仅使用期间允许）
- H5 页先处理 vconsole 遮挡
- 方法只操作不断言；wait_for_page 确认页面到达

### 用例层硬规范
- 场景用例命名沿用项目现状（中文场景名，见 demo_mobile 现有用例）或按 profile 约定
- allure.title 中文业务标题；步骤 allure.step
- 断言在 test 层（PO 不断言）
- 日期/时间滚轮用精确滑动方法，禁手写大滑动
- teardown：回主界面 + 权限状态复位；try/except 幂等

### PR 清单（自查）
ID 走配置 / 弹窗处理 / vconsole 处理 / 模板分辨率基准 / 阈值注释 /
wait_for_page / PO 无断言 / teardown 幂等 / 基准设备声明

## 产出要求
提交 stage4_plan.md 和 stage4_files.md，列出实现位置及覆盖缺口。

## 审查门判据
4a 核对每一步与断言的落点，确认计划后再开发。

## 反模式（回写积累）
- ❌ ID 写死进 PO → ✅ conf 配置注入
- ❌ 图像阈值随意调 → ✅ 先查模板是否过期
- ❌ 原生滑动碰滚轮 → ✅ 精确滑动方法
- ❌ 忽略 H5 vconsole 遮挡 → ✅ 先移开

## Exit Gate 输入
stage4_plan.md + 代码 + stage4_files.md；反模式回写检查（无新增也标注）
