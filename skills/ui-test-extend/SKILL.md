---
name: ui-test-extend
description: >
  [TW 辅助] 基于已开发完成的用例派生新场景：复用现有 test 方法 / PO / 断言，只改必要部分；
  只差数据 → 并入 parametrize（data_rows），逻辑不同 → 新建用例。
  先出差异计划并暂停审查，确认后改代码、更新用例清单、跑新用例 + 回归原用例。
  触发：用例扩展 / 基于已有用例加场景 / 改一下就是另一条用例 / extend case。
---

# /tw:ui-test-extend — 基于已有用例派生新场景

> 先按插件 `docs/runtime-pilot.md` 用 `tw/runtime_cli.py route --entry ui-test-extend --project-root <宿主绝对路径>` 查询使用范围。 关联 --pilot 时同时传 --workflow 和 --feature，记录具名任务和尝试号。 禁止推进阶段、改写任务状态或当前指针。 试点只生成变更计划，列清原场景与新增点的复测范围，触及批准预期须重新审核。

## 定位

- **独立辅助 skill**：不进 8 阶段 / 录制工作流状态机，不改 `state.json` / `record_state.json`
- 适用对象：**已开发完成**的用例（8 阶段 stage4 之后 / 录制工作流 stage3 之后）
- 不替代 `/tw:ui-test-case`（从零写用例）或 `/tw:record-dev`（按清单开发）
- 核心思路与框架既有纪律同源：**先对账，再改最小差异**——不是复制整条用例改。

## 前置

- Read `.claude/project_profile.md`（缺失 → 引导 `/tw:project-scan`）
- Read 激活域包 `pack.yaml` + `pitfalls.md`，与 profile 项目坑点表合并
- Read `tw/protocols/case-expansion-protocol.md`：§0（禁止凭空生成）、§2.3（中英双语查重）、
  §3.5（数据计划）
- Read `tw/protocols/assertion-protocol.md`：断言三维分类、路由规则、等待与断言分离、
  业务语义封装

## 输入

```
/tw:ui-test-extend --case TC03 "<新场景描述>"
/tw:ui-test-extend --test tests/xxx/test_yyy.py::test_zzz "<新场景描述>"

可选：
  --feature <name>   指定 feature（默认读两个 .current 指针）
  --plan-only        只出差异计划，不实现
```

- `--case`：优先从 8 阶段 `stage1_cases.json` 或录制 `stage2_cases.json` 定位
- `--test`：没有用例清单时直接给文件 + 方法
- 两者都给 → `--case` 优先，`--test` 作为定位兜底
- 新场景描述缺失 → **问一次**，不自行假设

---

## 固定程序（逐步执行，不得跳步）

### Step 1 定位已有用例

1. 解析 profile + 激活域包。
2. 定位 feature 目录：
   - `--feature` → `.claude/workflows/<feature>/` 或 `.claude/record-workflows/<feature>/`
   - 否则读 `.claude/workflows/.current` 与 `.claude/record-workflows/.current`；
     用 `--case` 在两边清单里查找，命中哪边用哪边
   - 两边都没有 → 必须给 `--test`
3. 定位 case entry：
   - `--case` → 在 `stage1_cases.json` / `stage2_cases.json` 的 `cases[]` 按 `id` 查
   - `--test` → 无清单，直接读代码
4. 定位测试方法（有清单时，按优先级）：
   - `stage4_plan.md`（8 阶段）或 `stage3_plan.md`（录制）的「用例 → 测试方法映射」
   - 在 `profile.paths.test_root` 搜 TC 编号 / `allure.title` / 用例标题关键词
   - 仍找不到 → **要求 `--test`**，不猜
5. 读取已有用例：
   - 测试方法 + PO 调用 + fixture + `parametrize` 数据 + 断言
   - 用例清单条目：`steps` / `assertions` / `data_plan` / `data_rows` / `evidence`
6. **缺任何关键项 → 报告缺什么并停止**，不猜。

### Step 2 差异分析

把已有用例拆成四类元素：**步骤 / 数据 / 断言 / 前置清理**。对照新场景逐项分类：

| 分类 | 含义 | 动作 |
|---|---|---|
| `reuse` | 原样复用 | 不动 |
| `parameterize` | 步骤/断言不变，只差数据 | 并入现有用例 `data_rows` |
| `add` | 新增步骤/断言/数据 | 新建 |
| `change` | 改预期/改分支/改顺序 | 原地改 |
| `remove` | 新场景不需要 | 标记，不随便删原用例 |

**判别结果**：
- 只有 `reuse` + `parameterize` → **数据变体**
- 有 `add` / `change` / `remove` 涉及步骤或断言 → **场景变体**

