# -*- coding: utf-8 -*-
"""gen_dispatchers.py — 从统一模板渲染 8 个阶段分发器 SKILL.md

用法：python gen_dispatchers.py [--check]
  默认：渲染写入 skills/<command>/SKILL.md
  --check：渲染到内存与实际文件 diff（漂移检查，CI 护栏）
两种模式均附带：引用契约（模板中具体 tw/ 路径必须存在）与零耦合断言
（渲染内容不得出现录制工作流状态标识）。

设计：阶段分发器只有阶段参数差异，模板单一来源，防止手工漂移。
元命令（workflow-*、new-feature）与辅助命令（diagnosis/dump-page/project-scan）
逻辑各异，手写维护，不由本脚本生成。
阶段 5（verify）含失败回拨等特殊逻辑，通过模板占位符（gate_check_extra /
step3_extra / step4_extra / closing）纳入生成器，不再手工维护。
"""

import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

PLUGIN_ROOT = Path(__file__).resolve().parents[2]
SKILLS_DIR = PLUGIN_ROOT / "skills"

TEMPLATE = """---
name: {command}
description: >
  [TW 阶段{num}] {title}通用入口（{stack_agnostic}）。按项目 profile 自动加载激活域包
  （playwright/ios-appium/android 等）的阶段 {num} 指令。{triggers}
---

# /tw:{command} — 阶段 {num}：{title}

> 本 skill 是 TW 框架的薄分发器，不含任何技术栈内容。
> 框架文件定位：本 plugin 根目录下的 `tw/` 子目录（相对本 SKILL.md 为 `../../tw/`）。
> 若路径无法确定，用 Glob 搜索 `**/tw/protocols/gate-protocol.md` 定位 plugin 根。

> 显式 `--pilot <任务名>` 先按插件 `docs/runtime-pilot.md` 执行 `tw/runtime_cli.py route --entry {command} --workflow 8-stage --feature <任务名> --project-root <宿主绝对路径>`。仅当 plan 确认阶段 {num} 且 command 匹配时处理返回动作。出错即停，禁止进入旧流程。旧入口发现 `_tw` 即停止写入。

## 固定程序（逐步执行，不得跳步）

### Step 1 Gate Check
Read 本 plugin 的 `tw/protocols/gate-protocol.md` 与 `tw/protocols/state-protocol.md`，
执行 Gate Check 节（N={num}）：读 `.claude/workflows/.current` → `<feature>/state.json`，
四分支校验 `current_stage`。不满足 → 报告状态并停止。{gate_check_extra}

> 按 `tw/protocols/gate-protocol.md §3.1` 核对域包阶段实现与当前手册。状态写入延后至 Step 3 完成能力检查。

### Step 2 解析 profile（三级，多子系统+混合端支持）
在更新状态前执行 `python -I "<plugin>/tw/runtime_cli.py" resolve --project-root "<项目>" --workflow 8-stage --feature "<feature_name>" --legacy`。使用工具虚拟环境和绝对路径，以 `binding.pack` 选择清单，按 `sources.pack` 相对项目 `.claude/` 读取实际配置。歧义或配置错误时停止，不用根包兜底。
- 约定读取：混合子系统优先读「项目约定（<platform> 端）」小节，无则读平铺约定；
  同时读「项目现状偏差」小节（存量写法违反硬规则，新代码**不沿用**）
- 记录：`pack`、`paths`、`run`、`data_layer`、对应端「项目约定」「项目现状偏差」与
  「项目坑点表」；`kb`/`external_sync` 从仓库级 project_profile.md 读

### Step 3 加载域包
Read 本 plugin 的 `tw/packs/<pack>/pack.yaml`：确认 `stages."{num}".status == implemented`
（stub → 告警停止）；Read 其 `file` 指向的阶段指令（+ references/substeps 声明的附件）{step3_extra}；
先用 `tw/runtime_cli.py knowledge --project-root <宿主绝对路径> --pack <pack> --term <阶段关键词>` 检索域包经验，按返回行号核对原文。无匹配可扩读 `pitfalls.md`。保留项目坑点表和本轮必要证据。

### Step 4 执行阶段指令
按域包 stage{num} 指令执行{exec_notes}{step4_extra}

### Step 5 Exit Gate
按 gate-protocol.md 的 Exit Gate 节执行五步：
写产出物（pack.artifacts."{num}" 声明）→ 审查门{review_gate} → 更新 state.json
→ 坑点三层路由回写 → 刷新 dashboard.md + 运行 validate（非 strict）。

{closing}
"""

