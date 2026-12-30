# -*- coding: utf-8 -*-
"""gen_record_dispatchers.py — 渲染录制驱动工作流的 5 个阶段分发器 SKILL.md

用法：python gen_record_dispatchers.py [--check]
  默认：渲染写入 <plugin>/skills/<command>/SKILL.md
  --check：渲染到内存与实际文件 diff（漂移检查）
两种模式均附带：引用契约（模板中具体 tw/ 路径必须存在）与零耦合断言
（渲染内容不得出现 8 阶段状态目录 .claude/workflows）。

设计对齐 tw/tools/gen_dispatchers.py：阶段分发器只有阶段参数差异，模板单一来源，
防止手工漂移。**不修改 8 阶段工作流的生成器**——两者互不依赖。

元命令（record-feature / record-auto / record-status）逻辑各异，手写维护，不由本脚本生成。
"""

import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# tw/workflows/record-driven/tools/x.py -> parents[4] = plugin 根
PLUGIN_ROOT = Path(__file__).resolve().parents[4]
SKILLS_DIR = PLUGIN_ROOT / "skills"

TEMPLATE = """---
name: {command}
description: >
  [TW 录制阶段{num}] {title}（录制驱动工作流）。按项目 profile 加载适用域包
  （workflow.yaml applies_to_packs 声明）的阶段 {num} 指令，与 8 阶段工作流独立并行。{triggers}
---

# /tw:{command} — 录制工作流阶段 {num}：{title}

> 本 skill 是**录制驱动工作流**的薄分发器。工作流定义在本 plugin 的
> `tw/workflows/record-driven/`，与 8 阶段工作流（`tw/protocols/`）完全独立——
> 不共享状态机、不共享状态文件、不触碰其协议。
> 框架文件定位：本 plugin 根目录下的 `tw/` 子目录（相对本 SKILL.md 为 `../../tw/`）。
> 若路径无法确定，用 Glob 搜索 `**/tw/workflows/record-driven/workflow.yaml` 定位 plugin 根。

## 与相邻命令的区别（选错会走错工作流）

| 想做的事 | 用哪个 |
|---|---|
| {this_brief} | **本命令** `/tw:{command}` |
| {vs_brief} | `{vs_cmd}` |

> 本工作流的命令都需要带「录制」语境才会触发；说"写用例""跑用例"这类通用说法
> 默认走 8 阶段工作流。`/tw:record`（无后缀）是**独立的单次录制工具**，
> 不属于本工作流的任何阶段。

> 显式 `--pilot <任务名>` 先按插件 `docs/runtime-pilot.md` 执行 `tw/runtime_cli.py route --entry {command} --workflow record-driven --feature <任务名> --project-root <宿主绝对路径>`。仅当 plan 确认阶段 {num} 且 command 匹配时处理返回动作。出错即停，禁止进入旧流程。旧入口发现 `_tw` 即停止写入。

## 固定程序（逐步执行，不得跳步）

### Step 1 Gate Check
Read 本 plugin 的 `tw/workflows/record-driven/protocols/gate-protocol.md` 与
`tw/workflows/record-driven/protocols/state-protocol.md`，执行 Gate Check 节（N={num}）：读
`.claude/record-workflows/.current` → `<feature>/record_state.json`，
四分支校验 `current_stage`（含阶段 3 的回拨重跑特殊分支）。不满足 → 报告状态并停止。

> 按 `tw/workflows/record-driven/protocols/gate-protocol.md §3` 核对录制能力与当前实现手册。状态写入延后至 Step 3 完成能力检查。

### Step 2 解析 profile + 加载工作流定义
1. 在更新状态前执行 `python -I "<plugin>/tw/runtime_cli.py" resolve --project-root "<项目>" --workflow record-driven --feature "<feature_name>" --legacy`。使用工具虚拟环境和绝对路径，以 `binding.pack` 选择清单，按 `sources.pack` 相对项目 `.claude/` 读取实际配置。歧义或配置错误时停止，不用根包兜底。
2. Read `tw/workflows/record-driven/workflow.yaml`：
   - 取 `stages."{num}"` 的 `key` / `name` / `pack_path` / `review_gate`
   - 校验 `binding.pack` ∈ `applies_to_packs`；不在则停止，提示该域包不支持录制工作流
   - 取 `artifacts."{num}"`（Exit Gate 产出物清单）、`state.max_stage`、`rollback`、`failed_allowed`
3. 记录：`pack`、`paths`、`run`、`data_layer`、`kb`、项目坑点表

### Step 3 加载域包阶段指令
Read `tw/packs/<pack>/<pack_path>`（+ `references` 声明的附件）；
先用 `tw/runtime_cli.py knowledge --project-root <宿主绝对路径> --pack <pack> --term <阶段关键词>` 检索域包经验，按返回行号核对原文。无匹配可扩读 `pitfalls.md`。保留项目坑点表和本轮必要证据。

### Step 4 执行阶段指令
按域包 stage{num} 指令执行。{exec_notes}

### Step 5 Exit Gate
按 gate-protocol.md 的 Exit Gate 节执行五步：
写产出物（`workflow.yaml artifacts."{num}"` 声明，写入 `.claude/record-workflows/<feature>/`）
→ {gate_line} → 更新 `record_state.json`
→ 坑点三层路由回写 → 刷新 `.claude/record-workflows/dashboard.md` + 运行
`python "<plugin>/tw/workflows/record-driven/tools/validate_record_workflow.py" --workflows-dir "<项目>/.claude/record-workflows" --profile "<项目>/.claude/project_profile.md" --feature "<feature_name>"`（非 strict）。

完成后提示下一步 `{next_hint}`（状态推进由 Exit Gate Step 3 按协议执行）。
"""