**证据门控**（沿用 `case-expansion-protocol` §0 / §2）：
- 每个 `add` / `change` 必须有 `evidence`（KB / DOM / 用户确认）
- 无依据 → 标「待确认」，审查门裁决；**不生成假设用例**
- **先查重**（中英双语）：按测试文件名关键词 + PO 类名/文件名搜 `profile.paths.test_root`；
  命中 → 提示「与已有用例 X 重叠，建议并入/复用」，审查门裁决

### Step 3 差异计划 + 强制审查门

产出 `extend_plan_<TC>.md`（或对话内展示），必须包含：

```
源用例：<TCxx 标题 / 测试文件::方法>
新场景：<用户描述>

判别：数据变体 / 场景变体

差异表：
  分类 | 元素 | 现有 | 新场景 | 动作 | 依据
  reuse       | ... | ... | ... | 不动 | ...
  parameterize| ... | ... | ... | 加 data_rows | KB:...
  add         | ... | ... | ... | 新建 | KB:...
  change      | ... | ... | ... | 修改 | ...
  remove      | ... | ... | ... | 标记 | ...

将改文件：测试文件 / PO / fixture / 用例清单 / 断言清单
数据计划（场景变体时）：precondition_data / data_source / setup / cleanup / isolation_key
测试计划：新用例怎么跑 + 原用例怎么回归
```

**暂停等用户确认**：

```
[approve]  按计划实现
[edit]     修改计划后重新展示
[override] 强制新建 / 强制并入 data_rows
[exit]     只留计划，不改代码
```

用户确认前**不得改代码**。`--plan-only` 时到这里结束。

### Step 4 实现

**数据变体**
- 在现有 `parametrize` 增加数据行；**不改测试方法结构**
- 更新用例清单 `cases[].data_rows`（没有该字段则新增）
- 不新增 test 方法、不新增断言

**场景变体**
- 新建 test 方法；**复用已有 PO 方法**
- 只在必要时新增 PO 方法（按域包 `lean_code_ladder` 自检）
- 用例清单新增一条：
  `id` / `title` / `category` / `scene` / `steps` / `evidence` / `data_plan` /
  `assertions` / `implemented`
- 8 阶段：同步在 `stage3_assertions.json` 增加断言（`case_id` = 新 id，
  遵循 `assertion-protocol` 的 13 字段）
- 录制：断言直接写入 `stage2_cases.json` 的新 case entry
- 追加 `stage3_files.md` / `stage4_files.md` 的实际文件清单（不改历史）

**硬纪律**
- **不改原用例的断言/数据/步骤**（只新增变体；确需修改原用例 → 按原工作流回阶段修正）
- 不裸写 locator 断言（沿用 `assertion-protocol` §8）
- 数据准备/清理按 `data_plan`（**前置清理 + 后置清理**，保证幂等）

### Step 5 验证与回归

- **跑新用例**
  - 数据变体：只跑新增的 `parametrize` 行
  - 场景变体：跑新 test 方法
- **回归原用例**（必须）：跑原 test 方法 / 原数据行
- 结果处理：

| 结果 | 动作 |
|---|---|
| 都通过 | 进入 Step 6 |
| 新用例失败 | 报告失败断言 id + 现场；用户选 `[fix]` / `[exit]` |
| **原用例回归失败** | **停止，不自动改原用例**；报告并让用户决定回退/接受 |

- 复杂失败（业务/数据/环境类）→ 转 `/tw:ui-test-diagnosis`

### Step 6 产出

写 `extend_<TC>.md`（feature 目录）：

```markdown
# <feature> 用例扩展记录：<TCxx> → <新场景>

## 源用例 / 新场景
## 判别结果（数据变体 / 场景变体）
## 差异计划（最终版）
## 依据与查重结果
## 实现摘要（改了哪些文件）
## 测试结果（新用例 / 原用例回归）
## 人工决策记录（approve / edit / override）
```

- 更新用例清单的 `data_rows` 或新增 case
- **不碰状态机**，不改历史阶段产出

---

## 反模式

- ❌ 只差数据却新建用例 → ✅ 并入现有用例的 `data_rows`（parametrize）
- ❌ 复制整个测试方法再改 → ✅ 复用 PO + 最小差异
- ❌ 无依据生成新场景 → ✅ 标「待确认」，审查门裁决
- ❌ 改原用例让新场景通过 → ✅ 只新增变体；原用例改动走原工作流
- ❌ 不回归原用例 → ✅ 必须回归
- ❌ 跳过审查门直接改代码 → ✅ 差异计划确认后才实现

## 与现有命令的边界

| 场景 | 走什么 |
|---|---|
| 从零写一条新用例 | `/tw:ui-test-case` |
| 按录制清单开发用例 | `/tw:record-dev` |
| **基于已开发完成的用例派生新场景** | **本命令** |
| 只有测试点、没有现有用例 | `/tw:ui-test-case` |
| 用例失败原因不明 | `/tw:ui-test-diagnosis` |
| 抓页面 DOM / 截图 | `/tw:dump-page` |