STAGES = {
    "1": dict(command="business-context", title="业务知识召回",
              triggers="触发：开发新模块前 / load business knowledge / 这个模块的业务规则是什么。",
              exec_notes="，分三段：\n\n"
                         "1. **召回**：先执行第 0 步「召回来源与范围确认」（强制前置确认门，见 "
                         "gate-protocol.md Step 2 阶段 1 特例）——列出 profile 实际值（`kb.path` 含 "
                         "none/失效情形、`paths` 存量代码检索范围、`data_layer` 概要），问用户有无额外材料"
                         "（PRD/需求文档/接口文档），回显被测模块/页面/功能点范围——manual 暂停等确认，"
                         "确认前不开始召回；非 manual 记 `review_needed=true` 按默认来源召回"
                         "（full-auto 产出须标注「召回范围未经用户确认」）。然后从 `profile.kb.path` "
                         "召回实体、规则、前置条件、页面流程；KB 路径只从 profile 读，禁止硬编码。\n"
                         "2. **完整性检查**：把依据分为 已确认 / DOM推断 / UNKNOWN / CONFLICT / "
                         "资料缺失；影响用例派生的实质缺口必须暂停问用户（第 4 步）。\n"
                         "3. **用例派生 + 审核**：按 `tw/protocols/case-expansion-protocol.md` §0.6 "
                         "派生正向/边界/负面用例（full/single），只从 confirmed/inferred 派生，"
                         "无依据不生成；派生后**暂停等用户逐条 keep/merge/delete/edit**"
                         "（第 6 步强制审核门）。\n\n"
                         "产出：`stage1_business.md` + `stage1_cases.md` + `stage1_cases.json`。\n"
                         "覆盖：召回来源与范围（已确认）、页面/操作/跳转条件/异常分支、"
                         "召回完整性清单、用例清单与审核记录。",
              review_gate="", next_hint="/tw:ui-test-data"),
    "2": dict(command="ui-test-data", title="数据准备",
              triggers="触发：准备测试数据 / 造数 / 这个用例要什么数据。",
              exec_notes="。数据分层与入口从 `profile.data_layer` 读；验证数据在被测端可见。"
                         "禁止把项目数据层实现硬编码进域包。",
              review_gate="", next_hint="/tw:ui-test-assertion"),
    "3": dict(command="ui-test-assertion", title="断言设计",
              triggers="触发：设计断言 / 这个流程要验证什么 / 断言走 UI 还是 DB。",
              exec_notes="。输出双格式：stage3_assertions.md（人读：覆盖模型/三路由/金字塔分析）"
                         "+ stage3_assertions.json（机器读：结构化断言清单，UI/DB/API 三路由）。"
                         "DB 断言通道从 `profile.data_layer.db_assert_channel` 读。"
                         "impl 只写验证语义+路由；未经真实页面/表结构核实的细节标注「待阶段 4 核实」，"
                         "不在本阶段拍板（防猜测）。",
              review_gate="（**强制**：写完断言清单暂停等用户确认）", next_hint="/tw:ui-test-case"),
    "4": dict(command="ui-test-case", title="用例开发",
              triggers="触发：写用例 / 开发 Page Object / 加测试。",
              exec_notes="。先完成域包指令声明的前置采集步骤（如 DOM/页面元素分级采集，若域包声明："
                         "缓存/存量命中免采、断言密集的新页面主动采集、其余延后标注），"
                         "并以已采集部分对照 stage3 断言——冲突必须登记修订，未采集部分显式延后"
                         "（标注待执行阶段核实），禁止静默按未经核实的 impl 实现；"
                         "4a 先出 stage4_plan.md（用例大纲：文件清单/方法设计/数据依赖）并暂停审查；"
                         "4b 审查通过后写 Page Object + 测试代码，记入 stage4_files.md。"
                         "**编码风格按三档优先级**：域包硬规则与 L0 协议（PO 边界/断言不得假绿）"
                         "不可被 profile「项目约定」覆盖（存量冲突记「项目现状偏差」，新代码不沿用）；"
                         "「项目约定」只定可变点（定位符风格/用例结构/命名规范/fixture/断言风格），"
                         "缺项或 greenfield → 按域包默认风格基线（该包 references 的 §0："
                         "playwright-python/ios-appium 为 page_object_guide.md，android-* 为 "
                         "app_page_guide.md）写并在 plan 里标「默认（§0）」；"
                         "不强加其他项目风格。",
              review_gate="（**强制**：plan 阶段暂停等用户确认）", next_hint="/tw:verify"),
    # 阶段 5（verify）：含失败回拨等特殊逻辑，通过占位符纳入生成器。
    # gate_check_extra / step3_extra / step4_extra / closing 四个片段必须保持为
    # 指向协议文件的指针（而非复述协议内容），以免模板基句变更时产生语义漂移。
    "5": dict(command="verify", title="本地验证",
              triggers="探查-修复循环（≤7 轮），失败回拨阶段 4。"
                       "触发：跑一下看看 / 验证改动 / verify / 用例写完了跑跑看。",
              exec_notes="（跑测试、失败时探查-修复循环 ≤7 轮）。",
              gate_check_extra="\n特别地，阶段 5 失败回拨后的重跑场景按协议进入"
                               "（见 gate-protocol.md「特殊分支（阶段 5）」）。",
              step3_extra="——substeps 在 Exit Gate 时执行，非随阶段指令一并读取",
              step4_extra="\n- 测试命令从 `profile.run.test_command` 取，不硬编码"
                          "\n- **强制从磁盘重读** `stage3_assertions.md/.json` 与 `stage4_plan.md`"
                          "（禁用对话记忆）"
                          "\n- 归因为定位符/断言不符且缺 DOM 事实 → 按域包指令**按需采集单页**"
                          "并写回 page_cache（若域包声明）再修；禁止猜着改定位符/断言"
                          "——阶段 4 分级采集延后的页面在此补事实",
              review_gate="（判定 human_intervention）",
              next_hint="/tw:ui-test-e2e",
              closing="全部通过：提示下一步 `/tw:ui-test-e2e`。\n"
                      "探查-修复循环用尽仍失败：按 gate-protocol.md「阶段 5 失败路径」处理"
                      "（状态置位与回拨由协议执行），提示 `/tw:ui-test-diagnosis`。"),
    "6": dict(command="ui-test-e2e", title="端到端集成",
              triggers="触发：全量回归 / E2E / 跑完整套件。",
              exec_notes="。编排器：引用域包内其余阶段文件（pack 内相对路径），完整环境启动 → "
                         "全量套件 → 报告生成（如 Allure）。运行命令从 profile.run 读。",
              review_gate="", next_hint="/tw:report"),
    "7": dict(command="report", title="开发汇报",
              triggers="触发：开发汇报 / 这个 feature 做完了总结一下。",
              exec_notes="。收集 4 项：完成了什么（文件清单）/ 测了什么（UI+DB+API 断言覆盖）/ "
                         "踩了什么坑（本 feature 三层回写清单）/ 待确认项；"
                         "汇总 state.json 中全部 `human_intervention=true` 的介入点。"
                         "若 `profile.external_sync` 有配置，按其 trigger 执行外部看板同步。",
              review_gate="", next_hint="/tw:wiki-feedback"),
    "8": dict(command="wiki-feedback", title="知识反哺",
              triggers="触发：反哺知识库 / 把新发现的写回 KB。",
              exec_notes="。按 `profile.kb.writeback` 模式（auto/manual/off）把本 feature 的业务新知识、"
                         "坑点写回 KB；KB 的 Ingest 流程遵循 KB 自身的 schema 约定。"
                         "无 KB（path=none）则产出记录说明后正常收尾。",
              review_gate="", next_hint="（工作流完成）"),
}


