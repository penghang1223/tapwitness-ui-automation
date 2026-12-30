---
name: auto
description: >
  [TW 自动运行] 半自动模式执行完整 8 阶段工作流：初始化 feature 后自动推进所有阶段，
  在阶段 1（召回来源与范围补确认）、3（断言设计）、4（用例开发）、5（本地验证）出口暂停等待用户确认，
  其他阶段全自动。一句话完成开发，带关键质量门审查。触发：自动开发 / auto feature / 半自动跑完。
---

# /tw:auto <feature_name> — 半自动模式执行工作流

> 显式 `--pilot <任务名>` 先按插件 `docs/runtime-pilot.md` 执行 `tw/runtime_cli.py route --entry auto --workflow 8-stage --feature <任务名> --project-root <宿主绝对路径>`。按返回动作处理，报错即停，禁止进入下方旧流程或读写其指针。旧入口发现 `_tw` 即停止写入。

在调用分发器之前记录本轮进入的阶段号 N，返回后按 N 查验实际产物、审查与状态。不得以返回后的指针倒推已经完成的步骤。

仅在已完成阶段退出，且未发生编辑、免审或人工放行时，human_intervention 应保持 false。原有介入依据继续保留。

## 何时用

- ✅ 想一句话跑完整个 feature，但在关键质量门（召回范围/断言/用例/验证）保留审查
- ✅ 日常 feature 开发（80% 场景）
- ❌ 想完全手动控制每个阶段 → `/tw:new-feature` + `/tw:workflow-next`
- ❌ 想全自动无暂停 → `/tw:auto-full`
- ❌ 恢复已暂停的 workflow → `/tw:continue`

## 参数

- `feature_name`（必填）：snake_case 英文小写（如 `low_visibility_report`）
- `module_name`（可选）：业务模块名，传给阶段 1

## 执行模式

**mode = semi-auto**：自动推进所有阶段，在阶段 1/3/4/5 出口暂停等待用户确认。

## 执行步骤

### Step 0 解析项目与任务归属

使用工具虚拟环境，插件及项目路径均传绝对路径。创建前执行 `python -I "<plugin>/tw/runtime_cli.py" resolve --project-root "<项目>" --workflow 8-stage --feature "<feature_name>"`。同名任务已存在时加 `--legacy` 读取其绑定。多个候选时请用户选择，按需追加 `--subsystem <名称> --platform <端>`。解析失败立即停止，禁止回退到默认包。新建时将返回的 `binding` 中非空的 `subsystem` 和 `platform` 写入状态顶层，`pack` 也填到顶层供后续核对。按 `sources.pack` 相对项目 `.claude/` 读取选中的配置。

### Step 1 检查 feature 是否已存在
读 `.claude/workflows/<feature_name>/state.json`：
- 存在 + `current_stage < 9`：提示"已存在活跃 workflow，请用 `/tw:continue` 恢复" → **停止**
- 存在 + `current_stage == 9`：提示已完成，新 feature 用新名字 → **停止**
- 不存在：继续

### Step 2 创建目录与 state.json（mode = semi-auto）
```
mkdir .claude/workflows/<feature_name>
```
从模板复制 `tw/templates/_template/state.json`，替换占位符，**设置 `mode: "semi-auto"`**。

采用 Step 0 确认的任务归属，勿重复选择。

### Step 3 设置 .current 指针 + 刷新 dashboard
同 `/tw:new-feature` Step 3-4。

### Step 4 自动推进循环

进入主循环，从阶段 1 推进到阶段 8：

```
每轮从磁盘读取 current_stage，到 9 时完成：
    1. 调用当前阶段分发器，按所选域包加载手册及附件
    2. 执行 Exit Gate，失败、回拨或未推进时停止并展示原因
    3. 检查是否为暂停点（stage_num in [1, 3, 4, 5]）：
       - 是 → 暂停，展示审查 UI（见 Step 5），等待用户输入
       - 否 → 自动继续下一阶段
```

### Step 5 暂停点审查 UI（阶段 1/3/4/5）

当 `stage_num in [1, 3, 4, 5]` 时，Exit Gate 完成后暂停，展示：

```
⏸️ 阶段 <N> 完成 - <阶段名>审查
━━━━━━━━━━━━━━━━━━━━━━━━━━
[该阶段产出摘要]
  - 阶段 1: 展示 stage1_business.md 的「召回来源与范围」+「召回完整性清单」
    + stage1_cases.md 的用例清单（编号/类别/依据/证据级别/AI 建议）
    （前置确认门与用例审核门的补确认——召回/派生已按 profile 默认来源执行；
    用户 [edit] 修正范围 → 重新召回/派生后重新展示；用例逐条 [keep]/[merge]/[delete]）
  - 阶段 3: 展示 stage3_assertions.md 的断言表格
  - 阶段 4: 展示 stage4_plan.md 的用例大纲 + stage4_files.md 的文件列表
  - 阶段 5: 展示 stage5_verify.log 的测试结果（pass/fail + 详情）
━━━━━━━━━━━━━━━━━━━━━━━━━━
选择:
  [Enter] 确认，继续下一阶段
  [edit]  输入修改意见（如"断言 3 应改为验证 X"），AI 调整后重新展示
  [skip]  跳过此门（仅允许免审时记录决定，不写 bypasses）
  [exit]  退出，workflow 停留在当前阶段，稍后用 `/tw:continue` 恢复
```

**阶段 5 失败时**，按门禁协议的失败路径停止，保留现场并诊断，修复后重新验证。禁止跳过失败进入正常回归。

### Step 6 完成

所有阶段推进完毕（current_stage == 9）后输出：

```
✅ 工作流 <feature_name> 已完成（半自动模式）。
8 阶段全部执行完毕，产出物位于 .claude/workflows/<feature_name>/。
查看进度：/tw:workflow-status
```

## 反模式

- ❌ 在 semi-auto 模式下想完全无暂停 → ✅ 用 `/tw:auto-full`
- ❌ 已有 workflow 还用 `/tw:auto` → ✅ 用 `/tw:continue`
- ❌ 暂停时选 [skip] 跳过所有审查门 → ✅ 审查门存在是为了质量，谨慎跳过
- ❌ 暂停时选 [exit] 后忘记恢复 → ✅ 用 `/tw:continue` 或 `/tw:workflow-status` 查看状态

## 与手动模式的对比

| 维度 | `/tw:new-feature` + `/tw:workflow-next` | `/tw:auto` |
|---|---|---|
| 命令数 | 9+（每个阶段手动调） | 1（+ 暂停时交互） |
| 暂停点 | 每阶段都停 | 仅阶段 1/3/4/5 |
| 适用场景 | 学习期 / 复杂 feature | 日常 feature（推荐） |
| 质量门 | 用户手动控制 | 框架强制暂停审查 |
