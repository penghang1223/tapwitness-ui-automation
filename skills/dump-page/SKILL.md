---
name: dump-page
description: >
  [TW 辅助] 抓取被测应用页面的 DOM 结构与截图，用于开发前分析页面结构、
  调试定位符。支持单页抓取和多页批量抓取（从 stage1 页面流程表提取）。
  具体抓取实现由激活域包提供（iOS=xcrun simctl+appium session、
  Web=Playwright page.content/CDP、Android=uiautomator dump/adb）。
  触发：抓页面 / dump / 看下这个页面结构 / 拿一下 DOM / 批量抓页面 / dump all。
---

# /tw:dump-page — 页面 DOM/截图抓取

> 先按插件 `docs/runtime-pilot.md` 用 `tw/runtime_cli.py route --entry dump-page --project-root <宿主绝对路径>` 查询使用范围。 关联 --pilot 时同时传 --workflow 和 --feature，记录具名任务和尝试号。 禁止推进阶段、改写任务状态或当前指针。

## 参数解析

检查用户输入，判断模式：
- 包含 `--batch` 或 `--all` 或提及"批量"/"所有页面"/"全部页面" → **批量模式**
- 包含 feature 名（已在 `.claude/workflows/.current` 中）且无具体页面参数 → **批量模式**（隐式）
- 阶段 5 修复循环传入**单个页面**（可带 feature 名）→ **单页按需模式**（按域包
  「单页按需模式」执行：不询问 y/n、写回 page_cache 供后续轮次复用）
- 其他 → **单页模式**（现有行为）

## 执行（单页模式，向后兼容）

1. 读 `.claude/project_profile.md`（缺失 → 引导 `/tw:project-scan`）
2. Read 激活域包 `pack.yaml` 的 `auxiliary.dump-page.file` → Read 该实现文件并按其执行
3. 域包未提供 dump-page 实现 → 按栈给出通用兜底：
   - Web：`page.content()` 存 HTML + `page.screenshot()`
   - iOS/Appium：`driver.page_source` 存 XML + `driver.save_screenshot()`
   - Android：`adb shell uiautomator dump` + `adb exec-out screencap -p > x.png`
4. 输出文件路径 + DOM 关键结构摘要（层级/可定位元素清单）

## 执行（批量模式）

1. 读 `.claude/project_profile.md`
2. 读 `.claude/workflows/.current` → 获取 feature 名
3. 读 `.claude/workflows/<feature>/stage1_business.md` → 解析「页面流程」表格
4. 提取不重复页面清单（按页面名去重），生成 slug 列表
5. Read 激活域包 `pack.yaml` 的 `auxiliary.dump-page.file` → Read 该实现文件
6. 检查 `page_cache/manifest.json` 是否存在：
   - **存在** → 展示缓存概况（N 个页面，最近抓取时间），**逐页询问用户**：
     ```
     页面「<页面名>」已有缓存（抓取时间：<captured_at>）。最近改过吗？[y/n/skip]
     y = 重新抓取覆盖  n = 跳过用缓存  skip = 跳过此页继续
     ```
   - **不存在** → 创建 page_cache 目录，初始化空 manifest
7. 确认登录态（提示用户确保已登录，或按 profile 方式注入登录态）
8. **逐页抓取循环**（两通道，优先自动）：
   对清单中每个待抓取页面（无缓存或用户选 y）：
   - **通道 A（默认，MCP 可用）：AI 自动导航抓取**——确认/注入登录态后
     `browser_navigate` 按 stage1 页面流程表逐页到达（需前置操作的页面由 AI
     依流程表自行操作），`browser_snapshot` + 截图，无需逐页要用户回 ok
   - **通道 B（兜底：MCP 不可用，或自动导航失败——页面不可达/验证码/流程表
     不足以到达）：人工导航 + AI 抓取**：
     a. 展示：`[步骤 N/总数] 请导航到「<页面名>」（操作：<操作描述>）到达正确页面后回复 'ok'，回复 'skip' 跳过此页`
     b. 等待用户确认；回复 skip → 标记 skipped 继续下一页
     c. 用户回复 ok → 按域包实现抓取（MCP 优先）
   - 两通道共同收尾：
     d. 保存到 `page_cache/<slug>/`（dom.html + screenshot.png + a11y_tree.txt）
     e. 更新 manifest.json 中该 page 条目（含 captured_at、files）
     f. 输出本页摘要（元素清单、iframe 层级）
9. 全部完成后输出汇总：
   ```
   已抓取 N 个页面（自动 X / 人工协助 Y）：[页面列表]
   跳过 M 个页面（使用缓存）：[页面列表]
   失败待补 K 个页面：[页面列表 + 原因]
   缓存位置：.claude/workflows/<feature>/page_cache/
   ```
   更新 manifest.json 的 updated_at

## 用途约定

- 开发前：先 dump 再写 Page Object（避免凭记忆猜结构）
- 批量抓取：在阶段 4 前一次性获取所有页面的 DOM 和截图（阶段 4 已分级采集：
  缓存/存量 PO 命中免采，仅断言密集的新页面主动采集）
- 调试时：verify 探查循环的现场证据（截图 + DOM 是事实依据，不猜原因）；
  归因为定位符/断言不符且该页无缓存 → 按域包「单页按需模式」当场采集单页
  （不询问 y/n，结果写回 page_cache，后续轮次复用）
- 缓存位置/文件名以 `tw/protocols/dump-artifact-protocol.md` 为准（含录制工作流的
  `.claude/record-workflows/` 根、manifest schema、slug 规则），不进 git
