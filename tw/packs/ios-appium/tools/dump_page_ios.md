# dump-page 实现（ios-appium 域）

## 落盘位置（所有方式通用，先读）

产物一律写 `page_cache/<slug>/`——**具体根目录与文件名以
`tw/protocols/dump-artifact-protocol.md` 为准**（本域：`ui.xml` + `screenshot.png`）。
下文用 `OUT` 指代该目录，**不要写裸文件名**（裸名会落到当前工作目录，阶段 4/5 引用不到）。

```
OUT = .claude/workflows/<feature>/page_cache/<slug>     # 录制工作流换成 .claude/record-workflows/
```

## 方式 MCP：mobile-mcp / appium-mcp 实时抓（已配置时首选）
`.mcp.json` 已配 mobile-mcp 或 appium-mcp（未配 → `/tw:setup-mcp` 可配，见
tools/setup_mcp.md 选型建议）：
- `mobile_inspect`（mobile-mcp）或 `mobile_get_screen`（appium-mcp）取 UI 层级
- `mobile_take_screenshot` 截图
无需接入运行中的测试会话、无需手工命令。MCP 不可用 → 降级方式 0/1。

## 方式 0：运行中会话直接抓（MCP 未配置时首选）
```python
driver.save_screenshot("<OUT>/screenshot.png")
open("<OUT>/ui.xml", "w", encoding="utf-8").write(driver.page_source)
```
分析 XML：Table/Cell/ScrollView 层级、name/label、visible=false 的 lazy 元素。
摘要里记 PageSource 抓取时间点（lazy 元素排查用）。

## 方式 1：项目定位工具
- locate_element.py：快速看元素 name/属性（**复制 name 值用**）
- interactive_locator.py：交互式定位
- click_locator.py：坐标点击验证
- Appium Inspector：实时属性（enabled/visible/value），不猜坐标

## 环境前提
Appium 在跑（profile.run 探活）+ 模拟器已启动 + App 在目标页面。
Session 挂了先重启 Appium + 模拟器再抓。

## 输出约定
- ui.xml + 截图落 `page_cache/<slug>/`（见 `tw/protocols/dump-artifact-protocol.md`），
  **不进 git**；作 KB raw 资料需用户确认
- 附摘要：页面结构树、可定位元素清单（name/类型）、需 swipe 才可见的元素
