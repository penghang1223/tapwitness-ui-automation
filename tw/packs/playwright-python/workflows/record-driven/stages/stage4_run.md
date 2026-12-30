# 录制工作流阶段 4：执行并自动修复（Playwright 域）

## 目标
用例真跑通，不是"看起来能跑"。失败时走探查-修复循环，**用事实（trace/截图/DOM）定位，不猜**。
本阶段跑通后的**存活代码（含循环内修复的改动）交阶段 5 独立审核**——修复时只改失败相关部分，
结构优化留给审核结论，不在执行压力下顺手重构。

## 前置输入
- `stage2_cases.json`、`stage3_files.md`（**强制从磁盘重读**）
- `profile.run.test_command`（测试命令）、`profile.paths`
- 域包 pitfalls.md + profile 项目坑点表（合并入上下文）
- 域包 references/debug_playbook.md（失败分类参考）

## 步骤

### 1. 首跑
- 命令从 `profile.run.test_command` 取（占位符替换为本次测试文件）
- 加 `-v` 详细输出；有 `--env` 参数的按 `profile.run.env_switch` 带上

### 2. 通过 → 记录产出
全绿：记录耗时、用例数，准备 Exit Gate，`current_stage = 5`（进入阶段 5 代码审核——
审核对象就是这份跑通后的最终代码）。

### 3. 失败 → 探查-修复循环（最多 7 轮）

每轮固定动作：

**1) 抓现场**（事实依据，不猜原因）：
- **优先读 conftest 自动保存的失败现场**（若项目已配置）：
  - 前置检查：搜索项目 conftest 是否有 `pytest_runtest_makereport` hook 或 `screenshot` 关键词
  - 若已配置：`screenshots/<safe_name>.png`（失败瞬间截图）+ `.html`（失败瞬间完整 DOM）
    - 路径从 `profile.paths.screenshot_dir` 读，默认项目根 `screenshots/`
    - **按消费顺序读**（`dump-artifact-protocol.md` §9）：先 `.png` 截图（视觉态——
      红字校验提示/遮挡/布局问题一眼看出，实测最高 ROI）→ a11y 树（有则读）→
      `.html`（**仅兜底**：查 CSS 类名/属性值时才用，禁止全文 grep 做结构理解）
    - **每轮重跑后必须重新读取文件**（conftest 会覆盖写入），禁止复用上一轮内容
- **兜底**（无自动保存时）：
  - MCP 可用：`browser_snapshot`（a11y 树）+ `browser_take_screenshot`
  - MCP 缺失：`pytest --trace` 生成 trace.zip（Playwright Viewer 回放）
  - 必要时手动 `page.content()` 存 HTML

**2) 分析**：对照 debug_playbook 五分类：

| 错误类型 | 典型报错 | 对策 |
|---|---|---|
| **定位符问题** | TimeoutError / waiting for locator | 修 Page Object（iframe 前缀、表达式引号、动态 ID） |
| **等待时序** | not interactable / intercepted | 换显式等待 |
| **断言值不符** | AssertionError | 回 `stage2_cases.json` 核对预期——**可能是用例设计问题，不要硬改断言迁就实现** |
| **数据问题** | — | 修数据构造逻辑 |
| **环境/真实 bug** | 连接超时/页面空白 | **停止修脚本**，记录并报告 |

> ⚠️ **空转防护（步骤缺口 ≠ 定位符问题）**：同一字段连续 2 轮失败、且失败截图显示
> **字段下方红色必填校验字**（对话框不关、**无任何全局提示**）→ 大概率是**漏了填写/
> 选择该字段的步骤**，不是定位符写错。停止改定位符，回 `stage2_cases.json` 的
> steps[] 与 PO 方法调用逐条对账找缺口（录制漏步骤 → 回阶段 1 补录；实现漏步骤 →
> 补 PO 方法）。这类失败**不报 TimeoutError**，表现是"点了保存没反应"，
> 极易被误判为定位符问题空转烧轮次。

**3) 修**：改 Page Object / 用例代码。**只改失败相关的部分**，不顺手重构。

**4) 重跑**：只跑失败用例（快速反馈），通过后跑整个文件。

### 4. 七轮用尽仍失败

- **manual / semi-auto**：`4_run.status = failed`、`current_stage = 3`、`3_case.rework_round += 1`，
  附 7 轮现场证据，提示 `/tw:ui-test-diagnosis` 深度诊断
- **full-auto**（`/tw:record-auto --full`）：`4_run.status = failed`，**停止推进，不自动回拨阶段 3**
  （无人工判断时反复回拨只会空转，见 gate-protocol §5.4）

`3_case.rework_round` = 回拨进入阶段 3 的次数（阶段 5「需修」与阶段 4 失败**共用同一计数**；
本阶段内部的 7 轮循环不计入）。**若 > 2（共用上限，与校验器 `REWORK_CAP = 2` 一致）→
停止推进，报警提示人工介入。**

## 审查门判据
核对实际运行数、修复差异及清理结果，失败路径按录制 gate-protocol §5.4 处理。

## 反模式
- ❌ 盲改定位符跑完整测试 → ✅ 先抓现场分析再改
- ❌ 不看 trace/截图猜原因 → ✅ 事实依据
- ❌ 同一问题无上限地试改法 → ✅ 7 轮不过停下升级
- ❌ 放宽断言让测试通过 → ✅ 断言问题回 `stage2_cases.json` 走正式修订（修订后重跑本阶段，阶段 5 审核按修订后清单对账）
- ❌ 失败就改代码不看是哪一类 → ✅ 先归因再动手（环境/真实 bug 类不该改脚本）

## 产出要求（stage4_run.log）

```
[<时间>] 首跑：<结果>（耗时/用例数）
[Round N] 失败现象 → 现场文件 → 根因（五分类） → 修复 → 重跑结果
最终结论：PASS/FAILED（失败时附诊断建议）
```

## Exit Gate 输入
- 产出物：`stage4_run.log`（循环内每轮的修复记录要写清改了哪些文件——阶段 5 审核据此定位存活代码）
- 通过 → `4_run.status = done`，`current_stage = 5`（进入代码审核）
- 失败 → `4_run.status = failed` + 回拨阶段 3（manual/semi-auto；full-auto 停止不回拨——见 gate-protocol §2 Step 3 / §5.4）
- 坑点候选：循环中确认的坑——
  - 换项目仍复现的（域层，如"某类组件总要在选完后 Escape"）→ `/tw:feedback` 队列
  - 项目特有的 → 项目 profile 坑点表
- substeps：无
