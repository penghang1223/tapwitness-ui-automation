---
name: workflow-bypass
description: >
  按 target_stage-1 语义跳过一个阶段并写 bypasses。触发：跳过阶段、bypass。
---

# /tw:workflow-bypass — 跳过阶段并留痕

## 职责
阶段级跳过（与审查门 [skip] 无关）。语义：`workflow-bypass 3 "reason"` 跳过的是**阶段 2**（target_stage-1）。

## 步骤
1. 解析 target_stage 与 reason（≥5 字符）。
2. 定位被跳阶段 `target_stage-1`；按 `tw/protocols/state-protocol.md §8` 读取摘要并使用 `bypass` 操作传入实际跳过阶段和原因。
3. 更新失败即停止；成功后刷新 dashboard，不重复提交已完成的状态操作。
4. 运行校验器确认 bypasses ↔ skipped 双向对账通过。