def render(num):
    s = dict(STAGES[num])
    s.setdefault("gate_check_extra", "")
    s.setdefault("step3_extra", "")
    s.setdefault("step4_extra", "")
    if "closing" not in s:
        s["closing"] = f"完成后提示下一步 `{s['next_hint']}`（状态推进由 Exit Gate Step 3 按协议执行）。"
    return TEMPLATE.format(num=num,
                           stack_agnostic="跨技术栈命令恒定，做法随域包而变", **s)


def check_refs(contents):
    """引用契约：渲染内容中出现的具体 tw/ 路径（.md/.yaml/.py）必须真实存在。

    <占位符> 路径（如 tw/packs/<pack>/pack.yaml）不以扩展名收尾，天然被正则跳过；
    裸文件名章节引用（如 gate-protocol.md「特殊分支」）不带 tw/ 前缀，不在此契约内。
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

    # 零耦合断言：8 阶段分发器不得出现录制工作流的状态目录/文件标识
    for num, content in rendered.items():
        for banned in ("record-workflows", "record_state"):
            if banned in content:
                print(f"  ✗ 隔离断言: 阶段 {num} 渲染内容含 {banned!r}（两工作流零耦合，禁止交叉引用）")
                drift = True

    # Check both the stage number and its owning directory before writing anything.
    for path in sorted(SKILLS_DIR.glob("*/SKILL.md")):
        for match in re.finditer(r"\[TW 阶段(\d+)\]", path.read_text(encoding="utf-8")):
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
                print(f"  ✓ 一致: {target.name} (阶段{num})")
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