STAGES = {
    "1": dict(command="record-capture", title="录制",
              triggers="触发：开始录制流程 / 录制一条流程 / 录制工作流第一步。",
              this_brief="录制工作流阶段 1：录一条正向主流程并登记进 record_state.json",
              vs_brief="只想单独录一段生成代码骨架，不进工作流、不派生用例",
              vs_cmd="/tw:record",
              exec_notes="依赖检查（playwright 可用）→ 确定录制目标（只录一条正向主流程）→ "
                         "`playwright codegen --target python-pytest --viewport-size <profile.run.viewport>` "
                         "录制 → 后处理（调域包 tools/record.md："
                         "语法检查/引号转义/POM 生成/**自动复用已有登录方法**/补充缺失操作/"
                         "**storage_state.json gitignore 核查**——登录态含 token 不进 git）→ "
                         "登记 stage1_record.md（流程描述 + 操作序列，供阶段 2 拆解）→ "
                         "**1e 操作序列人工核对**（逐条列序号/目标/值请用户确认无遗漏；"
                         "single 模式没有阶段 2 拆解兜底，此核对不可跳）。"
                         "**不执行 record.md 的 --with-assertion 段**——断言设计归阶段 2。",
              gate_line="阶段内人工核对门（1e 操作序列核对，确认无遗漏后推进；非 review_gate，"
                        "full-auto 记 review_needed=true 留痕）", next_hint="/tw:record-casegen"),
    "2": dict(command="record-casegen", title="生成用例",
              triggers="触发：从录制派生用例 / 录制工作流生成用例 / 扩展录制用例 / 只开发录制的这条。",
              this_brief="录制工作流阶段 2：生成用例清单——默认 full 派生正向+边界+负面（每条带依据）；"
                         "`--single` 只输出录制的这一条（仍走阶段 3-5 开发/执行/审核）",
              vs_brief="只想给录制代码生成推断级断言建议，不进工作流（无开发纪律/执行修复/独立审核）",
              vs_cmd="/tw:record --with-assertion",
              exec_notes="**先确定派生模式**：`--single` = 只输出录制的这一条用例（跳过拆解与派生，"
                         "依据收集降为尽力而为，json 写 `expansion_mode: \"single\"`）；"
                         "手动进入且未带参数时**必须先问用户**（full 完整用例集 / single 只开发这条），"
                         "自动模式未传参默认 full。full 模式："
                         "2a 拆解（录制操作序列 → 独立场景，五个操作类型：创建/读取/更新/删除/状态流转）；"
                         "2b **依据收集三路**（KB 业务规则 > 页面 DOM 反推 > 存量用例中英双语查重），"
                         "三路皆空必须**显式降级**并标注缺口，**禁止凭空编造边界值**；"
                         "2c 派生正向变体+边界+负面（每条必须填 evidence，不做笛卡尔积）；"
                         "2d 每条用例挂断言清单（UI/DB/API 三路由，DB 断言前先 DESCRIBE）；"
                         "2e 数据计划（每条用例 data_source/setup/cleanup/isolation_key；"
                         "前置清理保证幂等，禁止依赖录制残留数据）；"
                         "2f 产出 stage2_cases.md + stage2_cases.json（格式以 "
                         "tw/protocols/case-expansion-protocol.md §4 为准）。"
                         "两种模式审查门都强制（single 展示轻量：1 条用例+断言清单；"
                         "single 另需**机械核对**——steps 与 stage1_record.md 操作序列逐条计数比对，"
                         "数量不符即告警，禁止静默进审查门）。",
              gate_line="**强制审查门**：写完用例清单暂停等用户确认增删", next_hint="/tw:record-dev"),
    "3": dict(command="record-dev", title="开发用例",
              triggers="触发：开发录制用例 / 录制工作流写用例 / 实现用例清单。",
              this_brief="录制工作流阶段 3：按阶段 2 的用例清单写 Page Object + 测试代码",
              vs_brief="8 阶段工作流里从业务知识出发展开用例开发",
              vs_cmd="/tw:ui-test-case",
              exec_notes="3a 出 stage3_plan.md（文件清单/PO 方法设计**定位符证据为可核验三元组**"
                         "（①位置文件:行 ②验证了什么 ③易失效项验证动作）/用例→测试方法映射/"
                         "**steps→方法覆盖表（每条 step 有归属，无归属即缺口）**/"
                         "**数据准备与清理表（按 stage2_cases.json 的 data_plan，含前置清理）**/"
                         "项目约定对照）并暂停审查——"
                         "**禁止不看真实 DOM 猜定位符**，自证式「来源: DOM 片段」不算证据，"
                         "答不出②③视为假依据打回；"
                         "3b 审查通过后写 Page Object + 测试代码（录制产物可作 PO 骨架，"
                         "locator 按 role>text>placeholder>label（须先验证 for→id）>CSS 优先级重写；"
                         "逐条实现 stage2_cases.json "
                         "并把该条 `implemented` 置 true；**按 data_plan 实现数据准备/清理"
                         "（前置清理+后置清理，保证幂等）**；"
                         "**写实现面代码前先爬 references/lean_code_ladder.md "
                         "的精简阶梯**，豁免清单不可减）；3c 收尾 stage3_files.md 并核对全部 implemented。"
                         "**编码风格按三档优先级**：域包硬规则与 L0 协议（PO 边界/断言不得假绿）"
                         "不可被 profile「项目约定」覆盖（存量冲突记「项目现状偏差」，新代码不沿用）；"
                         "约定缺项或 greenfield → 按域包默认风格基线（该包 references 的 §0）写并"
                         "标「默认（§0）」；greenfield 的约定回填在阶段 5 Exit Gate。",
              gate_line="审查门在阶段内部 3a（plan 确认），出口不暂停", next_hint="/tw:record-run"),
    "4": dict(command="record-run", title="执行并修复",
              triggers="触发：执行录制用例 / 跑录制工作流用例 / record run。",
              this_brief="录制工作流阶段 4：执行并用探查-修复循环自动修（≤7 轮，超限回拨阶段 3）",
              vs_brief="8 阶段工作流跑到本地验证阶段",
              vs_cmd="/tw:verify",
              exec_notes="首跑（命令从 profile.run.test_command 取，加 -v）→ "
                         "失败走**探查-修复循环（最多 7 轮）**：每轮固定「抓现场（conftest 自动截图/DOM "
                         "优先，MCP 次之，trace 兜底）→ 对照 debug_playbook 五分类归因 → 修 → 重跑」；"
                         "**禁止不看 trace/截图猜原因、禁止放宽断言迁就实现、禁止盲改跑全量**。"
                         "环境/真实 bug 类停止修脚本并报告。产出 stage4_run.log"
                         "（循环内每轮改了哪些文件要写清——阶段 5 审核据此定位存活代码）。"
                         "**7 轮用尽仍失败** → `4_run.status = failed`、`3_case.rework_round += 1`"
                         "（与阶段 5「需修」共用上限 >2 停止报警）；manual/semi-auto 回拨阶段 3，"
                         "full-auto 按 gate-protocol §5.4 停止推进不回拨。",
              gate_line="无审查门（失败走回拨，见 gate-protocol.md §2 Step 3）",
              next_hint="/tw:record-review"),
    "5": dict(command="record-review", title="代码审核",
              triggers="触发：录制用例代码审核 / 审核录制代码 / record review。",
              this_brief="录制工作流阶段 5：独立子代理审**跑通后的最终代码**（五类检查，含断言逐条对账）；"
                         "通过即工作流完成",
              vs_brief="8 阶段工作流审的是「写码前的 plan」，不是代码本身",
              vs_cmd="/tw:ui-test-case（其内部 4a 审查门）",
              exec_notes="**用 Agent 工具拉起独立审核子代理**（不传当前对话历史，写代码的 agent 不审自己的代码），"
                         "审核对象是**阶段 4 跑通后存活下来的最终代码**（含循环内修复的改动，"
                         "从 stage4_run.log 定位），按 references/code_review_checklist.md 执行五类检查："
                         "① PO 规范 ② **断言覆盖逐条对账**（拿 stage2_cases.json 每条用例的每条断言去代码里找，"
                         "**steps[] 同样逐条对账**——每条 step 找到对应 PO 方法调用，无归属即步骤缺口；"
                         "不许笼统评估）**②.5 数据准备/清理逐条对账**（拿 `data_plan` 去代码/fixture "
                         "找 setup/cleanup 实现；仅后置清理或无 data_source 判阻塞）"
                         "③ 域包坑点扫描（pitfalls + element_ui_patterns P1~P14）"
                         "④ 脆弱定位符识别（动态 ID/动态文本/多处匹配/裸 sleep）"
                         "⑤ 过度设计扫描（比对 references/lean_code_ladder.md 的阶梯）。"
                         "问题分级：**阻塞**（导致假绿/假失败）/**建议**；"
                         "**⑤ 类一律「建议」、永不计入阻塞**，且与 ② 冲突时 ② 优先——"
                         "触及断言数/用例数/PO 边界的建议不得写进报告（豁免清单，见 checklist ⑤ 硬约束）。"
                         "汇总 stage5_review.md 后**主 agent 复核**子代理的阻塞项判定，误报标注并剔除。"
                         "回拨重审时先逐条核对上一轮阻塞项是否已修。"
                         "**需修** → 回拨阶段 3 走整轮（重开发→重执行→重审，rework_round 与阶段 4 失败共用上限）。",
              gate_line="**强制审查门**：写完审核报告暂停等用户裁决阻塞项", next_hint="（工作流完成）"),
}


