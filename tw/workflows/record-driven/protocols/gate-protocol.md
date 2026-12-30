# Record Workflow Gate Protocol（录制工作流门禁协议 v1.0）

> 所有 `/tw:record-*` 阶段命令的执行框架。分发器 SKILL.md 只是薄壳，门禁逻辑在这里。
> 与 8 阶段工作流的 `tw/protocols/gate-protocol.md` **平行独立**，共享设计语言但不共享文件。
>
> 分发器固定五步：**Gate Check → 读 profile + 加载 workflow.yaml → 加载域包阶段指令 → 执行 → Exit Gate**。

## 0. 前置：profile 检查

每个分发器第 2 步读取项目根相对路径 `.claude/project_profile.md`：

- **缺失** → 停止，输出引导："本项目未接入 TW 工作流。请先运行 `/tw:project-scan`。"
- 存在 → 记录 `pack`（激活域包）、`paths`、`run`、`data_layer`、`kb`

**域包兼容性检查**：读 `tw/workflows/record-driven/workflow.yaml` 的 `applies_to_packs`。
若 `profile.pack` 不在其中 → 停止，提示："当前域包 `<pack>` 不支持录制驱动工作流（仅 playwright-python）。"

## 1. Gate Check（入口闸门，阶段命令必须执行）

```
1. 读 .claude/record-workflows/.current
   → 不存在：停止，提示"无活跃录制工作流。请先 /tw:record-feature <name>"
2. 读 .claude/record-workflows/<feature>/record_state.json
   → 不存在：停止，同上
   → workflow 字段 != "record-driven"：停止，提示状态文件不属于本工作流
3. 四分支校验 current_stage（N = 本命令的阶段号）：
   a. current_stage < N        → 拒绝："请先完成阶段 <current_stage>（/tw:record-status 查看）"
   b. current_stage > N 且
      stages.<key>.status == done
                               → 提示"阶段 N 已完成。重跑需先改对应产出物并手动重置该阶段状态"，停止
   c. current_stage == N 且
      status ∈ {pending, failed}
                               → 置 in_progress（started_at=now），继续执行
   d. current_stage == N 且
      status == in_progress    → 继续执行（恢复中断的阶段）
```

**特殊分支（阶段 3 的回拨重跑）**：`current_stage == 3` 且 `3_case.status == done` 且
（`4_run.status == failed` 或 `5_review.status ∈ {done, failed}`）时——这是执行失败或
审核不通过回拨后的重跑场景，视同分支 c 进入，并把 `3_case.status` 置回 `in_progress`。

## 2. Exit Gate（出口闸门，五步顺序执行，缺一不可）

旧任务先完成以下三项，按顺序核验。

1. 写入产物，核对工作流和任务标识，保存本次执行证据。
2. 有结构化清单时运行 `python "<plugin>/tw/tools/validate_artifacts.py" --workflow record-driven --feature-dir "<任务目录>" --stage <阶段号>`，非零退出码即停止。产物合格后处理审查，核对候选仍与受审材料一致。
3. 更新状态。由本线更新工具重读原任务并对比快照。并发冲突后重新读取并再做决定。试点仅使用 runtime_cli.py 的状态动作。

### Step 1 写产出物
按 `workflow.yaml artifacts.<N>` 声明的文件名写入 `.claude/record-workflows/<feature>/`。
产出文件末尾固定两节：`## Skill 回写记录`、`## 人工介入记录`。

### Step 2 审查门
按 `workflow.yaml` 的 `review_gate` 字段判定：

| 阶段 | review_gate | 行为 |
|---|---|---|
| 1 录制 | `none` | 出口不设审查门；但阶段内有 **1e 操作序列人工核对**（见 stage1_capture.md——逐条确认无遗漏后推进；single 模式无阶段 2 拆解兜底，**不可跳**；非 manual 模式无法暂停时记 `review_needed=true` 留痕） |
| 2 生成用例 | `mandatory` | 写完 `stage2_cases.md/.json` 后**暂停**，等用户确认用例清单 + 每条用例的 `data_plan`（数据来源/前置准备/后置清理） |
| 3 开发用例 | `substep` | 阶段内部 3a（plan）暂停；出口不暂停 |
| 4 执行并修复 | `none` | 直接推进（失败走回拨，见 Step 3） |
| 5 代码审核 | `mandatory` | 写完 `stage5_review.md` 后**暂停**，等用户裁决阻塞项是否已修；通过即工作流完成 |

判定 `human_intervention`：用户修正/补充/否决过 → `true` + `intervention_note`；AI 独立完成 → `false`。

**自动模式下的审查门行为**：

| 调用方 | mode | Step 2 行为 |
|---|---|---|
| `/tw:record-dev` 等单阶段命令 | manual | 强制审查门阶段暂停，等用户确认 |
| `/tw:record-auto` | semi-auto | **不暂停**，记录 `review_needed=true`，继续 Step 3-5；暂停由 auto 在 Exit Gate 后统一处理 |
| `/tw:record-auto --full` | full-auto | **不暂停**，全程无暂停 |

