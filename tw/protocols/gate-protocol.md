# Gate Protocol（门禁协议 v1.0）

> 所有 /tw:* 阶段命令的执行框架。分发器 SKILL.md 只是薄壳，真正的门禁逻辑在这里。
> 分发器固定五步：**Gate Check → 读 profile → 加载域包 → 执行阶段指令 → Exit Gate**。

## 0. 前置：profile 检查

每个分发器第 2 步读取项目根相对路径 `.claude/project_profile.md`：

- **缺失** → 停止执行，输出引导："本项目未接入 TW 工作流。请先运行 `/tw:project-scan` 探索并组装工作流。"（不自动探索，显式触发）
- 存在 → 记录 `pack`（激活域包）、`paths`、`run`、`data_layer`、`kb`、`external_sync`、正文项目坑点表

## 1. Gate Check（入口闸门，阶段命令必须执行）

```
1. 读 .claude/workflows/.current
   → 不存在：停止，提示"无活跃工作流。请先 /tw:new-feature <name>"
2. 读 .claude/workflows/<feature>/state.json
3. 四分支校验 current_stage（N = 本命令的阶段号）：
   a. current_stage < N        → 拒绝："请先完成阶段 <current_stage>（/tw:workflow-next 查看）"
   b. current_stage > N 且
      阶段 N status == done    → 提示"阶段 N 已完成。按下方重开规则处理，bypass 仅允许向前"，停止
   c. current_stage == N 且
      status ∈ {pending, failed} → 置 in_progress（started_at=now），继续执行
      （failed 仅阶段 5 出现：表示修复后重跑，正常进入）
   d. current_stage == N 且
      status == in_progress    → 继续执行（恢复中断的阶段）
```

**特殊分支（阶段 5）**：旧任务指针为 4 且 4 已完成、5 失败时，确认修复后同时将指针改为 5、5 置 in_progress 并更新 started_at。新任务回拨时重开 4，须先完成 4，再按正常出口进入 5。6 发现新增测试失败时，归档当前回归证据，同一次写入将 5 重开为 in_progress、指针设为 5、6 恢复 pending，清空过期完成时间与判定。再次验证通过才可进入 6。

## 2. Exit Gate（出口闸门，五步顺序执行，缺一不可）

旧任务先完成以下三项，按顺序核验。

1. 写入产物，核对工作流和任务标识，保存本次执行证据。
2. 有结构化清单时运行 `python "<plugin>/tw/tools/validate_artifacts.py" --workflow 8-stage --feature-dir "<任务目录>" --stage <阶段号>`，非零退出码即停止。产物合格后处理审查，核对候选仍与受审材料一致。
3. **更新状态**。由本线更新工具重读原任务并对比快照。并发冲突后重新读取并再做决定。试点仅使用 runtime_cli.py 的状态动作。

### Step 1 写产出物
按 `pack.yaml artifacts.<N>` 声明的文件名写入 `.claude/workflows/<feature>/`。
模板优先级：域包 `templates_dir` > 框架 `templates/_template/`。
产出文件末尾固定两节：`## Skill 回写记录`、`## 人工介入记录`。

### Step 2 审查门
按域包阶段指令给出的判据判定是否需要用户确认：

- **强制审查门的阶段**：1（用例清单）、3（断言清单）、4（用例大纲）——写完产出后**暂停**，等用户确认 OK 才进 Step 3
- **阶段 1 特殊门（三道）**：
  1. **前置确认门**：召回来源与范围确认发生在阶段指令**第 0 步**（召回之前），不在 Exit Gate——manual 暂停等确认后才开始召回
  2. **实质缺口门**：召回后 UNKNOWN/CONFLICT/资料缺失影响用例派生时暂停（第 4 步，条件触发）
  3. **用例审核门**：派生完用例清单后在 Exit Gate 暂停，用户逐条 keep/merge/delete/edit（第 6 步，强制）
  非 manual 模式：三道门均记 `review_needed=true`，按 profile 默认来源召回并派生；
  semi-auto 由 auto skill 在阶段 1 出口暂停点统一补确认与审核，full-auto 产出必须标注
  「⚠️ 召回范围未经用户确认」「⚠️ 用例清单未经用户审核」