def render(num):
    s = STAGES[num]
    return TEMPLATE.format(num=num, **s)


def check_refs(contents):
    """引用契约：渲染内容中出现的具体 tw/ 路径（.md/.yaml/.py）必须真实存在。

    <占位符> 路径（如 tw/packs/<pack>/<pack_path>）不以扩展名收尾，天然被正则跳过。
    """
    ok = True
    seen = set()
    for content in contents:
        for m in re.finditer(r"tw/[\w./-]+\.(?:md|yaml|py)", content):
            rel = m.group(0)
            if rel in seen:
                continue
            seen.add(rel)
            if not (PLUGIN_ROOT / rel).exists():
                print(f"  ✗ 引用缺失: {rel}（模板引用的文件不存在，改名/移动须同步模板）")
                ok = False
    return ok


def main():
    # Windows 控制台默认 GBK，强制 UTF-8 输出
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    check = "--check" in sys.argv
    drift = False

    rendered = {num: render(num) for num in STAGES}

    # 引用契约：模板中具体 tw/ 路径必须存在（两种模式都查——坏引用不得写入）
    if not check_refs(rendered.values()):
        drift = True

    # 零耦合断言：录制分发器不得出现 8 阶段工作流的状态目录。
    # 头部对照说明里的 `tw/protocols/` 目录名与 /tw:verify 等命令名是刻意反例警示，不在此列；
    # record-feature 等手写 skill 的反例对照（"不是 .claude/workflows/"）不受本断言约束（非渲染产物）。
    for num, content in rendered.items():
        if ".claude/workflows" in content:
            print(f"  ✗ 隔离断言: 阶段 {num} 渲染内容含 '.claude/workflows'（8 阶段状态目录，两工作流零耦合）")
            drift = True

    # Check both the stage number and its owning directory before writing anything.
    for path in sorted(SKILLS_DIR.glob("*/SKILL.md")):
        for match in re.finditer(r"\[TW 录制阶段(\d+)\]", path.read_text(encoding="utf-8")):
            owner = STAGES.get(match.group(1), {}).get("command")
            if path.parent.name != owner:
                print(f"覆盖护栏失败：{path.parent.name} 声明阶段 {match.group(1)}，应属于 {owner}")
                drift = True

    if not check and drift:
        print("结果：FAIL（引用/隔离断言失败，未写入）")
        return 1

    for num in STAGES:
        content = rendered[num]
        target = SKILLS_DIR / STAGES[num]["command"] / "SKILL.md"
        if check:
            if not target.exists():
                print(f"  ✗ 缺失: {target}")
                drift = True
            elif target.read_text(encoding="utf-8") != content:
                print(f"  ✗ 漂移: {target}")
                drift = True
            else:
                print(f"  ✓ 一致: {target.parent.name}/SKILL.md (阶段{num})")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            print(f"  [OK] {target}")
    if check:
        print("结果：" + ("FAIL（存在漂移/缺失）" if drift else "PASS"))
        return 1 if drift else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
