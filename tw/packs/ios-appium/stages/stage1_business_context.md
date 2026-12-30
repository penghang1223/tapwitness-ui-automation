# 阶段 1：业务知识召回（iOS Appium 域）

> 通用阶段注册表 tw/protocols/stage-registry.md §6.2 前置确认门 → 实质缺口门 → 用例审核门，按此顺序检查。

## 目标
写代码前搞清楚：模块实体/字段清单、页面入口路径、分支逻辑、数据依赖。
iOS 特有：**页面源 XML 分析**是定位符设计的前置，不可跳过。

## 前置输入
- `profile.kb.path`（知识库路径，禁止硬编码）
- feature 名与模块名

## 步骤

### 0. 召回来源与范围确认（强制前置确认门，召回前执行）
列出 profile **实际值**（禁止硬编码），暂停等用户确认后才开始召回：
- KB：`profile.kb.path`（none → 标注"无 KB，仅项目侧补充"；路径不存在/打不开 → 当场报失效，问新地址）
- 存量代码：`profile.paths` 下检索同模块用例与 Page Object 的范围
- 数据层：`profile.data_layer` 概要（数据依赖背景，细节阶段 2 再定）
- 额外材料：问用户有无 PRD/需求文档/接口文档/`页面完整信息.xml` 补充
- 回显被测范围：模块 / 页面 / 功能点（无法预判则写"召回后确定"）

**manual 模式暂停等确认，确认前不执行第 1-3 步**；semi-auto/full-auto 无法暂停 →
阶段条目记 `review_needed=true` 按默认来源召回（semi-auto 由 auto skill 在阶段 1 出口
暂停点补确认，用户可修正范围触发重召回；full-auto 产出顶部必须标注
`⚠️ 召回范围未经用户确认`）。确认/修正结果记入产出「召回来源与范围（已确认）」小节。

### 1. KB 召回
- 按 KB 自身 schema 召回被测模块页面（实体、规则、前置条件）
- 必须产出：模块实体清单、字段列表、入口路径、业务规则

### 2. 页面源 XML 分析（iOS 特有，强制）
- 读 KB raw 中对应模块的 `页面完整信息.xml`（路径从 profile/KB 约定取）
- 必须产出：
  - DOM 结构图（Table/Cell/ScrollView 层级）
  - 每个字段的定位方式（ACCESSIBILITY_ID / XPATH / predicate）
  - 滑动方案（哪些元素需 swipe 才可见；lazy-load 元素 visible=false 但 DOM 存在）
- **没有分析 DOM 就写代码 → 反复试错、用错 API、坐标去重等低级错误**

### 3. 向用户确认 4 类信息（KB 不足时）
1. 页面入口位置（从哪进/入口元素/前置条件）
2. 核心功能（必填字段/特殊逻辑：不满意原因、签名等）
3. 提交后行为（返回主页 or 列表页；首次/非首次分支）
4. 测试数据要求（航前/航后/特殊状态）

### 4. 召回完整性检查（派生前，新增）

把每条依据归入：✅ 已确认 / 🟡 DOM 推断 / 🔴 UNKNOWN / ⚠️ CONFLICT / ⬜ 资料缺失。
UNKNOWN/CONFLICT/资料缺失**影响用例派生**时暂停，逐条问用户
`[provide]` 补充 / `[confirm]` 按已确认依据派生（缺失项不生成）/ `[single]` 只出主流程；
不影响则写入产出继续。规则见 `tw/protocols/case-expansion-protocol.md` §0.6。

iOS 域：`页面完整信息.xml` 是 DOM 推断依据；**没有 XML 依据的字段规则不得标 `confirmed`**。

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
- `stage1_business.md`（人读）：召回来源与范围（已确认）/ 业务实体与规则 / 页面流程表（含异常分支）/
  DOM 结构摘要与定位草案 / 前置条件 / **召回完整性清单** / **未生成项** / **用例派生摘要** / KB 覆盖情况
- `stage1_cases.md` + `stage1_cases.json`：用例清单（格式见 `tw/protocols/case-expansion-protocol.md`
  §4 + §0.6；JSON 顶层 `workflow: "8-stage"`）

## 审查门判据
1. 第 0 步前置确认门（召回前；非 manual 记 `review_needed=true`）
2. 第 4 步实质缺口门（条件触发）
3. 第 6 步用例清单审核门（出口，强制）
- KB 与用户描述冲突时暂停确认

## 反模式
- ❌ 不确认召回来源与范围就开始召回 → 方向错了后面 7 个阶段全部重建
- ❌ 不分析 DOM 就写滚动/滑动代码
- ❌ 跳过阶段 1/3 直接写代码 → 漏字段、漏分支、漏 DB 断言

## Exit Gate 输入
- 产出物：stage1_business.md + stage1_cases.md + stage1_cases.json
- 坑点候选（路由标注）