实现方式：Exit Gate Step 2 读 `record_state.json.mode`，若 `mode != manual` 则跳过暂停，
仅记录审查需求；auto skill 负责在 Exit Gate 完成后检查 `review_needed` 并展示暂停 UI。

### Step 3 更新 record_state.json
```
stages.<key>.status = done
stages.<key>.completed_at = now
stages.<key>.human_intervention = true/false
current_stage = 第一个非 done/skipped 的阶段号，全部完成时为 6
仅当所指阶段为 pending 且能力可用时启动并写 started_at。
```

**失败路径（两条回拨）**——`3_case.rework_round` 记录**回拨进入阶段 3 的次数**
（阶段 5「需修」与阶段 4 失败**共用同一计数**；阶段 4 内部的「7 轮探查-修复循环」
不写该字段，用尽触发回拨时才 +1）。`rework_round > 2` → 停止推进，报警提示人工介入
（与校验器 `REWORK_CAP = 2` 一致）：

- **阶段 4 七轮探查-修复用尽仍失败**（manual / semi-auto；**full-auto 例外见 §5.4**：停止推进，不自动回拨）：
  `4_run.status = failed`，`current_stage = 3`，`3_case.status = in_progress`，
  `3_case.rework_round += 1`。附 7 轮现场证据，提示 `/tw:ui-test-diagnosis` 深度诊断。
- **阶段 5 审核结论为「需修」**（存在阻塞项）：
  `5_review.status = done`（审核动作已完成），`current_stage = 3`，`3_case.status = in_progress`，
  `3_case.rework_round += 1`——修复走整轮：重新开发 → 重新执行 → 重新审核
  （修复可能改变行为，如补上漏掉的断言后用例可能变红，必须重跑验证）。

### Step 4 坑点三层路由回写（强制，无新增也要显式标注"本阶段无新增坑点"）

路由启发式与 8 阶段工作流**共用同一套心智**（这里不重复定义，直接沿用）：

```
Q1 换个同技术栈项目还会出现？ → 否：【项目层】写入 .claude/project_profile.md「项目坑点表」
Q2 换个技术栈还会出现？       → 否：【域层】追加到项目内 .claude/tw_feedback.md（待提交队列）
Q3 是业务语义/流程规则？      → 是：【业务层】KB（按 profile.kb.writeback）
                              否：不入库，仅记入当次阶段产出
```

**域层坑点的落点与 8 阶段一致**：写入项目内 `.claude/tw_feedback.md` 待提交队列，
**不直接改 plugin 缓存里的 pack pitfalls.md**（升级会丢失）。由 `/tw:feedback` 整理后
提交维护者合入域包。录制工作流新发现的坑点按同一格式追加，`来源阶段`列填录制工作流的阶段名。

**Step 4 完成后即时反馈（强制）**：若有域层坑点入队，必须打印
```
✓ 域层坑点已入队 .claude/tw_feedback.md（当前队列 N 条待提交）
```

### Step 5 刷新 dashboard.md + validate
- 把 feature 移到对应阶段桶，更新 `.claude/record-workflows/dashboard.md` 头部计数与统计表
- 运行：`python "<plugin>/tw/workflows/record-driven/tools/validate_record_workflow.py" --workflows-dir "<项目>/.claude/record-workflows" --profile "<项目>/.claude/project_profile.md" --feature "<feature_name>"`
  （非 strict），有新 warning 当场处理

## §3 录制能力与职责边界

绑定后先查工作流适用域包、`auxiliary.record.file`、阶段状态和 `pack_path`。手册缺失、目标阶段为 stub、域包未声明录制能力时，列出冲突并停止，不执行阶段指令或写入工作流状态。独立录制的脚本导入仍需完成 1e。
（硬约束）

- **域包阶段指令文件禁止直接写 `record_state.json` / `.current` / `dashboard.md`**——状态推进只能由分发器在 Exit Gate 执行
- 域包阶段指令以「Exit Gate 输入」小节收束：产出物清单、审查门结论建议、坑点候选（带路由标注）
- `/tw:record-feature` 只负责创建（建目录/state/.current/dashboard 首行）；
  `/tw:record-status` 只负责调度展示——创建与调度分离

## 4. bypass 建议（反模式警告）

`/tw:record-status` 不提供 bypass 子命令。若确需跳过某阶段，手动改 `record_state.json`
的对应 `status: skipped` 并登记 `bypasses` 数组（reason ≥5 字符）——这是低频操作，
**改完建议立即跑一次校验器自查**
（`python "<plugin>/tw/workflows/record-driven/tools/validate_record_workflow.py" --workflows-dir "<项目>/.claude/record-workflows" --profile "<项目>/.claude/project_profile.md" --feature "<feature_name>"`），
确认 `skipped ↔ bypasses` 对账无误、reason/timestamp 合法再继续。以下阶段跳过需三思：

- **阶段 5（代码审核）**：**强烈不建议**。审核是断言覆盖的唯一把关点，跳过等于放弃质量闸门
  （工作流将以"跑过但没人审"的状态收场）。
- **阶段 2（生成用例）**：**不建议**。用例清单是整条工作流的输入，跳过则阶段 3 无依据。

