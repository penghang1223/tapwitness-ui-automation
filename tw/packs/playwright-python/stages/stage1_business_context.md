# 阶段 1：业务知识召回 + 用例派生（Playwright 域）【强制审查门】

> 通用阶段注册表 tw/protocols/stage-registry.md §6.2 前置确认门 → 实质缺口门 → 用例审核门，按此顺序检查。

## 目标
在写任何代码前完成两件事：

1. **召回业务全貌**：实体、规则、页面流程、前置条件、异常分支
2. **派生用例清单**：从召回的**已确认依据**派生正向/边界/负面用例，供阶段 2/3/4 消费

**没有业务理解的自动化 = 照着按钮乱点；没有用例清单的开发 = 全靠猜。**

## 前置输入
- `profile.kb.path`（知识库路径；none 表示无 KB）
- feature 名与用户给出的模块/功能描述
- **`tw/protocols/case-expansion-protocol.md`**（L0 用例扩展协议）：
  §0 禁止凭空生成 / §2 依据三路 / §3 派生规则 / §4 schema / §0.6 8 阶段用法

## 步骤

### 0. 召回来源与范围确认（强制前置确认门，召回前执行）

**来源没确认前不许开始召回**——召回方向错了，后面 7 个阶段全部建在错误地基上。
列出以下**实际值**（从 profile 读，禁止硬编码），暂停等用户确认：

```
📋 阶段 1 前置确认：召回来源与范围
━━━━━━━━━━━━━━━━━━━━━━━━━━
召回来源（profile 实际值）：
  1. 知识库 KB：<profile.kb.path 实际值；none → 标注"无 KB，仅项目侧补充"；
     路径不存在/打不开 → 当场报失效，问用户新地址>
  2. 存量代码：<profile.paths.test_root 等> 下检索同模块用例与 Page Object
  3. 数据层：<profile.data_layer 概要>（供数据依赖背景，细节阶段 2 再定）
  4. 额外材料（问用户有无）：PRD/需求文档/接口文档/DB 表结构/页面截图
被测范围（回显待确认）：
  - 模块：<feature 名 + 用户描述解析出的模块名>
  - 涉及页面/功能点：<初步判断；无法预判则写"召回后确定">
━━━━━━━━━━━━━━━━━━━━━━━━━━
请确认或修正：
  [Enter] 来源与范围正确，开始召回
  [edit]  修正（如"KB 别用，我给你 PRD"/"只召回创建页，列表页不涉及"）
```

- **manual 模式**：暂停等用户确认，**确认前不执行第 1-3 步**
- **semi-auto / full-auto**：阶段内无法暂停 → 在阶段条目记 `review_needed = true`，
  按 profile 默认来源召回；semi-auto 由 auto skill 在阶段 1 出口暂停点统一补确认
  （用户可 [edit] 修正范围 → 按修正后范围重新召回并更新产出）；
  full-auto 无暂停，产出 stage1_business.md 顶部**必须标注 `⚠️ 召回范围未经用户确认`**
- 确认/修正结果记入产出「召回来源与范围（已确认）」小节

### 1. 有 KB（profile.kb.path 非 none）
- 读 KB 的索引/schema（如 CLAUDE.md 或 index），按 Query 工作流召回与被测模块相关的页面
- 重点关注：实体字段与约束、状态流转规则、页面入口与跳转条件、已知坑点
- KB 中没有的模块 → 明确记录"KB 无覆盖"，转向第 2 步从项目侧补

### 2. 项目侧补充（无 KB 或 KB 不全时）
- 被测系统的需求文档/PRD（用户提供）
- 项目内已有相关用例与 Page Object（`profile.paths` 下检索同模块代码）——已有用例隐含业务规则
- 询问用户：关键业务规则、测试账号、环境（SIT/UAT）