- **阶段 3 审查门判据**（与 `tw/protocols/assertion-protocol.md` 对齐）：
  1. 覆盖是否全（按 `stage1_cases.json` 逐用例核对，每条用例至少一条断言）
  2. 路由是否合理（`route_provisional` 默认 true，阶段 4 可修订）
  3. 严重级别与执行强度是否恰当（A/B/C × hard/soft/negative）
  4. 等待策略是否声明（每条断言 `wait_condition` + `timeout_ms`）
  5. 有无过度断言（视觉断言排除、第三方系统细节排除）
  6. 关键业务结果是否多路由并举（任务书提交/安保检查单提交/状态流转 → UI+DB 双断言）
- 其他阶段：指令未声明审查门则直接推进
- 判定 `human_intervention`：用户修正/补充/否决过 → `true` + intervention_note；AI 独立完成 → `false`

**自动模式下的审查门行为**：

| 调用方 | mode | Step 2 审查门行为 |
|---|---|---|
| `/tw:workflow-next` | manual | 强制审查门阶段暂停，等待用户确认（现状） |
| `/tw:auto` | semi-auto | **不暂停**，记录 `review_needed=true`，继续 Step 3-5；暂停由 auto skill 在 Exit Gate 完成后统一处理 |
| `/tw:auto-full` | full-auto | **不暂停**，记录 `review_needed=true`，继续 Step 3-5；auto-full 全程无暂停 |
| `/tw:continue` | semi-auto / full-auto | 同 `/tw:auto` 或 `/tw:auto-full` |

实现方式：Exit Gate Step 2 读取 `state.json.mode`，若 `mode != manual` 则跳过暂停，仅记录审查需求。auto skill 负责在 Exit Gate 完成后检查 `review_needed` 并展示暂停 UI。

### Step 3 更新 state.json
```
stages.<key>.status = done
stages.<key>.completed_at = now
stages.<key>.human_intervention = true/false
保留已经 skipped 的阶段，按 state-protocol §3 重算 current_stage，全部完成时为 9。
仅当所指阶段为 pending 且能力可用时启动并写 started_at。
```
**阶段 5 失败路径**：所有模式都停止正常回归。产品或环境问题保留现场，阶段 5 保持 in_progress 等待诊断和复测。脚本修复 7 轮用尽时归档本次尝试并写入 `5_verify.status=failed`。full-auto 保持 `current_stage=5`。manual 和 semi-auto 在同一次写入中设置 `current_stage=4`、`4_case.status=in_progress`，更新阶段 4 开始时间并去掉旧完成时间。刷新看板后停止循环，提示 `/tw:ui-test-diagnosis`。零执行或全跳过记未验证，不能进入 6。

### Step 4 坑点三层路由回写（强制，无新增也要显式标注"本阶段无新增坑点"）

对每条坑点候选（域包指令结尾的「Exit Gate 输入」应带路由建议），按判定启发式落位：

```
Q1 换一个同技术栈的项目，它还会出现吗？
   否 → 【项目层】写入 .claude/project_profile.md 正文「项目坑点表」
   是 → Q2
Q2 换一个技术栈（如 iOS 换 Web），它还会出现吗？
   否 → 【域层】追加到项目内 `.claude/tw_feedback.md`（待提交队列，随项目 git 保存）
        格式：`| 日期 | 阶段 | 现象 | 根因 | 对策 | 适用平台 | 状态(待提交) |` + 来源 feature
        ⚠️ 不直接改 plugin 缓存里的 pack pitfalls.md（升级会丢失）；
        由 `/tw:feedback` 整理后提交维护者，合入域包发版全员共享。
        （维护者本机若存在框架源码仓库，可选"直接写入源码仓库"捷径）
   是 → Q3
Q3 它是业务语义/流程规则吗？
   是 → 【业务层】KB（按 profile.kb.writeback：
        auto=当场写入并在 stage8 汇总；manual=记入 stage8 待办；off=仅记录）
   否（纯工程常识）→ 不入库，仅记入当次阶段产出
```

统一行格式：
- 项目层/域层表格：`| 日期 | 阶段 | 现象 | 根因 | 对策 |`（域层多一列 `适用平台`）
- 每次回写同步记入产出文件的「Skill 回写记录」节

**Step 4 完成后即时反馈（强制）**：

若本阶段有域层坑点入队（写入了 tw_feedback.md），**必须**打印：

```
✓ 域层坑点已入队 .claude/tw_feedback.md（当前队列 N 条待提交）
```

其中 N 为读取 tw_feedback.md 后统计的 `状态=待提交` 行数。若 tw_feedback.md 不存在或无待提交条目，不打印（避免噪音）。

