# 阶段 1：业务知识召回（Android Appium 域）

> 通用阶段注册表 tw/protocols/stage-registry.md §6.2 前置确认门 → 实质缺口门 → 用例审核门，按此顺序检查。

## 目标
写码前搞清楚：业务实体/流程、**Activity/页面树**、多端（司机端/设备端/看板端）边界、数据依赖。

## 前置输入
核对项目范围、可用证据和用户确认的业务目标。

## 步骤
0. **召回来源与范围确认（强制前置确认门，召回前执行）**：列出 profile 实际值
   ——KB `profile.kb.path`（none → 标注"无 KB，仅项目侧补充"；路径失效 → 当场报，问新地址）/
   存量代码 `profile.paths`（检索同模块用例与 PO 的范围）/ 数据层 `profile.data_layer` 概要——
   并问用户有无额外材料（PRD/需求文档/接口文档），回显被测模块/页面/功能点范围。
   **manual 暂停等确认，确认前不开始召回**；semi-auto/full-auto 无法暂停 → 阶段条目记
   `review_needed=true` 按默认来源召回（semi-auto 由 auto 在阶段 1 出口暂停点补确认；
   full-auto 产出顶部必须标注 `⚠️ 召回范围未经用户确认`）。
1. KB 召回（profile.kb.path）：实体、规则、前置条件
2. 页面树分析：`adb shell uiautomator dump` 抓目标屏，产出：
   资源 id 清单（`<package>:id/xxx`）/ 仅文本可定位的元素 / 多 Activity 跳转链
3. 向用户确认：入口 Activity / 多端归属（driverApp/devices/board/inout）/ 权限与登录 /
   提交后行为 / 数据要求（环境 SIT/UAT + 账号角色）

### 4. 召回完整性检查（派生前，新增）

把每条依据归入：✅ 已确认 / 🟡 DOM 推断 / 🔴 UNKNOWN / ⚠️ CONFLICT / ⬜ 资料缺失。
UNKNOWN/CONFLICT/资料缺失**影响用例派生**时暂停，逐条问用户
`[provide]` 补充 / `[confirm]` 按已确认依据派生（缺失项不生成）/ `[single]` 只出主流程；
不影响则写入产出继续。规则见 `tw/protocols/case-expansion-protocol.md` §0.6。

Android 域：`uiautomator dump` 的页面树是 DOM 推断依据；Activity 跳转链作为页面流程依据。

### 5. 用例派生（证据门控，新增）

**先读 `tw/protocols/case-expansion-protocol.md` §0 / §0.6 / §2 / §3 / §4。**

- 派生模式：full（正向+边界+负面）/ single（只出主流程 1 条）
- 只从 confirmed / inferred 派生；`assumed` 不生成，只列「待确认假设」
- 每条用例带 `evidence` + `evidence_level`；无依据不生成
- **用例 vs 数据行分离**：同前置+同步骤+同预期 → 1 条用例 + `data_rows`（parametrize）
- 新增用例的唯一判据：走到不同代码分支/业务规则/状态流转
- KB 缺失时显式降级，绝不编造

### 6. 用例清单人工审核门（强制，新增）

派生完成 → 暂停，展示编号/标题/类别/依据/证据级别/优先级/AI建议；
逐条 `[keep]`/`[merge]`/`[delete]`/`[edit]`。AI 必须主动给合并/删除建议。
用户确认前不进阶段 2。审核结果记入产出，`human_intervention=true`。

## 产出要求
- `stage1_business.md`（人读）：召回来源与范围（已确认）/ 实体与规则 / 页面流程表（含 Activity 链）/
  元素清单与定位草案 / 前置条件 / **召回完整性清单** / **未生成项** / **用例派生摘要** / KB 覆盖
- `stage1_cases.md` + `stage1_cases.json`：用例清单（格式见 `tw/protocols/case-expansion-protocol.md`
  §4 + §0.6；JSON 顶层 `workflow: "8-stage"`）

## 审查门判据
1. 第 0 步前置确认门（召回前；非 manual 记 `review_needed=true`）
2. 第 4 步实质缺口门（条件触发）
3. 第 6 步用例清单审核门（出口，强制）

## 反模式
- ❌ 不确认召回来源与范围就开始召回 → 方向错了后面 7 个阶段全部重建
- ❌ 不 dump 页面树就写定位 → id 猜错、包名环境差异漏处理
- ❌ 混淆多端页面（司机端 vs 设备端同名按钮）

## Exit Gate 输入
stage1_business.md + stage1_cases.md + stage1_cases.json + 坑点候选（路由标注）
