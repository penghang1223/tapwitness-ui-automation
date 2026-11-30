---
name: record-auto
description: >
  录制工作流半自动/全自动推进。触发：record auto、录制自动。
---

# /tw:record-auto — 录制自动推进

## 职责
`--single`/默认 semi-auto（暂停点：1e / 2 / 3a / 5）；`--full` full-auto。

## 步骤
1. 读 record_state.mode；循环驱动 record-capture → casegen → dev → run → review。
2. **阶段内部子步骤门（1e / 3a）由阶段指令展示 UI**；semi-auto 本 skill 在循环里不跳过这两点，等用户输入；full-auto 不暂停、记 review_needed=true。
3. Exit Gate 级审查门（阶段 2 / 5）：每轮在调用阶段前记录阶段号 N；阶段成功返回后，非 manual 已记 review_needed=true，semi-auto 按 `tw/workflows/record-driven/protocols/state-protocol.md §6` 在审查前保存摘要、对阶段 N 展示审查门；批准、修改、跳过审查、接受和退出用 `review` 提交。阶段 5 的 `[fix]` 按 §6 的 `rework` 回拨，不映射为审核放行。更新失败即停止，不覆盖并发修改。退出时保留现有 human_intervention 与 review_needed=true；下次 semi-auto 恢复先处理已完成但未审查的门。full-auto 保留未审查标记并继续或按安全阀停止。

## `--full` 3 类必须停 + 2 类确定性处理
1. 阶段 2 `evidence.degraded==true` → 停止报告。
2. 阶段 4 归因为环境/真实 bug → 立即停止，不改脚本绕过。
3. 任一校验器（本次 Exit Gate Step 5 的录制校验器，非 strict）报 ERROR → 停止；WARNING 不触发。
4. 阶段 4 七轮用尽 → 按录制状态协议 §6 调用 `fail`，停在 4、不回拨、rework_round 不变，停止。
5. 阶段 5 结论「需修」→ 按录制状态协议 §6 调用 `rework --value auto` 回拨 3，`rework_round += 1`，受 >2 约束；超限停止报告。
> `rework_round > 2` 是第 5 行的上限子约束，不是独立安全阀。

## 停止格式
```
⛔ 全自动推进已停止：<原因>
已完成阶段：<列表>
待人工决策：<问题 + 文件:行>
继续方式：修复后调 /tw:record-<stage> 或 /tw:record-auto <feature>
```
> 「停」= 终止推进并报告，不是暂停等输入。