这条提示是协议强制的，不是建议。目的是让用户感知到 tw_feedback.md 的存在，建立反馈队列的心智模型。

**项目约定回填（profile 标了 `greenfield: true` 时强制；通常落在首个 feature 的阶段 8）**：

新项目接入时「项目约定」是空的（无存量样本可提炼），阶段 4 只能按**域包默认风格基线**
（playwright-python：`references/page_object_guide.md` §0）写代码，并把那 5 维在
`stage4_plan.md` 里标为「默认（§0）」。首个 feature 收尾时**必须**：

1. 把实际采用的 5 维约定（定位符风格 / 用例结构 / 命名规范 / fixture 约定 / 断言风格）
   回填进 profile「项目约定」，每条注明依据（本次产出的文件路径）
2. 把开发中发现的**存量现状与域包硬规则的冲突**写进「项目现状偏差」（不是「项目约定」——
   它不是要被沿用的风格，例如项目基类公开 `self.page`）
3. 摘掉 frontmatter 的 `greenfield: true`（删行或置 false）

不做这一步的后果：下一个 feature（很可能是另一个会话）无从知道上一个选了什么，会再选一套
→ 同项目风格分叉；而下次 `/tw:project-scan` 增量重扫执行"先计数再下结论"时，会把两种写法
都数进"主流"，从此没有真相源。`validate_workflow.py --profile <profile>` 会持续报
`[greenfield]` warning 直到回填完成——**处置方式是回填，不是删标记**。

### Step 5 刷新 dashboard.md + validate
- 把 feature 移到对应阶段桶，更新头部计数与统计表
- 运行 `python "<plugin>/tw/tools/validate_workflow.py" --workflows-dir "<项目>/.claude/workflows" --profile "<项目>/.claude/project_profile.md" --feature "<feature_name>"`（非 strict），有新 warning 当场处理
  （替换为插件及宿主绝对路径和本次任务名。校验失败立即停止）

## 3. 职责边界（硬约束）

