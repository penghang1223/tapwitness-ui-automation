# 阶段 1：业务知识召回（Android Airtest 域）

> 通用阶段注册表 tw/protocols/stage-registry.md §6.2 前置确认门 → 实质缺口门 → 用例审核门，按此顺序检查。

## 目标
写代码前搞清楚：业务实体/流程、页面入口链、分支逻辑、数据依赖。
App 特有：**页面层级树（控件树）分析**是定位设计前置。

## 前置输入
- `profile.kb.path`；feature/模块名

## 步骤
0. **召回来源与范围确认（强制前置确认门，召回前执行）**：列出 profile 实际值
   ——KB `profile.kb.path`（none → 标注"无 KB，仅项目侧补充"；路径失效 → 当场报，问新地址）/
   存量代码 `profile.paths`（检索同模块用例与 PO 的范围）/ 数据层 `profile.data_layer` 概要——
   并问用户有无额外材料（PRD/需求文档/接口文档），回显被测模块/页面/功能点范围。
   **manual 暂停等确认，确认前不开始召回**；semi-auto/full-auto 无法暂停 → 阶段条目记
   `review_needed=true` 按默认来源召回（semi-auto 由 auto 在阶段 1 出口暂停点补确认；
   full-auto 产出顶部必须标注 `⚠️ 召回范围未经用户确认`）。
1. KB 召回（按 KB schema）：实体、规则、前置条件
2. 控件树分析：用 dump 工具（tools/dump_page_android.md）抓目标页 UI 层级，
   产出：原生/H5 分区、可用 ID/text 的元素清单、需图像兜底的自绘控件清单
3. 向用户确认：入口链 / 权限与弹窗序列 / 提交后行为 / 数据要求（机型/账号/任务状态）

### 4. 召回完整性检查（派生前，新增）

把每条依据归入：✅ 已确认 / 🟡 DOM 推断 / 🔴 UNKNOWN / ⚠️ CONFLICT / ⬜ 资料缺失。
UNKNOWN/CONFLICT/资料缺失**影响用例派生**时暂停，逐条问用户
`[provide]` 补充 / `[confirm]` 按已确认依据派生（缺失项不生成）/ `[single]` 只出主流程；
不影响则写入产出继续。规则见 `tw/protocols/case-expansion-protocol.md` §0.6。

Airtest 域：控件树/图像识别结果是 DOM 推断依据；**图像置信度不作为业务规则依据**。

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
- `stage1_business.md`（人读）：召回来源与范围（已确认）/ 实体与规则 / 页面流程表（含弹窗序列）/
  控件清单与定位草案（Poco/图像/链 三分类）/ 前置条件 / **召回完整性清单** / **未生成项** /
  **用例派生摘要** / KB 覆盖情况
- `stage1_cases.md` + `stage1_cases.json`：用例清单（格式见 `tw/protocols/case-expansion-protocol.md`
  §4 + §0.6；JSON 顶层 `workflow: "8-stage"`）

## 审查门判据
1. 第 0 步前置确认门（召回前；非 manual 记 `review_needed=true`）
2. 第 4 步实质缺口门（条件触发）
3. 第 6 步用例清单审核门（出口，强制）

## 反模式
- ❌ 不确认召回来源与范围就开始召回 → 方向错了后面 7 个阶段全部重建
- ❌ 不抓控件树就写定位 → ID 猜错、H5/原生混用
- ❌ 跳过阶段 1/3 直接写码

## Exit Gate 输入
产出物 stage1_business.md + stage1_cases.md + stage1_cases.json + 坑点候选（路由标注）
