---
name: ui-test-assertion
description: >
  [TW 阶段3] 断言设计通用入口（跨技术栈命令恒定，做法随域包而变）。按项目 profile 自动加载激活域包
  （playwright/ios-appium/android 等）的阶段 3 指令。触发：设计断言 / 这个流程要验证什么 / 断言走 UI 还是 DB。
---

# /tw:ui-test-assertion — 阶段 3：断言设计

> 本 skill 是 TW 框架的薄分发器，不含任何技术栈内容。
> 框架文件定位：本 plugin 根目录下的 `tw/` 子目录（相对本 SKILL.md 为 `../../tw/`）。
> 若路径无法确定，用 Glob 搜索 `**/tw/protocols/gate-protocol.md` 定位 plugin 根。

> 仅显式传 `--pilot <任务名>` 时，先读插件 `docs/runtime-pilot.md`，按 `8-stage` 试点分支调用 `tw/runtime_cli.py`。不得进入下方旧流程或读写其指针。指定阶段须与 plan 返回的阶段 3 一致。

## 固定程序（逐步执行，不得跳步）

### Step 1 Gate Check
Read 本 plugin 的 `tw/protocols/gate-protocol.md` 与 `tw/protocols/state-protocol.md`，
执行 Gate Check 节（N=3）：读 `.claude/workflows/.current` → `<feature>/state.json`，
四分支校验 `current_stage`。不满足 → 报告状态并停止。

### Step 2 解析 profile（三级，多子系统+混合端支持）
在更新状态前执行 `python -I "<plugin>/tw/runtime_cli.py" resolve --project-root "<项目>" --workflow 8-stage --feature "<feature_name>" --legacy`。使用工具虚拟环境和绝对路径，以 `binding.pack` 选择清单，按 `sources.pack` 相对项目 `.claude/` 读取实际配置。歧义或配置错误时停止，不用根包兜底。
- 约定读取：混合子系统优先读「项目约定（<platform> 端）」小节，无则读平铺约定；
  同时读「项目现状偏差」小节（存量写法违反硬规则，新代码**不沿用**）
- 记录：`pack`、`paths`、`run`、`data_layer`、对应端「项目约定」「项目现状偏差」与
  「项目坑点表」；`kb`/`external_sync` 从仓库级 project_profile.md 读

### Step 3 加载域包
Read 本 plugin 的 `tw/packs/<pack>/pack.yaml`：确认 `stages."3".status == implemented`
（stub → 告警停止）；Read 其 `file` 指向的阶段指令（+ references/substeps 声明的附件）；
Read 域包 `pitfalls.md`，与 profile 项目坑点表合并入工作上下文。

### Step 4 执行阶段指令
按域包 stage3 指令执行。输出双格式：stage3_assertions.md（人读：覆盖模型/三路由/金字塔分析）+ stage3_assertions.json（机器读：结构化断言清单，UI/DB/API 三路由）。DB 断言通道从 `profile.data_layer.db_assert_channel` 读。impl 只写验证语义+路由；未经真实页面/表结构核实的细节标注「待阶段 4 核实」，不在本阶段拍板（防猜测）。

### Step 5 Exit Gate
按 gate-protocol.md 的 Exit Gate 节执行五步：
写产出物（pack.artifacts."3" 声明）→ 审查门（**强制**：写完断言清单暂停等用户确认） → 更新 state.json
→ 坑点三层路由回写 → 刷新 dashboard.md + 运行 validate（非 strict）。

完成后提示下一步 `/tw:ui-test-case`（状态推进由 Exit Gate Step 3 按协议执行）。
