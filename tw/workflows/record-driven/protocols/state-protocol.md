# Record State Protocol — 录制状态机

## 1. schema（§5.5）
顶层必填：`feature` / `workflow`(恒为 "record-driven") / `created` / `mode` / `current_stage` / `stages` / `bypasses`。
阶段键：`1_capture` / `2_casegen` / `3_case` / `4_run` / `5_review`。

## 2. 枚举与自洽
`mode`: manual / semi-auto / full-auto；status: pending / in_progress / done / skipped / failed。
`current_stage` ∈ 1..6，等于第一个 status ∉ {done,skipped} 的阶段号；全终态为 6。
`failed` 只允许在 `4_run` / `5_review`。`4_run=failed` 停在 4（自洽），不参与回拨。
`5_review=done` 且已回拨时，current_stage 由 `3_case.status=in_progress` 决定为 3。

## 3. 回拨与 rework_round
`rework_round` 写在 `3_case` 上，语义严格是「回拨进入阶段 3 的次数」。首次回拨时才写入，模板不含。
阶段 4 七轮用尽：manual/semi-auto 回拨 3 且 rework_round += 1；full-auto 停 4、不加一。
阶段 5 结论「需修」：三种 mode 都回拨 3、rework_round += 1，>2 停止。
阶段 5 审核动作本身失败：置 `5_review=failed`、current_stage 停 5、不回拨、rework_round 不变。

## 4. 审查门三值模型
与 L0 §4.3 一致：批准 false/false；edit/skip/accept true/false+note；exit 保留退出前的 human_intervention 与 review_needed=true；full-auto false/true。已完成阶段在 semi-auto 审查门退出时保持 false/true。
`[skip]` / `[accept]` 不写 bypasses。

## 5. bypasses
与 L0 一致：只记阶段级 skipped，reason ≥5，双向对账。

## 6. 已迁移的状态操作

录制工作流使用自己的 `tw/workflows/record-driven/tools/update_record_state.py`，不调用 8 阶段状态入口。`record-auto` 的出口审查结果使用此入口：审查前执行 `python3 "<插件根>/tw/workflows/record-driven/tools/update_record_state.py" --feature-dir "<录制功能目录>" snapshot` 保存 SHA-256；审查结束后执行 `review --expected <摘要> --stage <本轮实际阶段号> --value <approve|edit|skip|accept|exit>`，`edit`、`skip`、`accept` 必须附 `--note "<说明>"`。

普通 Gate Check 分支 c 在能力门控通过后，使用同一入口的 `snapshot` 与 `enter --expected <摘要> --stage <阶段号>` 进入；分支 d 不重复进入。录制门禁中 `3_case=done` 的特殊历史回拨分支仍使用原协议，尚未迁移。

路径和人工说明必须作为独立参数传递，不得把用户输入直接拼入由 shell 解释的命令；经过 shell 时按当前 shell 的规则完整转义。非零退出码即停止并重新读取，不使用旧摘要自动重试。`.record_state.json.lock` 遗留时先核实 `owner.json`、主机及进程，再人工处理。状态与看板不是同一事务；状态提交后看板刷新失败，应核对状态并恢复看板，不能重复写入。

入口也支持 `mode --expected <摘要> --value <manual|semi-auto|full-auto>`；特殊历史回拨分支、初始化及其他未迁移写入仍使用既有协议，因此现阶段不能声称整条工作流都具备并发互斥。

完成使用 `complete --expected <摘要> --stage <阶段号> --pack-dir <激活域包目录> --value <none|approve|edit|skip|accept|deferred>`；修改、跳过审查和接受须附说明。阶段 2、5 必须有审查结论；手动模式不得延后强制审查。工具检查阶段产物和阶段 2 的结构化用例，全自动模式会拒绝依据降级的用例。

阶段 4 七轮用尽和阶段 5 审核动作失败使用 `fail --expected <摘要> --stage <4或5>`；阶段 5 的需修结论使用 `rework --expected <摘要> --stage 5 --pack-dir <域包目录> --note <需修说明> --value <human|auto>`。用户选择 fix 时为 human，自动审核触发为 auto；回拨超过上限时停止。需修回拨保留审核已完成的历史状态并标记 `_tw_rework_pending=true`；阶段 4 重新通过时清除标记并重新进入阶段 5，避免跳过复审。

历史返工状态若阶段 3 进行中、阶段 5 已完成且缺少该标记，完成阶段 3 时会停止；核验原状态和报告并保留副本后，可显式执行 `adopt-rework --expected <摘要> --stage 3`，随后重跑阶段 4 和阶段 5。不得对未核验的状态批量执行迁移。