### 3. 页面流程梳理（UI 自动化特有）
- 涉及哪些页面？每步操作什么？
- 页面间跳转条件（什么按钮/什么状态才能进下一步）
- 异常分支（校验失败、权限不足、数据为空时页面表现）
- Web 特有：iframe 层级、新开 tab、弹窗/抽屉类组件

### 4. 召回完整性检查（派生前，新增）

召回结束后，把每一条依据归入下表，产出「召回完整性清单」：

| 状态 | 含义 | 能否派生 |
|---|---|---|
| ✅ 已确认 | KB 明确规则 / 用户确认 / PRD | ✅ 可派生 |
| 🟡 DOM 推断 | 只有页面约束（required/maxlength/options） | ✅ 可派生，标注「依据限于页面」 |
| 🔴 UNKNOWN | 查不到 | ❌ 不派生，列入待确认 |
| ⚠️ CONFLICT | 来源 A/B 冲突 | ❌ 不派生，问用户裁决 |
| ⬜ 资料缺失 | 需要 PRD/DB/接口文档 | ❌ 问用户要 |

**实质缺口门**：若 UNKNOWN / CONFLICT / 资料缺失**影响用例派生** → 暂停，逐条问用户：

```
📋 召回完整性检查（派生前）
━━━━━━━━━━━━━━━━━━━━━━━━━━
已确认：N 条
UNKNOWN：<规则/字段>（影响 TCxx 派生）
CONFLICT：<状态 X> 来源 A vs 来源 B
资料缺失：<PRD/DB/接口文档>
━━━━━━━━━━━━━━━━━━━━━━━━━━
请选择：
  [provide] 我补充资料/规则（补充后重新检查）
  [confirm] 按现有已确认依据派生（缺失项不生成，产出显式标注）
  [single]  只出主流程（不做边界/负面）
```

- 缺口**不影响**派生 → 不暂停，写入产出「召回完整性清单」继续
- 缺口影响派生 → **必须问，不能静默跳过**
- 用户补充的规则标 `business_confirmation`，按 `profile.kb.writeback` 回写 KB 并纳入派生

### 5. 用例派生（证据门控，新增）

**先读 `tw/protocols/case-expansion-protocol.md` §0 / §0.6 / §2 / §3 / §4。**

#### 5.1 派生模式

| 模式 | 行为 | 适用 |
|---|---|---|
| **full**（默认） | 正向 + 边界 + 负面完整派生 | 有足够已确认依据 |
| **single** | 只出主流程 1 条，跳过拆解与派生；依据尽力而为；未核实断言标「待阶段4/5核实」 | 录制场景 / 简单功能 / 用户指定 |

模式在产出顶部显式标注 `expansion_mode`。用户未指定时默认 full；证据不足时按第 4 步 `[single]` 降级。

#### 5.2 硬纪律（继承 L0 §0 / §2 / §3）

1. **只从 confirmed / inferred 派生**；`assumed`（AI 推测）**不生成用例**，只列「待确认假设」
2. 每条用例必须带 `evidence`（来源 + 原文/字段/规则）与 `evidence_level`（confirmed/inferred）
3. **用例 vs 数据行分离**：同前置 + 同步骤 + 同预期 → 1 条用例，数据差异写进 `data_rows`
   （测试代码用 `parametrize`），不拆成多条
4. **新增用例的唯一判据**：会走到不同代码分支 / 业务规则 / 状态流转
5. 不做笛卡尔积；正向变体只取业务上有意义的组合
6. **无依据 → 不生成**，在产出「未生成项」中显式标注原因

#### 5.3 降级策略（L0 §2.4）

- KB 缺失但 DOM 可采 → 只出 DOM 约束类边界，标注「业务规则类边界未覆盖」
- KB 与 DOM 都缺 → 只出正向变体，顶部标
  `⚠️ 依据缺失，边界/负面未生成；建议补 PRD 或 /tw:dump-page`
- **绝不编造**

### 6. 用例清单人工审核门（强制，新增）

派生完成 → **暂停**，展示用例清单：

