---
name: record-auto
description: >
  [TW 录制自动运行] 半自动/全自动执行录制驱动工作流：初始化或恢复 feature 后自动推进 5 个阶段，
  默认在阶段 1e（操作序列核对）、阶段 2（生成用例）、阶段 3a（plan）、阶段 5（代码审核）出口暂停等待用户确认。
  触发：自动录制 / 录制工作流自动推进 / record auto / 录制跑完全流程。
---

# /tw:record-auto <feature_name> — 自动推进录制驱动工作流

> 显式 `--pilot <任务名>` 先按插件 `docs/runtime-pilot.md` 执行 `tw/runtime_cli.py route --entry record-auto --workflow record-driven --feature <任务名> --project-root <宿主绝对路径>`。按返回动作处理，报错即停，禁止进入下方旧流程或读写其指针。旧入口发现 `_tw` 即停止写入。 显式 --full 和 --single 原样传递，恢复沿用已保存的模式。

> 对应 8 阶段工作流的 `/tw:auto`（半自动）与 `/tw:auto-full`（全自动）。
> 阶段清单见本 plugin `tw/workflows/record-driven/workflow.yaml`；门禁见
> `tw/workflows/record-driven/protocols/gate-protocol.md`。

每轮进入前记录阶段号 N，回拨后重新读盘。按录制协议 §5.4 执行，3 类必须停的场景遇到任一项就终止推进并报告。停止格式包括阻塞位置、证据、人工动作和恢复入口。新一轮会导致 `rework_round > 2` 时先停，禁止继续写代码。

## 何时用

- ✅ 想一句话跑完整个录制 feature，但在用例清单与审核结论上保留审查
- ✅ 录制工作流的日常用法（推荐）
- ❌ 想逐阶段手动控制 → `/tw:record-feature` + 逐个阶段命令
- ❌ 环境不稳定 / 流程还没跑通 → 先手动跑到阶段 1 确认录制正常
- ❌ 8 阶段工作流的自动推进 → `/tw:auto`（半自动）或 `/tw:auto-full`（全自动）
- ❌ 只想单独录一段生成代码骨架 → `/tw:record`

## 参数

- `feature_name`（必填）：snake_case 英文小写（如 `cargo_rule_record`）
- `module_name`（可选）：业务模块名，供阶段 2 收集 KB 依据时定位模块
- `--single`（可选）：透传给阶段 2——只输出录制的这一条用例，不派生用例集
  （阶段 3-5 照常走）。自动模式未传时阶段 2 默认 full，**不询问**
- `--full`（可选）：全自动模式，无暂停点（见 Step 4 的安全阀）

## 执行步骤

### Step 0 解析项目与任务归属

使用工具虚拟环境，插件及项目路径均传绝对路径。创建前执行 `python -I "<plugin>/tw/runtime_cli.py" resolve --project-root "<项目>" --workflow record-driven --feature "<feature_name>"`。同名任务已存在时加 `--legacy` 读取其绑定。多个候选时请用户选择，按需追加 `--subsystem <名称> --platform <端>`。解析失败立即停止，禁止回退到默认包。新建时将返回的 `binding` 中非空的 `subsystem` 和 `platform` 写入状态顶层，`pack` 也填到顶层供后续核对。按 `sources.pack` 相对项目 `.claude/` 读取选中的配置。录制只允许有录制能力的 Web 包，核实所选配置的 `run.base_url` 后再创建。

### Step 1 检查 feature 是否已存在
读 `.claude/record-workflows/<feature_name>/record_state.json`：
- 存在 + `current_stage < 6`：**恢复到该阶段继续推进**。先校验具名任务的归属与模式，再更新录制线 `.current` 指向该名称。从已保存的 `current_stage` 开始，不重建状态。
- 存在 + `current_stage == 6`：提示已完成，新 feature 用新名字 → **停止**
- 不存在：继续

### Step 2 初始化（仅新 feature；已存在则跳过）
同 `/tw:record-feature` Step 2-4：建目录、从模板写 `record_state.json`
（**设置 `mode`**：无 `--full` → `"semi-auto"`；有 `--full` → `"full-auto"`）、
设 `.current`、刷 dashboard，跑非 strict 校验确认。

