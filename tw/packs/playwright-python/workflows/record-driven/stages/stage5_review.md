# 录制工作流阶段 5：代码审核（Playwright 域）【强制审查门】

## 目标
由**独立子代理**审核**跑通阶段 4 之后的最终代码**（含执行阶段探查-修复循环的改动），
找出会导致假绿/假失败/维护困难的问题，分级报告。审核通过即工作流完成——这是质量终点门。
**写代码的 agent 不审自己的代码**——这是本阶段存在的全部意义。

> **两道网的分工（不可互替）**：阶段 1 的操作序列核对（1e）抓「**录制漏了**」；
> 本阶段 checklist 2.2/2.3 的逐条对账抓「**实现漏了**」——录制/用例清单里有、
> 写 PO 时丢了。实现漏步骤的表现常是**步骤少、断言少**而非跑失败，
> **阶段 4 执行不一定暴露**（实测：4 步丢失 + 3 轮定位符空转后才在阶段 4 后期发现）。
> bypass 本阶段 ≠ "反正后面会跑出来"——跳过审核 = 这道网静默失效。

## 前置输入
- `stage3_files.md`（实际产出的文件清单）
- `stage2_cases.json`（对账依据：用例清单 + 每条用例的断言清单）
- `stage3_plan.md`（设计意图，判断偏差用）
- `stage4_run.log`（执行与修复记录——**循环内改动的代码是审核重点**：确认修复手段
  没有引入脆弱定位符/裸 sleep/迁就性写法）
- 被测代码文件（Page Object + 测试用例，以磁盘当前版本为准）
- **本工作流 references/code_review_checklist.md**（五类检查的权威判据，**先读**）
- 域包 `tools/check_code_boundary.py`（① 类 1.11~1.13 的**机械证据**来源，先跑再人看）
- 域包 pitfalls.md + references/element_ui_patterns.md + references/page_object_guide.md
  + references/lean_code_ladder.md（⑤ 过度设计扫描用）

## 步骤

### 5a. 拉起独立审核子代理（强制）

用 **Agent 工具**启动一个独立的审核子代理（subagent_type 用通用型，如 `general-purpose`）。
**不要把当前对话历史传给它**——独立视角正是本阶段要的。

给子代理的 prompt 必须包含：

```
你是独立代码审核者，审核一份 UI 自动化测试代码。你没有参与编写这些代码。

## 审核依据
1. 读 <plugin>/tw/packs/playwright-python/workflows/record-driven/references/code_review_checklist.md
   —— 五类检查的判据与严重级别定义，严格按它执行
2. 读 <plugin>/tw/packs/playwright-python/pitfalls.md —— 域级坑点库（③ 类检查用）
3. 读 <plugin>/tw/packs/playwright-python/references/element_ui_patterns.md —— P1~P14（③ 类检查用）
4. 读 <plugin>/tw/packs/playwright-python/references/lean_code_ladder.md —— 精简阶梯与豁免清单（⑤ 类检查用）
5. 跑 `python -I <plugin>/tw/packs/playwright-python/tools/check_code_boundary.py --files <审核对象文件>`
   —— ① 类 1.11~1.13（测试层穿透 PO / PO 暴露 page / 内联 JS 无纪律）的**机械证据**，
   输出原样附进报告 ① 节

## 审核对象
- 代码文件：<stage3_files.md 中的文件绝对路径列表 + stage4_run.log 循环内修复改动过的文件>
- 用例清单：<feature>/stage2_cases.json
- 设计意图：<feature>/stage3_plan.md
- 执行修复记录：<feature>/stage4_run.log（重点审循环内改动）

## 要求
- **① 类先跑机械校验再人看**：`check_code_boundary.py` 的每条 error/warning 都要在报告里
  出现（判阻塞或注明误报理由），**不许静默丢弃工具输出**；代码里的
  `# tw-boundary-exempt: <原因>` 逐条核对原因是否真的是"原生 API 做不到"，不成立照样判阻塞。
  工具只看边界，1.1~1.10（定位符质量/坑点对策/等待方式）仍须人工逐条判。
- **② 断言覆盖核对必须逐条对账**：拿 cases[] 每条用例，去代码里找对应的 test 方法
  与其 assertions[] 每条断言，逐条标 ✓ / ✗。**steps[] 同样逐条对账**（checklist 2.2）：
  每条 step 找到对应的 PO 方法调用，无归属即步骤缺口。不许用"看起来写得挺全"糊弄。
- **②.5 数据准备/清理必须逐条对账**（checklist ②.5）：拿 cases[] 的 `data_plan`，
  去代码/fixture 里找 `setup` 与 `cleanup` 的对应实现；检查是否只做后置清理
  （失败会污染下一次运行）、是否依赖录制残留数据。**无 data_source / 无 cleanup → 阻塞**。
- **⑤ 过度设计扫描必须遵守硬约束**（checklist ⑤ 节）：⑤ 类一律「建议」级、不得判阻塞；
  涉及删除断言/减少用例/绕过 PO 的条目必须标 `[需人工确认]`；**与 ② 冲突时 ② 优先**；
  凡建议触及豁免清单（用例数/断言数/PO 边界/断言信息/显式等待/数据清理）→ **不写进报告**。
- 每条问题给出：类别 / 级别（阻塞|建议）/ 文件:行 / 问题描述 / 修复建议
- 按 code_review_checklist.md 的「报告结构」输出完整报告（含 ⑤ 节小计与被剔除建议数）
- 不修改任何代码，只报告