```
📋 用例清单待审核（阶段 1 出口，强制）
━━━━━━━━━━━━━━━━━━━━━━━━━━
编号 | 标题 | 类别 | 依据 | 证据级别 | 优先级 | AI建议
TC01 | 航后任务书-正常提交 | 正向 | KB:post-flight §5 | confirmed | P0 | keep
TC02 | 航后任务书-起落45分钟 | 边界 | KB:post-flight §5 | confirmed | P1 | keep
TC03 | 航后任务书-起落44分钟 | 边界 | KB:post-flight §5 | confirmed | P1 | merge→TC02（仅数据不同）
━━━━━━━━━━━━━━━━━━━━━━━━━━
逐条处置：[keep] / [merge] / [delete] / [edit]
整体：[approve-all] / [re-derive]
```

- AI **必须主动给合并/删除建议**（只差数据的标 `merge`，同分支的标 `delete`）
- 用户确认前不进阶段 2
- 审核结果（keep/merge/delete/edit）记入产出，`human_intervention=true`
- 非 manual 模式按 gate-protocol 记 `review_needed=true`，由 auto skill 在阶段 1 出口暂停点补审核

## 产出要求

### stage1_business.md（人读）

```markdown
# <feature> 业务知识

## 召回来源与范围（已确认）
- 来源：KB <地址 + 检索范围，或"无 KB"> / 存量代码 <目录> / 用户提供文档 <清单，或"无"> / 用户口述
- 范围：被测模块 / 页面 / 功能点（第 0 步确认的口径）
- 确认状态：已确认（用户修正过则附修正内容） / ⚠️ 召回范围未经用户确认（full-auto 留痕）

## 业务实体与规则
（字段、约束、状态流转——标注来源：KB 页/PRD/用户口述）

## 页面流程
| 步骤 | 页面 | 操作 | 跳转条件 |
（含异常分支小节）

## 前置条件
（账号/权限/数据/环境）

## 已知坑点（KB/历史用例中提到的）

## 召回完整性清单
| # | 依据 | 状态（已确认/DOM推断/UNKNOWN/CONFLICT/资料缺失） | 来源 | 影响派生 |
（第 4 步产物；UNKNOWN/CONFLICT 必须显式列出，不许省略）

## 未生成项
（无依据而**未生成**用例的规则/场景 + 原因；没有则写"无"）

## 用例派生摘要
- 派生模式：full / single
- 用例数：N（正向 X / 边界 Y / 负面 Z）
- 依据覆盖率：已确认 M 条 / UNKNOWN K 条
- 审核状态：已审核（用户处置：keep X / merge Y / delete Z / edit W）

## KB 覆盖情况
（召回了哪些页；哪些是本项目新补的——阶段 8 反哺依据）
```

### stage1_cases.md（人读）

```markdown
# <feature> 用例清单

## 派生模式与依据
- 派生模式：full / single
- 依据来源：KB <页> / DOM <页面> / 用户确认 <规则> / 存量用例查重 <结果>
- 降级标记：<无 / 部分降级说明 / 完全降级说明>
- UNKNOWN / CONFLICT：<清单，或"无">

## 用例清单
| # | 标题 | 类别 | 场景 | 依据 | 证据级别 | 优先级 | AI建议 | 审核结果 |
|---|------|------|------|------|----------|--------|--------|----------|
| TC01 | ... | 正向 | ... | KB:... | confirmed | P0 | keep | keep |
| TC02 | ... | 边界 | ... | KB:... | confirmed | P1 | merge→TC01 | merged |

## 覆盖分析
| 场景 | 正向 | 边界 | 负面 | 合计 |
|------|------|------|------|------|

## 待人工确认
- [ ] <依据不足或存疑的条目>

## 审核记录
- 审核时间 / 用户处置（keep/merge/delete/edit）/ 修正说明
```

### stage1_cases.json（机器读，阶段 2/3/4 消费）