- **域包文件（stages/*.md）禁止直接写 state.json / .current / dashboard.md**——状态推进只能由分发器在 Exit Gate 执行（约束 C3）
- 域包阶段指令以「Exit Gate 输入」小节收束：产出物清单、审查门结论建议、坑点候选（带路由标注）
- `/tw:new-feature` 只负责创建（建目录/state/.current/dashboard 首行），元命令（workflow-status/next/bypass）只负责调度——创建与调度分离

### §3.1 阶段能力门控

分发器先按项目与任务绑定选包，再核对 `pack.yaml.stages` 当前槽位、对应手册和附件。遇到 stub、路径越界、清单缺项或版本不兼容，报告域包名、阶段号与修复位置，不执行阶段指令或写入工作流状态。能力检查后才允许认领。主线手册和录制手册各按自己的清单选择。

## 3.5 bypass 建议（反模式警告）

`/tw:workflow-bypass` 是低频操作，以下阶段 bypass 需三思：

- **阶段 5（verify）**：**强烈不建议**。verify 是质量闸门，bypass 后本地验证缺失，可能污染 E2E 回归结果。
- **阶段 8（wiki-feedback）**：**不建议**。阶段 8 是知识反哺，bypass 会丢失本 feature 的业务知识回流机会。若本 feature 有踩坑或新认知，建议先跑 `/tw:wiki-feedback` 完成反哺再 bypass。

bypass 前请确认：本阶段确实无新产出 / 无踩坑 / 无待确认项。bypass 后 `tw_feedback.md` 队列不会被更新，域层坑点失去最后一次被识别的机会。

## 4. 自动运行模式下的 Exit Gate 行为

### 4.1 Exit Gate 五步流程基本不变，Step 2 有模式差异

Exit Gate 的五步流程（写产出物 → 审查门 → 更新 state → 坑点路由 → 刷新 dashboard）在所有 mode 下保持一致，**除了 Step 2 审查门**：

- `mode == manual`：Step 2 按现状暂停（强制审查门阶段等待用户确认）
- `mode ∈ {semi-auto, full-auto}`：Step 2 不暂停，仅记录审查需求；暂停由 auto skill 在 Exit Gate 完成后统一处理

详见 Step 2 章节的"自动模式下的审查门行为"表格。

### 4.2 推进方式由调用方决定

Exit Gate 完成后，工作流如何推进取决于调用方的 mode：

| 调用方 | mode | Exit Gate 后的行为 |
|---|---|---|
| `/tw:workflow-next` | manual | 停止，等待用户再次调用 |
| `/tw:auto` | semi-auto | 检查是否为暂停点（阶段 1/3/4/5），是则暂停等待用户确认，否则自动执行下一阶段 |
| `/tw:auto-full` | full-auto | 直接自动执行下一阶段，无暂停 |
| `/tw:continue` | semi-auto 或 full-auto | 从 current_stage 恢复，按对应 mode 逻辑继续推进 |

### §4.3 失败路径与恢复位置

以下为旧格式命令的提交规则。失败先保留测试、环境、代码版本和日志。试点用 `plan` 中保存的动作与修订号恢复，禁止向试点手写旧状态。

| 现场 | 模式 | 操作与停止位置 |
|---|---|---|
| 8 阶段 5，脚本修复 7 轮用尽 | manual / semi-auto | 记录失败并把指针指向 4，等待修复选择。重做前用 rework 重开开发 |
| 8 阶段 5，脚本修复 7 轮用尽 | full-auto | 保持 5，不回拨，停止推进并报告 |
| 录制 4，7 轮用尽 | manual / semi-auto | 失败证据归档后回到 3，增加一次开发返工 |
| 录制 4，7 轮用尽 | full-auto | 停在 4，不回拨，不增加返工计数 |
| 录制 5，结论「需修」 | 所有模式 | 审核动作已经完成。人工模式先裁决，全自动按录制协议回到 3，重跑开发、执行、审核 |
| 录制 5，审核链路本身失败 | 所有模式 | 保留审核失败，停在 5，不消耗返工次数 |

仅在实际重开录制开发时递增 `rework_round`。阶段 4 和 5 共用两轮额度。环境故障、产品缺陷、零执行和结果不明均须先核对，禁止用顺序推进掩盖。具体操作按两线各自的 state-protocol 和原子更新工具执行。旧任务已提前绕过的阶段按本协议 Step 3 处理。

### §4.4 两类暂停门不可混用

1. 阶段内审查在产物成为下一步依据之前执行。阶段 1 前置确认和 4a 计划审查须能恢复到原候选。阶段 4 已完成计划审查时，semi-auto 会停在已配置的实现出口复核点，记录阶段号和审查对象，禁止重复要求批准同一份计划。
2. 阶段完成后的暂停展示已提交结果。统一展示任务、阶段、产物摘要、未决项、可选动作、恢复命令。重新读盘后，先处理失败与回拨，再决定下一步。full-auto 仍受能力、证据和用户裁决条件约束。
3. 旧入口允许免审时，`[skip]` 跳的是审查门，记录人工说明，不写 `bypasses`。完整跳过阶段才由主线跳阶段命令写入对账记录。试点依据回执和待审摘要处理，跳阶段动作停止。

### 4.4.1 暂停点机制（semi-auto 模式）

`/tw:auto` 在阶段 1/3/4/5 的 Exit Gate 完成后暂停，展示审查 UI
（阶段 1 的暂停包含两部分：**第 0 步前置确认门的补确认** + **用例清单审核**——
召回与派生已按 profile 默认来源执行，用户 [edit] 修正范围后须重新召回/派生并更新产出）：

```
⏸️ 阶段 N 完成 - <阶段名>审查
━━━━━━━━━━━━━━━━━━━━━━━━━━
[该阶段产出摘要]
━━━━━━━━━━━━━━━━━━━━━━━━━━
选择:
  [Enter] 确认，继续下一阶段
  [edit]  输入修改意见，AI 调整后重新展示
  [skip]  仅对允许免审的门记录审查决定，不写 bypasses
  [exit]  退出，稍后手动继续（workflow 停留在当前阶段）
```

### 4.4.2 验证失败

半自动和全自动均执行 Step 3 的阶段 5 失败路径。失败不能选择跳过进入正常回归。修复后再从磁盘读取指针和阶段状态。

### 4.5 与现有命令的交互

- `/tw:workflow-next` 检测到 `mode != manual` 时，提示："当前 workflow 处于 <mode> 模式，请使用 `/tw:continue` 继续"
- `/tw:auto` / `/tw:auto-full` 检测到已有 workflow（current_stage > 1）时，提示："已存在活跃 workflow <feature>，请使用 `/tw:continue` 恢复"
- `/tw:continue` 读取 `state.json.mode`，按对应模式逻辑推进