## 结论
给出「通过」或「需修」，并列出阻塞项数量（⑤ 类不计入阻塞项）。
```

### 5b. 汇总为 stage5_review.md

子代理返回后：
1. 把报告写入 `.claude/record-workflows/<feature>/stage5_review.md`
2. **主 agent 复核**子代理的阻塞项判定——明显误报的（如把 profile 约定允许的写法判为问题）
   标注 `[已复核：误报]` 并从阻塞项中移除，说明理由
3. 回拨重审时（`rework_round > 0`），**先逐条核对上一轮阻塞项是否已修**，
   在报告「审核元信息」节列出核对结果

### 5c. 结论与回拨

| 结论 | 动作 |
|---|---|
| **通过**（无阻塞项） | 进入 Exit Gate，`current_stage = 6`（工作流完成） |
| **需修**（有阻塞项） | Exit Gate 按回拨规则处理：`5_review.status = done`、`current_stage = 3`、`3_case.rework_round += 1`（重新开发 → 重新执行 → 重新审核，走整轮） |

**回拨上限 2 轮**：`3_case.rework_round > 2` → 停止推进，报警提示人工介入，
输出"已 2 轮审核未通过，建议人工 review 后决定是继续修还是接受现状"。

### 5d. 强制审查门

```
🔍 代码审核完成
━━━━━━━━━━━━━━━━━━━━━━━━━━
审核方式：独立子代理
对账依据：stage2_cases.json（N 条用例 / M 条断言）
━━━━━━━━━━━━━━━━━━━━━━━━━━
① PO 规范与边界：X 项通过 / Y 项问题
   （机械校验 check_code_boundary：error N / warning M / 已豁免 K——豁免原因已逐条核对）
② 断言覆盖：N 条用例全部对账，Z 条存在缺口
②.5 数据准备/清理：N 条用例全部对账，W 条存在缺口（无来源/无清理/仅后置清理）
③ 坑点扫描：命中 A 个已知坑点，B 个未采取对策
④ 脆弱定位符：发现 C 处
⑤ 过度设计：D 条建议（其中 E 条 [需人工确认]），已剔除 F 条（触及验证面）
━━━━━━━━━━━━━━━━━━━━━━━━━━
阻塞项（必须修）：
  [1] <类别> <文件:行> <问题>
  [2] ...
建议项（可选，含 ⑤ 全部条目）：
  [1] ...
━━━━━━━━━━━━━━━━━━━━━━━━━━
结论：<通过 / 需修>
```

> ⑤ 类**永不出现在阻塞项里**（硬约束 1）。若 ⑤ 与 ② 冲突，② 赢——
> 报告里出现"建议删掉某条断言"即视为审核错误。

**等用户裁决**：
- 用户认可结论 → 按结论走（通过则工作流完成；需修则回拨阶段 3 走整轮：重开发→重跑→重审）
- 用户认为某些阻塞项是误报 → 在报告中标注 `[用户裁定：放行]` 并记 `human_intervention = true` + note
- 用户要求补充审核维度 → 重新拉起子代理补充审核

## 产出要求
- `stage5_review.md`（含五类检查结果 + 分级问题列表 + 结论 + 审核元信息）
- **greenfield 项目额外一节**：约定回填表（5 维实际采用值 / 依据文件 / 与 §0 默认是否一致）

## 审查门判据（强制，在 5d）
- ② 断言覆盖做了**逐条对账**，不是笼统评估
- **②.5 数据准备/清理做了逐条对账**（`data_plan` → 代码/fixture 实现；仅后置清理判阻塞）
- **① 的 1.11~1.13 有 `check_code_boundary.py` 输出作为机械证据**——报告里能看到
  error/warning/豁免三个计数与明细行，且工具报的 error **逐条**出现在问题汇总里
  （漏列即审核不合格，重跑）；豁免项的原因已逐条核对
- **风格归属正确**：新代码遵循 profile「项目约定」（缺项处填 §0 默认并标注）；
  违反域包硬规则的存量写法只出现在「项目现状偏差」，**没有被写成「项目约定」**
- 每条问题有明确级别与位置（文件:行）
- 子代理判定被主 agent 复核过（误报已标注）
- 回拨重审时核对了上一轮阻塞项

## Exit Gate 输入
- 产出物：stage5_review.md
- 回拨判定：有阻塞项 → `current_stage = 3`（见 gate-protocol §2 Step 3）；通过 → `current_stage = 6`（工作流完成）
- human_intervention 重点：用户裁定放行/要求补充审核 → `true` + note
- 坑点候选：审核中发现的**可复用检查模式**（如"某类组件总被漏验数据未落库"）
  → 路由建议：域层（可作为 checklist 的补充条目）；项目特有的代码约定偏差 → 项目层
- **greenfield 回填（profile 标了 `greenfield: true` 且项目没有 8 阶段工作流时强制）**：
  本工作流没有「知识反哺」阶段，回填责任落在本 Exit Gate——把 `stage3_plan.md` 里
  5 行「默认（§0）」的**实际采用值**写进 profile「项目约定」（每条注明依据文件）、把违反
  硬规则的存量现状写进「项目现状偏差」、摘掉 `greenfield` 标记，然后跑
  `validate_workflow.py --profile <profile>` 确认 `[greenfield]` warning 消失
  （**处置方式是回填，不是删标记**）。项目同时用 8 阶段工作流 → 可留到其阶段 8
- substeps：无
