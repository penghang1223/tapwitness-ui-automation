---
name: workflow-bypass
description: >
  [TW 元命令] 跳过 8 阶段工作流中的一个或多个阶段并留审计记录：
  把 current_stage..target_stage-1 置 skipped，reason 记入 bypasses 数组，刷新 dashboard。
  触发：跳阶段 / bypass stage / 这个阶段不用做。
---

# /tw:workflow-bypass <target_stage> <reason> — 跳阶段（留痕）

> 显式 `--pilot <任务名>` 先按插件 `docs/runtime-pilot.md` 执行 `tw/runtime_cli.py route --entry workflow-bypass --workflow 8-stage --feature <任务名> --project-root <宿主绝对路径>`。按返回动作处理，报错即停，禁止进入下方旧流程或读写其指针。旧入口发现 `_tw` 即停止写入。 试点仅返回 stop，禁止绕过阶段。

## 参数

- `target_stage`（必填）：要跳到的目标阶段号（2-8）
- `reason`（必填）：跳过原因，长度 ≥ 5 字符

## 校验

- `target_stage` 必须 > `current_stage`（不允许回退；回退 = 改代码 + 重跑）
- `target_stage` ≤ 8。若阶段 5 已失败或存在未解除的验证阻塞，不允许绕过验证进入回归
- `reason` ≥ 5 字符（防随手填）

## 执行

1. 读 `.claude/workflows/.current` → state.json（状态机规则参见本 plugin
   `tw/protocols/state-protocol.md`，相对本 SKILL.md `../../tw/`）
2. `stages[current_stage..target_stage-1]` 全部置 `status: skipped`
   （各阶段 `human_intervention` 按实际决策填 true/false，**skipped 不允许留 null**）
3. `stages[target_stage]` 置 `in_progress`（started_at=now）
4. `current_stage = target_stage`
5. `bypasses` 数组追加（每个被跳过阶段一条）：
   ```json
   { "stage": <int>, "reason": "<reason>", "timestamp": "<ISO-8601>" }
   ```
6. **刷新 dashboard.md（强制）**：feature 移到目标阶段桶，更新头部与统计计数；
   运行 validate（本 plugin `python "<plugin>/tw/tools/validate_workflow.py" --workflows-dir "<项目>/.claude/workflows" --profile "<项目>/.claude/project_profile.md" --feature "<feature_name>"`，
   非 strict）确认无新增 warning

## 输出

```
⚠️ 已跳过阶段 <from>..<to-1>。原因：<reason>
当前阶段：<to>
bypass 已记录，/tw:workflow-status 可查看。
```

## 反模式

- ❌ bypass 整个工作流 → ✅ 只跳部分阶段
- ❌ bypass 阶段 5（verify）→ ✅ 强烈不建议，verify 是质量闸门
- ❌ bypass 阶段 8（wiki-feedback）→ ⚠️ **不建议**，阶段 8 是知识反哺，跳过会丢失本 feature 的业务知识回流机会。若本 feature 有踩坑或新认知，建议先跑 `/tw:wiki-feedback`。确认 bypass？
- ❌ reason 随便填 "12345" → ✅ 要能说明决策依据
