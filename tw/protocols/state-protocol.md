# State Protocol — 8 阶段状态机唯一规范

> 本文件是 8 阶段 `state.json` 的唯一真相源。域包与分发器只引用本文件，不复述条款。

## 1. 字段（schema §5.4）
顶层必填：`feature` / `created` / `mode` / `current_stage` / `stages` / `bypasses`。
可选顶层：`subsystem` / `platform` / `_schema_notes`。
阶段键固定八个：`1_business` / `2_data` / `3_assertion` / `4_case` / `5_verify` / `6_e2e` / `7_report` / `8_kb_feedback`。
阶段条目：`status` / `human_intervention` / `intervention_note`；进行中另有 `started_at`，完成另有 `completed_at`。

## 2. 枚举
- `mode`: `manual | semi-auto | full-auto`
- `status`: `pending | in_progress | done | skipped | failed`
- `human_intervention`: 布尔三态 `true | false | null`，**禁止字符串**。

## 3. 自洽规则
`current_stage` ∈ 1..9，等于第一个 status ∉ {done, skipped} 的阶段号；全部终态为 9。
阶段 5 失败时按 mode 处理，见 `gate-protocol.md §4.3`。前 3 个阶段均已完成或跳过时，manual / semi-auto 回拨至 4；存在更早的未完成阶段时仍以该阶段为准。full-auto 按首个未完成阶段计算，正常失败时停在 5。
`failed` 只允许出现在 `5_verify`。
`done` / `skipped` 的 `human_intervention` 不得为 null；`true` 时必须写 `intervention_note`。
`review_needed` 为可选阶段级布尔字段，非 manual 模式下「审查门尚未被人工审查」时置 true（§4.3 三值模型）。

## 4. 审查门三值模型
| 动作 | human_intervention | review_needed |
|---|---|---|
| [Enter] 批准 | false | false |
| [edit]/[skip]/[accept] | true + note | false |
| [exit] | 保持退出前的值 | true |
| full-auto 未展示 | false | true |

退出前阶段尚未完成时，human_intervention 保持 null；semi-auto 在 Exit Gate 完成后的审查门退出时，已完成阶段保持 false。semi-auto 恢复时先处理已完成但未审查的门；full-auto 保留标记并继续，不因此暂停。

## 5. bypasses
`bypasses[]`: `{stage:int, reason:str(≥5), timestamp:ISO-8601}`，与 `skipped` 双向对账。
只记阶段级跳过；审查门的 [skip] 不写这里。

## 6. 状态写入者
只有 Exit Gate 能推进状态；域包阶段指令禁止写 `state.json` / `.current` / `dashboard.md`。
例外：`workflow-bypass` 按本协议改。

## 7. dashboard 格式
头部：`**X / N 完成** | **Y 进行中** | **Z 未启动**`。
分桶：🟢 已完成（current_stage==9 或全终态）/ 🟡 进行中（按阶段倒序）/ 🔴 未启动（全 pending）。
`_template` 不计入功能数、不登记。

## 8. 已迁移的状态操作

阶段进入、模式切换、`auto` 的出口审查结果与 `workflow-bypass` 使用独立入口 `tw/tools/update_state.py`。先在实际功能目录上运行 `python3 "<插件根>/tw/tools/update_state.py" --feature-dir "<功能目录>" snapshot`，保留输出的 SHA-256；取得用户审查决定或跳过原因前先保存摘要。再使用同一路径执行：

- 进入：`enter --expected <摘要> --stage <实际阶段号>`；仅用于 Gate Check 分支 c，能力门控通过之后执行。分支 d 是恢复执行，不重复写入。
- 完成：`complete --expected <摘要> --stage <阶段号> --pack-dir <激活域包目录> --value <结论>`；结论为 `approve`、`edit`、`skip`、`deferred` 或 `none`。`edit`、`skip` 须附说明；强制审查阶段不能用 `none`，手动模式不能用 `deferred`。工具检查域包声明及该阶段产物，并对阶段 1、3 执行结构化校验。
- 失败：阶段 5 七轮用尽后使用 `fail --expected <摘要> --stage 5`，按 mode 保持失败或回拨。
- 阶段 5 失败后用户选择修复：`rework --expected <摘要> --stage 4`，仅允许回到阶段 4；重新完成阶段 4 后按门禁协议 §2 的特殊分支重试阶段 5。
- 模式：`mode --expected <摘要> --value <manual|semi-auto|full-auto>`。
- 审查：`review --expected <摘要> --stage <实际阶段号> --value <approve|edit|skip|accept|exit>`；`edit`、`skip`、`accept` 另传 `--note "<说明>"`。`approve` 对应 Enter。
- 跳过：`bypass --expected <摘要> --stage <实际跳过阶段号> --note "<至少五字原因>"`。命令行 `workflow-bypass` 的实际跳过阶段是 target_stage 减一。

路径和人工说明必须作为独立参数传递；不得把用户输入直接拼入由 shell 解释的命令。需要经过 shell 时，先按当前 shell 的规则完整转义参数。

非零退出码立即停止，不用旧摘要自动重试；重新读取状态后重新判断。锁文件目录 `.state.json.lock` 遗留时，先核实 `owner.json`、主机和进程再人工处理，不按年龄自动清除。更新入口只原子替换状态文件，不更新看板或 `.current`；状态提交后刷新看板失败，应先核验状态再恢复看板，不重复执行状态操作。

此入口只覆盖上述已迁移操作；初始化、部分审查和其他回拨仍按既有协议执行，故尚不对所有写入路径承诺并发互斥。不得以此绕过 Exit Gate 或能力门控。
