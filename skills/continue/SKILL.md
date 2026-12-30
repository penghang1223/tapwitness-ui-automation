---
name: continue
description: >
  [TW 自动运行] 从暂停点继续执行工作流：读取当前 workflow 的 mode 和 current_stage，
  按原模式（semi-auto 或 full-auto）继续推进到完成。触发：继续工作流 / resume / 从暂停点继续。
---

# /tw:continue — 从暂停点继续工作流

> 显式 `--pilot <任务名>` 先按插件 `docs/runtime-pilot.md` 执行 `tw/runtime_cli.py route --entry continue --workflow 8-stage --feature <任务名> --project-root <宿主绝对路径>`。按返回动作处理，报错即停，禁止进入下方旧流程或读写其指针。旧入口发现 `_tw` 即停止写入。

full-auto 恢复时保留未决复核记录和失败证据。semi-auto 恢复时先展示未决审查。若用户只在已完成阶段退出且未修改内容，human_intervention 应保持 false。

## 何时用

- ✅ `/tw:auto` 在暂停点选了 [exit]，想继续执行
- ✅ `/tw:auto-full` 异常中断后恢复
- ✅ 会话断开后重新进入，想继续之前的 workflow
- ❌ 全新 feature → `/tw:auto` 或 `/tw:auto-full`
- ❌ 手动模式（mode=manual）→ 用 `/tw:workflow-next`

## 参数

无参数。从 `.claude/workflows/.current` 读取当前活跃 workflow。

## 执行步骤

### Step 1 读取当前 workflow

```
1. 读 .claude/workflows/.current → 得到 feature_name
   - 不存在：停止，提示"无活跃 workflow。请用 /tw:auto <name> 开始"
2. 读 .claude/workflows/<feature_name>/state.json
3. 检查 mode 字段：
   - mode == "manual"：停止，提示"当前 workflow 为手动模式，请用 /tw:workflow-next 推进"
   - mode ∈ {"semi-auto", "full-auto"}：继续
4. 检查 current_stage：
   - current_stage == 9：停止，提示"workflow 已完成"
   - current_stage ∈ 1..8：继续
```

### Step 2 恢复推进循环

从 `current_stage` 开始，按 `mode` 逻辑推进到阶段 8：

```
start_stage = state.json.current_stage
mode = state.json.mode  # semi-auto 或 full-auto

每轮重读 current_stage，到 9 时完成：
    1. 先核对历史未决审批，半自动任务缺决定时先展示原审查内容
    2. 通过对应分发器执行当前阶段与 Exit Gate
    3. 失败、回拨或未推进时停止并展示原因
    4. 检查是否为暂停点（仅 semi-auto 模式）：
       - mode == semi-auto 且 stage_num in [1, 3, 4, 5]：
         → 暂停，展示审查 UI（同 /tw:auto Step 5）
       - 其他情况：
         → 自动继续下一阶段
```

### Step 3 暂停点审查 UI（仅 semi-auto，阶段 1/3/4/5）

与 `/tw:auto` Step 5 完全相同。暂停时展示：

```
⏸️ 阶段 <N> 完成 - <阶段名>审查
━━━━━━━━━━━━━━━━━━━━━━━━━━
[该阶段产出摘要]
━━━━━━━━━━━━━━━━━━━━━━━━━━
选择:
  [Enter] 确认，继续下一阶段
  [edit]  输入修改意见
  [skip]  跳过此门（仅允许免审时记录决定，不写 bypasses）
  [exit]  退出，稍后再次 /tw:continue
```

### Step 4 完成

所有阶段推进完毕后输出：

```
✅ 工作流 <feature_name> 已完成（<mode> 模式，从阶段 <start_stage> 恢复）。
查看进度：/tw:workflow-status
```

## 与 /tw:workflow-next 的区别

| 维度 | `/tw:workflow-next` | `/tw:continue` |
|---|---|---|
| 适用 mode | manual | semi-auto / full-auto |
| 推进方式 | 单步（每次一个阶段） | 循环（自动推进到完成或下一个暂停点） |
| 暂停点 | 每阶段都停 | 仅 semi-auto 的阶段 1/3/4/5 |
| 参数 | 可指定阶段命令 | 无参数（自动识别） |

## 反模式

- ❌ 手动模式用 `/tw:continue` → ✅ 用 `/tw:workflow-next`
- ❌ 无活跃 workflow 用 `/tw:continue` → ✅ 用 `/tw:auto` 或 `/tw:auto-full`
- ❌ 已完成 workflow 用 `/tw:continue` → ✅ 用 `/tw:new-feature` 开新 workflow
- ❌ 频繁在暂停点选 [exit] 再用 `/tw:continue` → ✅ 暂停点直接选 [Enter] 继续

## 会话恢复场景

典型用法：

```
# 会话 1
/tw:auto my_feature
# ... 执行到阶段 3，暂停
[用户选 exit]

# 会话 2（新会话或恢复后）
/tw:continue
# ... 从阶段 3 暂停点继续
```

`/tw:continue` 通过 `.current` 指针和 `state.json` 恢复上下文，无需用户手动指定从哪开始。
