# Record Workflow State Protocol（录制工作流状态机协议 v1.0）

> 本协议只服务**录制驱动工作流**，与 8 阶段工作流的 `tw/protocols/state-protocol.md` **平行独立**。
> 两份协议共享设计语言（status 枚举、human_intervention 三态、自洽规则），但**不共享文件、不互相引用**。
> 改这里不会影响 8 阶段工作流，反之亦然。

## 1. 状态存储位置

```
.claude/record-workflows/                 ← 独立目录树（8 阶段的是 .claude/workflows）
├── .current                              ← 当前活跃 feature 指针
├── dashboard.md                          ← 进度看板
└── <feature>/
    ├── record_state.json                 ← 状态文件（8 阶段的是 state.json）
    ├── stage1_record.md
    ├── stage2_cases.md / .json
    ├── stage3_plan.md / stage3_files.md
    ├── stage4_run.log
    ├── stage5_review.md
    └── recorded/                         ← 录制产物（codegen 生成的 .py 与 storage_state）
```

**为什么独立目录树**：8 阶段工作流的校验器 `tw/tools/validate_workflow.py` 扫描
`.claude/workflows/*/state.json`（发现逻辑见其 `main()`）。独立目录树 + 独立文件名
使两条工作流在文件系统层面零接触——8 阶段工具链永远看不到这里，反之亦然。

## 2. record_state.json schema

```json
{
  "feature": "<feature_name>",
  "workflow": "record-driven",
  "created": "<ISO-8601>",
  "mode": "manual",
  "current_stage": 1,
  "stages": {
    "1_capture": { "status": "in_progress", "started_at": "<ISO-8601>", "human_intervention": null, "intervention_note": null },
    "2_casegen": { "status": "pending", "human_intervention": null, "intervention_note": null },
    "3_case":    { "status": "pending", "human_intervention": null, "intervention_note": null },
    "4_run":     { "status": "pending", "human_intervention": null, "intervention_note": null },
    "5_review":  { "status": "pending", "human_intervention": null, "intervention_note": null }
  },
  "bypasses": []
}
```

### 字段规则

| 字段 | 规则 |
|---|---|
| `feature` | 必须与所在目录名一致 |
| `workflow` | 恒为 `"record-driven"`（用于工具识别，防止与 8 阶段的 state.json 混淆） |
| `created` | 合法 ISO-8601 |
| `mode` | 枚举：`manual` / `semi-auto` / `full-auto` |
| `current_stage` | 整数 **1..6**；**6 = 全部完成** |
| `stages` | 必须含全部 5 个键（缺任一即 error） |
| `bypasses` | 数组，元素 `{stage: int, reason: str(≥5 字符), timestamp: ISO-8601}`。**只记阶段级跳过**（与 `status: skipped` 一一对账，见自洽规则 5）；审查门的跳过/放行**不写入**——记在阶段条目上（`human_intervention` + `intervention_note` 或 `review_needed`），见 gate-protocol §4/§5.3 |

### 阶段条目字段

| 字段 | 规则 |
|---|---|
| `status` | 枚举：`pending` / `in_progress` / `done` / `skipped` / `failed` |
| `human_intervention` | 三态：`true`（用户介入，须配 `intervention_note`）/ `false`（AI 独立）/ `null`（未执行）。**禁止字符串值** |
| `intervention_note` | `human_intervention == true` 时必填 |
| `review_needed` | 可选 bool：非 manual 模式下审查门被跳过时置 `true`（供 record-auto 展示暂停 UI / 审计；**不写 `bypasses`**） |
| `started_at` | `status == in_progress` 时必填（ISO-8601） |
| `completed_at` | `status` 变为 done 时写入（ISO-8601） |

### 自洽规则

1. `current_stage` == 第一个非 `done`/`skipped` 阶段的编号
2. `done` / `skipped` 阶段的 `human_intervention` 不得为 `null`
3. `pending` 阶段的 `human_intervention` 必须为 `null`
4. `status == failed` **只允许**出现在 `4_run` 与 `5_review`（其余阶段出现 failed 视为异常）
5. `bypasses` 数组中的每个 `stage` 必须对应一个 `status == skipped` 的阶段，反之亦然

### 回拨规则（与 8 阶段的失败回拨设计语言同构）

| 触发 | 动作 |
|---|---|
| **阶段 4 七轮探查-修复用尽仍失败**（manual / semi-auto；full-auto 停止不回拨，见 gate-protocol §5.4） | `4_run.status = failed`，`current_stage = 3`，`3_case.status = in_progress`，`3_case.rework_round += 1` |
| **阶段 5 审核结论为「需修」**（存在阻塞项） | `5_review.status = done`（本次审核已完成），`current_stage = 3`，`3_case.status = in_progress`，`3_case.rework_round += 1`——重走 3→4→5 整轮 |

回拨轮次计数记在阶段条目上（可选字段 `rework_round`，整数，默认 0）：
- **语义**：回拨进入阶段 3 的次数——阶段 5「需修」与阶段 4 失败**共用同一计数**；
  阶段 4 内部的「7 轮探查-修复循环」不写该字段，用尽触发回拨时才 +1
- **上限**：`rework_round > 2` → 停止推进，报警提示人工介入（与校验器 `REWORK_CAP = 2` 一致）

**`failed` 是历史状态**：回拨后保留在阶段条目上（供证据追溯），**无需手动清理**——
重新推进到该阶段时，Exit Gate Step 3 会把它的 `status` 覆盖为 `in_progress`。
它不参与 `current_stage` 判断（自洽规则 1 从阶段 1 顺序扫首个非 done/skipped，命中的是回拨目标阶段）。

## 3. .current 指针

- 位置：`.claude/record-workflows/.current`
- 内容：当前活跃 feature 名（单行，无多余空白）
- 写入时机：`/tw:record-feature` 创建时；`/tw:record-status` 切换活跃 feature 时
- 消费方：所有 `record-*` 阶段命令的 Gate Check

**与 8 阶段 `.current` 完全独立**——`.claude/workflows/.current` 与
`.claude/record-workflows/.current` 是两个不同的文件，互不干扰。

## 4. dashboard.md

位置：`.claude/record-workflows/dashboard.md`

头部固定统计行（与 8 阶段看板同格式）：

```
**X / N 完成** | **Y 进行中** | **Z 未启动**
```

下方按阶段分桶列出 feature。分类规则：
- `current_stage == 6` → 完成
- 全部阶段 `done`/`skipped` → 完成
- 全部阶段 `pending` → 未启动
- 其余 → 进行中

## 5. 状态推进的职责边界（硬约束，同 C3）

- **域包阶段指令文件（`stages/*.md`）禁止直接写 `record_state.json` / `.current` / `dashboard.md`**
- 状态推进**只能**由 `record-*` 分发器在 Exit Gate 执行
- 域包阶段指令以「Exit Gate 输入」小节收束：产出物清单、审查门结论建议、坑点候选（带路由标注）

## 6. 校验

`tw/workflows/record-driven/tools/validate_record_workflow.py` 实现本协议的全部规则。

```bash
# 校验工作流自身的定义完整性（5 槽位/产出物/文件存在性）
python tw/workflows/record-driven/tools/validate_record_workflow.py --check-workflow

# 校验某个项目的全部录制工作流 feature
python tw/workflows/record-driven/tools/validate_record_workflow.py \
  --workflows-dir <项目>/.claude/record-workflows
```

该脚本**不 import 也不修改** 8 阶段的 `validate_workflow.py`。