### Step 3 自动推进循环

**遍历阶段必须读 `workflow.yaml` 的 `stages`，不得硬编码阶段清单**——
阶段数/顺序/产出物以该文件为准（当前 5 个阶段）。

```
for stage_num in 1..5:
    1. 读 record_state.json，确认 current_stage == stage_num（否则报错停止）
    2. 取 workflow.yaml 中 stages."<stage_num>" 的 pack_path / review_gate
    3. Read tw/packs/<pack>/<pack_path>（+ references），按指令执行
    4. 执行 Exit Gate（gate-protocol.md 五步，含坑点三层路由）
    5. 若 current_stage 被 Exit Gate 回拨（≠ stage_num + 1）：
       不再顺序推进，跳回被回拨到的阶段重新执行（见 Step 5）
    6. 若 stage_num 是暂停点 → 暂停并展示审查 UI（Step 4）
```

**遍历前先打印计划**（让用户知道要跑什么）：
```
▶ 录制工作流 <feature> 自动推进（<mode>）
  1 录制 → 2 生成用例 ⏸ → 3 开发用例（3a ⏸）→ 4 执行并修复 → 5 代码审核 ⏸
```
（带 `--single` 时第二行标注"2 生成用例（single：仅录制的这条）⏸"，并在执行阶段 2
时透传该模式——`stage2_cases.json` 写 `expansion_mode: "single"`）

### Step 4 暂停点审查 UI

暂停点 = 阶段 **1e**（操作序列核对，阶段内部）、阶段 **2** 出口、阶段 **3a**（阶段内部）、
阶段 **5** 出口（`--full` 时全部跳过，被跳过的门记 `review_needed = true`）。

**阶段 1e（操作序列核对）**：按域包 `stage1_capture.md` 的 1e 执行——逐条展示
「识别到的操作序列」（序号/目标/值），请用户确认有无遗漏（codegen 对同一组件的
连续操作可能只录最后一次点击；single 模式没有阶段 2 拆解兜底，**此核对不可跳**）。
用户指出遗漏 → 补代码后重新核对。选择项：`[Enter]` 确认完整 / `[edit]` 指出遗漏 /
`[exit]` 退出，稍后调 /tw:record-capture 继续。

**阶段 2 出口（生成用例）**：
```
⏸️ 阶段 2 完成 — 用例清单确认
━━━━━━━━━━━━━━━━━━━━━━━━━━
录制来源：recorded/<name>.py（检测到操作类型：创建 / 查询 / ...）
依据来源：KB ✓ / 页面 DOM ✓ / 存量用例查重 ✓
  ⚠️ 缺业务规则依据时此行改为："边界/负面用例因缺少业务规则依据未生成，需人工补充"
━━━━━━━━━━━━━━━━━━━━━━━━━━
用例清单：共 N 条（正向 x / 边界 y / 负面 z）
  [表格：TC01 ... 类别 / 场景 / 依据 / 断言数]
━━━━━━━━━━━━━━━━━━━━━━━━━━
选择:
  [Enter] 确认，进入阶段 3
  [edit]  输入调整意见（如"TC05 边界值改成 51"，或"补一条跨年日期边界"）
  [skip]  接受现状并跳过此门（记 `human_intervention = true` + `intervention_note`；**不写 bypasses**）
  [exit]  退出，稍后调 /tw:record-dev 继续
```

**阶段 3a（plan 确认）**：按域包 `stage3_case_dev.md` 的 3a 审查 UI 执行，
展示文件清单 / PO 方法设计（定位符证据为**可核验三元组**：证据位置/验证了什么/易失效项验证动作）/
用例→方法映射 / **steps→方法覆盖表**（逐条 step 有归属，无归属即缺口）。选择项同上（`[exit]` → 稍后调 `/tw:record-dev`）。

**阶段 5 出口（代码审核）**：按域包 `stage5_review.md` 的 5d 审查 UI 执行，
展示五类检查结果 + 分级问题列表。

