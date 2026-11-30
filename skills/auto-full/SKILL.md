---
name: auto-full
description: >
  全自动模式推进，无暂停；失败即停不假装成功。触发：auto-full、全自动。
---

# /tw:auto-full — 全自动推进

## 职责
把 `state.mode` 置 `full-auto`，不暂停地推进全部阶段。

## 步骤
1. 按 `tw/protocols/state-protocol.md §8` 读取摘要并将 mode 置为 full-auto，成功后循环调用各阶段命令；更新失败即停止。
2. Exit Gate Step 2 记 `review_needed=true`、`human_intervention=false`，无人审查。
3. **阶段 5 七轮用尽**：按 `tw/protocols/gate-protocol.md §4.3` 记录失败，停在阶段 5 并报告。
4. 任何校验器 ERROR 即停止报告。
5. 结束刷新 dashboard。