```json
{
  "feature": "<feature>",
  "workflow": "8-stage",
  "expansion_mode": "full",
  "evidence": {
    "kb": ["<KB 页名>"],
    "dom": ["<页面名>"],
    "user_confirmed": ["<用户确认的规则>"],
    "existing_cases_checked": true,
    "existing_overlap": ["<重叠用例文件名>"],
    "degraded": false,
    "unknown": ["<规则/字段>"],
    "conflicts": ["<来源 A vs 来源 B>"]
  },
  "cases": [
    {
      "id": "TC01",
      "title": "航后任务书-正常提交",
      "category": "正向",
      "scene": "提交航后任务书",
      "evidence": "KB:portal-post-flight §5 时间顺序规则",
      "evidence_level": "confirmed",
      "precondition": "已登录，航班已落地且未超 48h",
      "data_rows": [],
      "steps": ["进入航后任务书页", "填写时间/座位/油量", "点击提交"],
      "priority": "P0",
      "assertions": [],
      "impossible_reason": null,
      "implemented": false
    }
  ],
  "not_generated": [
    { "rule": "<规则>", "reason": "UNKNOWN / CONFLICT / 资料缺失" }
  ],
  "review": {
    "required": true,
    "approved": false,
    "actions": []
  }
}
```

### stage1_cases.json 字段说明

| 字段 | 必填 | 说明 |
|---|---|---|
| `workflow` | 是 | 固定 `"8-stage"`（与录制工作流的 `record-driven` 区分） |
| `expansion_mode` | 是 | `full` / `single` |
| `evidence` | 是 | 依据汇总；`unknown` / `conflicts` / `degraded` 必须如实填写 |
| `cases[].evidence` | 是 | 该用例的依据（来源 + 原文/字段/规则），写不出 → 不生成 |
| `cases[].evidence_level` | 是 | `confirmed` / `inferred`；`assumed` 不允许出现 |
| `cases[].data_rows` | 否 | 同一用例的数据行（供 `parametrize`）；非空表示该用例覆盖多组数据 |
| `cases[].assertions` | 否 | 阶段 3 填充断言 id 列表；阶段 1 留空 |
| `cases[].impossible_reason` | 否 | 该用例被标记不可生成时的原因（正常为 `null`） |
| `cases[].implemented` | 是 | 阶段 4 逐条置 `true`（对齐 `stage4_implemented` 机制） |
| `not_generated` | 是 | 无依据而未生成的规则/场景 + 原因（没有则空数组） |
| `review` | 是 | 审核门状态与用户处置记录 |

## 审查门判据

本阶段设**两道强制门 + 一道条件门**：

1. **第 0 步前置确认门**（召回前）：来源与范围确认；manual 暂停，非 manual 记 `review_needed=true`
2. **第 4 步实质缺口门**（派生前，条件触发）：UNKNOWN/CONFLICT/资料缺失影响派生时暂停
3. **第 6 步用例清单审核门**（出口，强制）：用户逐条 keep/merge/delete/edit 后放行

以下情况也必须停下来问用户：
- KB 与用户描述冲突
- 关键业务规则存在多种解读
- 用例派生出现同分支多条（AI 应主动建议合并，用户裁决）

## 反模式

- ❌ 不确认召回来源与范围就开始召回 → 方向错了后面 7 个阶段全部重建
- ❌ 从 UNKNOWN/CONFLICT 派生用例 → 猜出来的用例污染整条链路
- ❌ 只差数据也拆成多条用例 → 应合并为 1 条 + `data_rows`（parametrize）
- ❌ 没有 `evidence` 的用例 → 不允许写进清单
- ❌ 跳过用例审核门直接进阶段 2 → 过度生成无人把关

## Exit Gate 输入
- 产出物：`stage1_business.md` + `stage1_cases.md` + `stage1_cases.json`
- 审查门：第 6 步用例清单审核结果记 `human_intervention=true` + `intervention_note`
- 坑点候选：KB 中发现的与实现相关的坑（标注路由建议）