```
选择:
  [Enter] 结论「通过」→ 工作流完成
  [fix]   结论「需修」→ 回拨阶段 3 走整轮（重开发→重执行→重审，≤2 轮）
  [accept] 接受现状并继续（记 `human_intervention = true` + `intervention_note` = 用户裁定放行 + reason；⚠️ 质量问题未解决；**不写 bypasses**）
  [exit]  退出，稍后调 /tw:record-review 继续
```

**`--full` 模式**：不暂停，直接按结论推进；被跳过的审查门在阶段条目上记
`review_needed = true`（**不写 `bypasses`**——该数组只记阶段级跳过，见 gate-protocol §4）。

### Step 5 回拨处理（关键）

Exit Gate 可能把 `current_stage` 从 4 或 5 回拨到 3。循环必须**感知并重新进入阶段 3**，
不是顺序往下走：

| 回拨来源 | 触发条件 | 处理 |
|---|---|---|
| 阶段 4 | 7 轮修复用尽仍失败（manual/semi-auto；`--full` 停止不回拨，见下方安全阀） | `current_stage = 3`、`3_case.rework_round += 1` → 从阶段 3 重跑 |
| 阶段 5 | 存在阻塞项（结论「需修」） | 同上（重开发 → 重执行 → 重审，走整轮） |

**回拨上限**（超限停止推进，报警人工介入，**不静默继续**）：
- `3_case.rework_round > 2`——回拨进入阶段 3 的次数，阶段 5「需修」与阶段 4 失败**共用**
  （阶段 4 内部 7 轮探查-修复循环不计入；`--full` 的「阶段 4 用尽即停止」是另一条安全阀项，见下）

**`--full` 模式的安全阀（不得跳过）**：
全自动没有人兜底，以下情况**必须停下报告**，不得自动继续：
1. 阶段 2 的 `evidence.degraded == true`（依据不足，用例全靠正向变体撑）
2. 阶段 4 归因为**环境问题 / 真实 bug**（不该改脚本的情形）→ 立即停止，不改代码绕过
3. 任一 validator 报 ERROR

以下情况 `--full` 仍会自动处理（有人工兜底时才会自动化的部分）：
- 阶段 5 有阻塞项 → 自动回拨阶段 3 修（重开发→重执行→重审走整轮），受 `rework_round > 2` 上限约束；**超限即转为停止报告**
- 阶段 4 七轮修复用尽仍失败 → 记录 `4_run.status = failed` 后**停止推进**，
  不自动再回拨阶段 3（`--full` 无人工判断，反复回拨只会空转；这正是「7 轮不过停下升级」的纪律）

报告格式：
```
⛔ 全自动推进已停止：<原因>
已完成阶段：<列表>
待人工决策：<具体问题 + 相关文件:行>
继续方式：修复后调 /tw:record-<stage> 或 /tw:record-auto <feature>
```

### Step 6 完成

`current_stage == 6` 后输出：
```
✅ 录制工作流 <feature_name> 已完成（<mode>）。
5 阶段全部执行完毕，产出物位于 .claude/record-workflows/<feature_name>/。
用例：N 条全绿 | 审核：阻塞项 0 | 回拨轮次：M
查看进度：/tw:record-status
```

## 反模式

- ❌ 硬编码阶段清单（`for i in 1..5`）→ ✅ 读 `workflow.yaml`，阶段清单是单一来源
- ❌ 回拨后仍顺序往下走 → ✅ 感知 `current_stage` 变化，跳回被回拨到的阶段
- ❌ 回拨超限仍继续修 → ✅ 停止并报警，交人工判断（继续修还是接受现状）
- ❌ `--full` 下把依据不足的用例当成正常用例交付 → ✅ 安全阀 1，必须停下报告
- ❌ `--full` 下跳过代码审核阶段 → ✅ 审核由独立子代理执行，与有没有人暂停无关
- ❌ 阶段 4 失败后改断言让用例过 → ✅ 归因后再动；环境/真实 bug 类停下报告