> **`bypasses` 只记阶段级跳过**（与 `status: skipped` 一一对账，校验器按此检查）。
> **审查门**被跳过/放行**不写 `bypasses`**——记在阶段条目上：有人参与时
> `human_intervention = true` + `intervention_note`；无人参与（`--full`）时 `review_needed = true`。
> 见 §5.3 各暂停选项。

## 5. 自动运行模式（/tw:record-auto）

### 5.1 Exit Gate 五步不变，Step 2 有模式差异
同 §2 Step 2 表格。

### 5.2 推进方式

| 调用方 | mode | Exit Gate 后的行为 |
|---|---|---|
| 单阶段命令（`/tw:record-capture` 等） | manual | 停止，等用户调用下一阶段命令 |
| `/tw:record-auto` | semi-auto | 检查是否暂停点（阶段 2 / 5），是则暂停等待确认，否则自动执行下一阶段 |
| `/tw:record-auto --full` | full-auto | 直接自动执行下一阶段，无暂停 |

### 5.3 暂停点机制（semi-auto）

`/tw:record-auto` 在阶段 **2 与 5** 的 Exit Gate 完成后暂停（阶段 3 的暂停发生在内部 3a）：

```
⏸️ 阶段 N 完成 - <阶段名>审查
━━━━━━━━━━━━━━━━━━━━━━━━━━
[该阶段产出摘要]
  - 阶段 2: 用例清单表（TC 编号 / 标题 / 类别 / 依据来源）
  - 阶段 5: 审核报告（五类检查结果 + 分级问题列表 + 结论）
━━━━━━━━━━━━━━━━━━━━━━━━━━
选择:
  [Enter] 确认，继续下一阶段
  [edit]  输入修改意见（如"TC03 的边界值应该取 51 不是 50"），AI 调整后重新展示
  [skip]  跳过此门（记 `human_intervention = true` + `intervention_note`；**不写 bypasses**——该数组只记阶段级跳过，见 §4）
  [exit]  退出，稍后手动继续（workflow 停留在当前阶段）
```

**阶段 5 结论为「需修」时特殊处理**：

```
⏸️ 阶段 5 完成 - 代码审核发现阻塞问题
━━━━━━━━━━━━━━━━━━━━━━━━━━
[阻塞项列表：类别 / 文件:行 / 问题 / 建议]
━━━━━━━━━━━━━━━━━━━━━━━━━━
选择:
  [fix]   让 AI 回阶段 3 修复后重走整轮（开发→执行→重审，≤2 轮）
  [accept] 接受现状并继续（记 `human_intervention = true` + `intervention_note` = 用户裁定放行 + reason，警告：质量问题未解决；**不写 bypasses**）
  [exit]  退出手动处理
```

### §5.4 full-auto 模式的错误处理

3 类必须停及两类确定性处理如下。每次先核对登记的运行号，避免重放外部动作。

| 优先级 | 证据 | 处置 |
|---|---|---|
| 1 | 阶段 2 的 `evidence.degraded` 为真 | 停在清单门，列明缺少的来源和补证方法 |
| 2 | 环境问题 / 真实 bug | 停在执行阶段，保留首个失败，交由责任方处理 |
| 3 | 非 strict 校验器报 ERROR | 停止并列出字段、文件及恢复条件 |
| 4 | 脚本修复额度用尽 | 留在执行阶段，保留最后一轮结果 |
| 5 | 独立审查要求修改 | 按开发回拨额度重开。超过额度停止 |

停止格式为任务名、阶段、原因、已产生的副作用、证据路径、解除条件和续跑入口。警告单列。试点采用运行器返回的动作和原因，风险放行必须另行裁决。

`--full` 无人暂停兜底，因此**能用状态机自洽处理的自动处理，需要判断力的停下报告**：

| 情形 | 处理 |
|---|---|
| 阶段 5 存在阻塞项（结论「需修」） | **自动回拨阶段 3** 修（重走 3→4→5 整轮），受 `rework_round > 2` 上限约束；超限 → 停止报告 |
| 阶段 4 七轮修复用尽仍失败 | 记录 `4_run.status = failed`，**停止推进**，不自动再回拨阶段 3（无人工判断时反复回拨只会空转） |
| 阶段 2 `evidence.degraded == true` | **停止报告**——依据不足的用例集不该无人确认就进入开发 |
| 阶段 4 归因为环境问题 / 真实 bug | **立即停止**，不改脚本绕过（改了就是假绿） |
| 任一 validator 报 ERROR | **停止报告** |

停止时输出：
```
⛔ 全自动推进已停止：<原因>
已完成阶段：<列表>
待人工决策：<具体问题 + 相关文件:行>
继续方式：修复后调 /tw:record-<stage> 或 /tw:record-auto <feature>
```

**阶段 5（代码审核）是终点**——审核通过即 `current_stage = 6`，工作流以质量门收尾。

## §7 录制证据与产物

录制结束前核对每个动作和录制目标。派生清单需覆盖所有有效步骤。重开发后重新采集执行证据，最后一次独立审核必须以修复后的代码为准。审核未完成时保留缺失清单，暂停裁决。
