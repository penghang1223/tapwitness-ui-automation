# -*- coding: utf-8 -*-
"""validate_record_workflow.py — 录制驱动工作流状态机校验器

独立于 8 阶段工作流的 tw/tools/validate_workflow.py：不 import、不修改、不共享文件。
schema 依据 tw/workflows/record-driven/protocols/state-protocol.md。

用法：
  python validate_record_workflow.py --check-workflow
      校验工作流自身定义完整性（5 槽位 / 产出物 / pack_path 引用文件存在性 /
      W3R 能力对账：applies_to_packs ↔ 域包 auxiliary.record 双向 WARNING /
      W8 反向声明校验：域包录制子树下存在的 *.md 必须在 workflow.yaml 中声明；
      WARNING 级校验 --strict 均升级为失败）

  python validate_record_workflow.py --workflows-dir <项目>/.claude/record-workflows
      校验该目录下全部 feature 的 record_state.json

  python validate_record_workflow.py            # 默认按脚本位置推导（同 --check-workflow）
  --strict                                      # WARNING 也视为失败

校验内容：
  1. record_state.json schema（顶层字段、5 阶段键、status 枚举、human_intervention 规范）
  2. current_stage 与各阶段 status 的自洽性（含阶段 4/5 回拨 3）
  3. done 阶段的产出文件是否存在
  4. bypasses 与 skipped 阶段的对应关系
  5. .current 指针有效性
  6. dashboard.md 与实际 state 的一致性
  7. 3_case.rework_round 是否超过回拨上限（WARNING）
"""

import argparse
import json
import importlib
import re
import sys
from pathlib import Path, PurePosixPath

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# ---- 工作流定义位置 ----
WORKFLOW_DIR = Path(__file__).resolve().parents[1]          # .../record-driven
# tw/workflows/record-driven/tools/x.py -> parents[4] = plugin 根（含 tw/）
PLUGIN_ROOT = Path(__file__).resolve().parents[4]
WORKFLOW_YAML = WORKFLOW_DIR / "workflow.yaml"
sys.path.insert(0, str(PLUGIN_ROOT / "tw"))
from runtime.context import resolve
from runtime.contracts import load_yaml
from runtime.capability import audit_slots, stage_cli

policy = importlib.import_module("workflows.record-driven.policy")

STATUS_ENUM = {"pending", "in_progress", "done", "skipped", "failed"}
WORKFLOW_ID = "record-driven"

# 回拨上限：3_case.rework_round 超过此值时应已停止推进等人工介入
# （阶段 5 审核「需修」最多 2 轮；阶段 4 自身 7 轮修复用尽也会 +1 回拨，共用计数，故上限取 2）
REWORK_CAP = 2

errors = []
warnings = []


def err(feature, msg):
    errors.append(f"[{feature}] {msg}")


def warn(feature, msg):
    warnings.append(f"[{feature}] {msg}")


def parse_iso(value):
    """宽松校验 ISO-8601，返回是否合法。"""
    if not isinstance(value, str):
        return False
    try:
        from datetime import datetime
        datetime.fromisoformat(value)
        return True
    except ValueError:
        return False


def _sorted_stage_nums(stages):
    """数值阶段键升序返回；非数值键忽略（缺槽位由 W1 / 阶段键检查负责报错）。"""
    return sorted((k for k in stages if str(k).isdigit()), key=lambda x: int(str(x)))


STAGE_KEYS = list(json.loads((PLUGIN_ROOT / "tw" / policy.TEMPLATE).read_text(
    encoding="utf-8"))["stages"])
MAX_STAGE = len(STAGE_KEYS) + 1
FAILED_ALLOWED = ("4_run", "5_review")
STAGE_ARTIFACTS = dict(zip(STAGE_KEYS, [
    ["stage1_record.md"], ["stage2_cases.md", "stage2_cases.json"],
    ["stage3_plan.md", "stage3_files.md"], ["stage4_run.log"], ["stage5_review.md"],
]))

def load_workflow_def():
    """校验宿主时使用与定义自检相同的录制契约。"""
    data = load_yaml(WORKFLOW_YAML.read_text(encoding="utf-8"))
    wf = data
    policy.check_definition(wf)
    keys = [wf["stages"][str(i)]["key"] for i in range(1, policy.END)]
    files = {key: wf["artifacts"][str(i)] for i, key in enumerate(keys, 1)}
    return keys, files, policy.END, wf["failed_allowed"]


def validate_feature(feat_dir, stage_keys, artifacts, max_stage, failed_allowed, *, state_file=None):
    feature = feat_dir.name
    state_file = state_file or feat_dir / "record_state.json"
    try:
        state = json.loads((state_file).read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        err(feature, f"record_state.json 无法解析: {e}")
        return None
    except OSError as e:
        err(feature, f"无法读取 record_state.json: {e}")
        return None

    if not isinstance(state, dict):
        err(feature, "record_state.json 顶层不是对象")
        return None
    if "_tw" in state:
        err(feature, "试点状态请使用 runtime_cli.py validate")
        return None

    # ---- 顶层字段 ----
    for field in ("feature", "workflow", "created", "current_stage", "stages", "bypasses"):
        if field not in state:
            err(feature, f"缺顶层字段 {field}")

    if state.get("feature") != feature:
        err(feature, f"feature 字段 {state.get('feature')!r} 与目录名不一致")

    if state.get("workflow") != WORKFLOW_ID:
        err(feature, f"workflow 字段应为 {WORKFLOW_ID!r}，实际 {state.get('workflow')!r}"
                     "（状态文件可能不属于本工作流）")

    if not parse_iso(state.get("created")):
        err(feature, f"created 不是合法 ISO-8601: {state.get('created')!r}")

    cur = state.get("current_stage")
    if type(cur) is not int or not 1 <= cur <= max_stage:
        err(feature, f"current_stage 必须是 1..{max_stage} 的整数，实际 {cur!r}")

    if not isinstance(state.get("bypasses"), list):
        err(feature, "bypasses 必须是数组")

    mode = state.get("mode")
    if mode not in ("manual", "semi-auto", "full-auto"):
        err(feature, f"mode 非法: {mode!r}（期望 manual/semi-auto/full-auto）")

    # ---- 阶段键 ----
    stages = state.get("stages")
    if not isinstance(stages, dict):
        err(feature, "stages 不是对象")
        return state

    for key in stage_keys:
        if key not in stages:
            err(feature, f"缺阶段键 {key}")
    for key in stages:
        if key not in stage_keys:
            warn(feature, f"阶段键 {key} 不在 schema 中（多余键）")

    # ---- 逐阶段校验 ----
    for key in stage_keys:
        entry = stages.get(key)
        if not isinstance(entry, dict):
            err(feature, f"{key} 不是对象")
            continue
        if "review_needed" in entry and type(entry["review_needed"]) is not bool:
            err(feature, f"{key} review_needed 必须是布尔")
        status = entry.get("status")
        if not isinstance(status, str) or status not in STATUS_ENUM:
            err(feature, f"{key}.status 非法: {status!r}")
            continue

        if "human_intervention" not in entry:
            err(feature, f"{key} 缺 human_intervention 字段")
            continue
        hi = entry.get("human_intervention")
        if hi is not None and not isinstance(hi, bool):
            err(feature, f"{key}.human_intervention 必须为布尔或 null，实际 {hi!r}")

        if status in ("done", "skipped") and hi is None:
            err(feature, f"{key} 状态为 {status}，human_intervention 不能为 null")
        if status == "pending" and hi is not None:
            warn(feature, f"{key} 状态为 pending，human_intervention 应为 null")
        if hi is True and not entry.get("intervention_note"):
            err(feature, f"{key}.human_intervention=true 但缺 intervention_note")

        if status == "failed" and key not in failed_allowed:
            warn(feature, f"{key} 状态为 failed，但本工作流只允许 {failed_allowed} 出现 failed")

        if status == "in_progress" and not entry.get("started_at"):
            err(feature, f"{key} 状态为 in_progress 但缺 started_at")

    if any(not isinstance(stages.get(k), dict) for k in stage_keys):
        return None
    # ---- done 阶段的产出文件 ----
    for key in stage_keys:
        entry = stages.get(key) or {}
        if entry.get("status") == "done":
            for fname in artifacts.get(key, []):
                if not (feat_dir / fname).exists():
                    err(feature, f"{key} 已完成但缺产出文件 {fname}")

    # ---- 回拨轮次上限（协议规定超限应停止推进等人工介入）----
    rr = (stages.get("3_case") or {}).get("rework_round")
    if rr is not None:
        if type(rr) is not int or rr < 0:
            err(feature, f"3_case.rework_round 必须是非负整数，实际 {rr!r}")
        elif rr > REWORK_CAP:
            warn(feature, f"3_case.rework_round={rr} 已超过回拨上限 {REWORK_CAP}"
                         "——按协议此时应已停止推进、报警人工介入。"
                         "若人工已决定继续修复，忽略此警告")

    # ---- current_stage 自洽性 ----
    if type(cur) is int and 1 <= cur <= max_stage:
        first_unfinished = None
        for i, key in enumerate(stage_keys, start=1):
            st = (stages.get(key) or {}).get("status")
            if st not in ("done", "skipped"):
                first_unfinished = i
                break
        if first_unfinished is None:
            if cur != max_stage:
                err(feature, f"全部阶段已完成，current_stage 应为 {max_stage}，实际 {cur}")
        elif first_unfinished != cur:
            err(feature, f"状态不自洽，current_stage={cur} 与首个未完成阶段 {first_unfinished}（{stage_keys[first_unfinished - 1]}）不一致")

    # ---- bypasses 与 skipped 对账 ----
    bypasses = state["bypasses"] if isinstance(state.get("bypasses"), list) else []
    bypass_nums = set()
    for b in bypasses:
        if not isinstance(b, dict) or type(b.get("stage")) is not int:
            err(feature, "bypass.stage 非法，必须是整数")
        else:
            bypass_nums.add(b["stage"])
    skipped_nums = set()
    for i, key in enumerate(stage_keys, start=1):
        if (stages.get(key) or {}).get("status") == "skipped":
            skipped_nums.add(i)
    for num in skipped_nums - bypass_nums:
        warn(feature, f"阶段 {num} 状态为 skipped 但 bypasses 中无对应记录")
    for num in bypass_nums - skipped_nums:
        warn(feature, f"bypasses 中含阶段 {num}，但该阶段状态不是 skipped")
    for b in bypasses:
        if not isinstance(b, dict):
            continue
        if len(str(b.get("reason", ""))) < 5:
            err(feature, f"bypasses 中阶段 {b.get('stage')} 的 reason 少于 5 字符")
        if not parse_iso(b.get("timestamp")):
            warn(feature, f"bypasses 中阶段 {b.get('stage')} 的 timestamp 不合法: {b.get('timestamp')!r}")

    return state


def classify(state, stage_keys, max_stage):
    """按 state 分类：completed / in_progress / not_started。"""
    if not state or not isinstance(state.get("stages"), dict):
        return "in_progress"
    if state.get("current_stage") == max_stage:
        return "completed"
    statuses = [(state["stages"].get(k) or {}).get("status") for k in stage_keys]
    if all(s in ("done", "skipped") for s in statuses):
        return "completed"
    if all(s == "pending" for s in statuses):
        return "not_started"
    return "in_progress"


def check_current(states, workflows_dir):
    current_file = workflows_dir / ".current"
    if not current_file.exists():
        err(".current", ".claude/record-workflows/.current 不存在（skill Gate Check 依赖此指针）")
        return
    content = current_file.read_text(encoding="utf-8").strip()
    if content not in states:
        err(".current", f"指针 {content!r} 对应的功能目录不存在")


def check_dashboard(states, workflows_dir, stage_keys, max_stage):
    dash = workflows_dir / "dashboard.md"
    if not dash.exists():
        err("dashboard", "dashboard.md 不存在")
        return
    text = dash.read_text(encoding="utf-8")

    actual = {"completed": [], "in_progress": [], "not_started": []}
    for name, state in states.items():
        actual[classify(state, stage_keys, max_stage)].append(name)

    m = re.search(r"\*\*(\d+)\s*/\s*(\d+)\s*完成\*\*\s*\|\s*\*\*(\d+)\s*进行中\*\*\s*\|\s*\*\*(\d+)\s*未启动\*\*", text)
    if m:
        done_n, total_n, prog_n, unstarted_n = (int(m.group(i)) for i in range(1, 5))
        if done_n != len(actual["completed"]):
            warn("dashboard", f"头部已完成={done_n}，state 实际 {len(actual['completed'])}")
        if prog_n != len(actual["in_progress"]):
            warn("dashboard", f"头部进行中={prog_n}，state 实际 {len(actual['in_progress'])}")
        if unstarted_n != len(actual["not_started"]):
            warn("dashboard", f"头部未启动={unstarted_n}，state 实际 {len(actual['not_started'])}")
        if total_n != len(states):
            warn("dashboard", f"头部总计={total_n}，实际功能数 {len(states)}")
    else:
        warn("dashboard", "头部统计行格式无法解析（期望：**X / N 完成** | **Y 进行中** | **Z 未启动**；"
             "dashboard 由 Exit Gate 机器生成，格式见 templates/dashboard.md）")

    for name in states:
        if name not in text:
            warn("dashboard", f"功能 {name} 未在 dashboard.md 中登记")


def _pack_auxiliary(pack):
    """读 tw/packs/<pack>/pack.yaml 的 auxiliary 映射；缺包/解析失败返回 None。"""
    manifest = PLUGIN_ROOT / "tw" / "packs" / pack / "pack.yaml"
    if not manifest.exists():
        return None
    try:
        import yaml
        data = yaml.safe_load(manifest.read_text(encoding="utf-8")) or {}
    except Exception:
        return None
    aux = data.get("auxiliary")
    return aux if isinstance(aux, dict) else {}


def check_workflow_def(strict=False):
    """校验工作流自身定义完整性。"""
    print(f"[INFO] 校验工作流定义: {WORKFLOW_YAML}")
    if not WORKFLOW_YAML.exists():
        print(f"  ✗ 缺 workflow.yaml: {WORKFLOW_YAML}")
        return False
    try:
        data = load_yaml(WORKFLOW_YAML.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("工作流清单顶层不是映射")
        wf = data
        if not isinstance(wf.get("stages"), dict) or not isinstance(wf.get("artifacts"), dict):
            raise ValueError("stages 与 artifacts 均须为对象")
        try:
            policy.check_definition(wf)
        except ValueError as contract_error:
            print("  ✗ " + str(contract_error))
            return False
    except Exception as e:
        print(f"  ✗ 无法解析 workflow.yaml: {e}")
        return False
    # 空文件已被 or {} 兜底（workflow_id/W1 会报 FAIL）；列表/标量顶层须干净 FAIL 而非崩溃
    if not isinstance(wf, dict):
        print(f"  ✗ workflow.yaml 顶层不是映射（{type(wf).__name__}，列表/标量；应为 key: value 结构）")
        return False

    ok = True
    warned = False  # WARNING 级问题（W3R 能力对账 / W8 反向声明）；--strict 时升级为失败

    if wf.get("workflow_id") != WORKFLOW_ID:
        print(f"  ✗ workflow_id 应为 {WORKFLOW_ID!r}，实际 {wf.get('workflow_id')!r}")
        ok = False

    stages = wf.get("stages") or {}
    if not isinstance(stages, dict):
        print(f"  ✗ W1: stages 不是映射: {type(stages).__name__}")
        return False
    # W1: 5 个槽位齐全且 status 合法
    for num in range(1, 6):
        entry = stages.get(str(num))
        if not entry:
            print(f"  ✗ W1: 缺阶段槽位 {num}")
            ok = False
            continue
        if not isinstance(entry, dict):
            print(f"  ✗ W1: 阶段 {num} 槽位不是映射: {type(entry).__name__}")
            ok = False
            continue
        if entry.get("status") not in ("implemented", "stub"):
            print(f"  ✗ W1: 阶段 {num} status 非法: {entry.get('status')!r}")
            ok = False
        for field in ("key", "name", "command", "pack_path"):
            if not entry.get(field):
                print(f"  ✗ W1: 阶段 {num} 缺字段 {field}")
                ok = False
    # W2: 产出物与槽位键对应
    artifacts = wf.get("artifacts") or {}
    for num in range(1, 6):
        if str(num) not in artifacts:
            print(f"  ✗ W2: artifacts 缺阶段 {num}")
            ok = False
    # W3: pack_path 引用的文件在声明域包内存在
    packs = wf.get("applies_to_packs") or []
    if not packs:
        print("  ✗ W3: 未声明 applies_to_packs")
        ok = False
    for pack in packs:
        pack_dir = PLUGIN_ROOT / "tw" / "packs" / pack
        if not pack_dir.is_dir():
            print(f"  ✗ W3: 域包不存在: {pack_dir}")
            ok = False
            continue
        for problem in audit_slots(pack_dir, wf, "pack_path", STAGE_ARTIFACTS):
            print("  ✗ W3: " + problem)
            ok = False
    # W3R（能力对账，WARNING）：applies_to_packs ↔ 域包 auxiliary.record 双向对账。
    # 正向：适用域包必须声明 record 能力（阶段 1 后处理委托域包录制实现文档）；
    # 反向：声明了 record 的域包应接入 applies_to_packs（否则能力闲置）。
    # 双向仅告警不报错：允许"先实现录制工具、后接入工作流"的中间态（如 ios 规划中）。
    for pack in packs:
        aux = _pack_auxiliary(pack)
        if aux is not None and "record" not in aux:
            print(f"  ⚠ W3R: {pack} 在 applies_to_packs 中，但其 pack.yaml auxiliary 未声明 record 能力")
            warned = True
    packs_root = PLUGIN_ROOT / "tw" / "packs"
    if packs_root.is_dir():
        for d in sorted(packs_root.iterdir()):
            if d.is_dir() and d.name not in packs:
                aux = _pack_auxiliary(d.name)
                if aux and "record" in aux:
                    print(f"  ⚠ W3R: {d.name} 声明了 auxiliary.record，但不在 applies_to_packs 中（录制能力闲置）")
                    warned = True
    # W4: 回拨目标合法
    for src, dst in (wf.get("rollback") or {}).items():
        if not (1 <= int(dst) < int(src) <= 5):
            print(f"  ✗ W4: 回拨规则非法: {src} -> {dst}")
            ok = False
    # W5: failed_allowed 的键存在于槽位
    keys = {(stages.get(str(n)) or {}).get("key") for n in range(1, 6)}
    for k in (wf.get("failed_allowed") or []):
        if k not in keys:
            print(f"  ✗ W5: failed_allowed 中的 {k} 不是有效阶段键")
            ok = False
    # W6: pause_points 合法
    for p in (wf.get("pause_points") or []):
        if not 1 <= int(p) <= 5:
            print(f"  ✗ W6: pause_points 中 {p} 越界")
            ok = False
    # W7: 协议与模板文件存在
    for rel in ("protocols/state-protocol.md", "protocols/gate-protocol.md",
                "templates/record_state.json", "templates/dashboard.md"):
        if not (WORKFLOW_DIR / rel).exists():
            print(f"  ✗ W7: 缺文件 {rel}")
            ok = False
    # W8（反向声明校验）：applies_to_packs 域包的录制子树下存在的 *.md
    # 必须在 workflow.yaml 中声明（pack_path/references）。WARNING 级，--strict 升级为失败。
    # 注：references 允许是包根相对路径（复用 8 阶段域包 references，见 stage 3），
    # 声明集合按归一化字符串精确比对，子树外路径不会误匹配子树内文件。
    declared_rel = set()
    for num in _sorted_stage_nums(stages):
        entry = stages[num] or {}
        if not isinstance(entry, dict):
            continue  # W1 已报错
        for rel in [entry.get("pack_path")] + list(entry.get("references") or []):
            if rel:
                # PurePosixPath 消 ./ 前缀，与 W3 存在性语义（pathlib 吸收 ./）一致，
                # 避免「W3 通过但 W8 误报未声明」的声明漂移（扫描侧 as_posix() 恒不含 ./）
                declared_rel.add(str(PurePosixPath(str(rel).replace("\\", "/"))))
    for pack in packs:
        pack_dir = PLUGIN_ROOT / "tw" / "packs" / pack
        subtree = pack_dir / "workflows" / WORKFLOW_ID
        if not subtree.is_dir():
            continue  # 子树缺失已由 W3（pack_path 文件不存在）报错，此处不重复告警
        for f in sorted(subtree.rglob("*.md")):
            rel = f.relative_to(pack_dir).as_posix()
            if rel not in declared_rel:
                print(f"  ⚠ W8: 文件存在但 workflow.yaml 未声明: {pack}/{rel}"
                      "（在 stages.*.pack_path/references 中声明，或删除该文件）")
                warned = True
    hard_fail = not ok  # W1-W7 硬错误
    if strict and warned:
        ok = False

    if not ok:
        if hard_fail:
            print("结果：FAIL")
        else:
            print("结果：FAIL --strict（存在 W3R/W8 WARNING）")
        return False
    print("结果：PASS" + ("（含 WARNING，不阻断）" if warned else ""))
    return True


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="录制驱动工作流状态机校验")
    parser.add_argument("--workflows-dir", help=".claude/record-workflows 目录")
    parser.add_argument("--feature", help="要求指定任务在扫描结果中")
    parser.add_argument("--profile", type=Path, help="宿主根配置，按每个任务选择录制域包")
    parser.add_argument("--check-workflow", action="store_true",
                        help="只校验工作流自身定义（默认行为）")
    parser.add_argument("--strict", action="store_true", help="WARNING 也视为失败")
    parser.add_argument("--check-stage", type=Path, metavar="PACK_DIR", help="仅检查具名阶段与引用")
    parser.add_argument("--stage", type=int)
    args = parser.parse_args()
    if args.check_stage is not None or args.stage is not None:
        if args.check_stage is None or not args.stage:
            parser.error("请同时提供 --check-stage 和 --stage")
        return stage_cli(args.check_stage, args.stage, WORKFLOW_YAML)

    if (args.feature or args.profile) and (args.check_workflow or not args.workflows_dir):
        parser.error("--feature 或 --profile 须与 --workflows-dir 一起用于宿主校验")
    if args.check_workflow or not args.workflows_dir:
        return 0 if check_workflow_def(strict=args.strict) else 1

    try:
        stage_keys, artifacts, max_stage, failed_allowed = load_workflow_def()
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(f"[ERROR] 录制定义无效: {exc}")
        return 1

    workflows_dir = Path(args.workflows_dir).resolve()
    print(f"[INFO] 宿主录制目录: {workflows_dir}")
    if not workflows_dir.is_dir():
        print(f"[ERROR] 工作流目录不存在: {workflows_dir}")
        return 1

    states = {}
    skipped_dirs = []
    for feat_dir in sorted(workflows_dir.iterdir()):
        if not feat_dir.is_dir() or feat_dir.name.startswith("_"):
            continue
        if not (feat_dir / "record_state.json").exists():
            skipped_dirs.append(feat_dir.name)
            continue
        state = validate_feature(feat_dir, stage_keys, artifacts, max_stage, failed_allowed)
        if args.profile and state:
            try:
                context = resolve(PLUGIN_ROOT / "tw", args.profile.resolve(), policy, state)
                print(f"[INFO] {feat_dir.name} -> {context.binding['pack']} ({context.sources['pack']})")
            except (OSError, ValueError, TypeError, KeyError) as exc:
                err(feat_dir.name, f"无法确定本任务配置: {exc}")
        states[feat_dir.name] = state

    if args.feature and args.feature not in states:
        err(args.feature, "指定任务未命中")
    if states or skipped_dirs or (workflows_dir / ".current").exists():
        check_current(states, workflows_dir)
        check_dashboard(states, workflows_dir, stage_keys, max_stage)

    if skipped_dirs:
        print(f"[INFO] 无 record_state.json 的目录（未校验）: {', '.join(skipped_dirs)}")
    print(f"[INFO] 共校验 {len(states)} 个录制工作流功能\n")

    if warnings:
        print(f"===== WARNING ({len(warnings)}) =====")
        for w in warnings:
            print(f"  ⚠ {w}")
        print()
    if errors:
        print(f"===== ERROR ({len(errors)}) =====")
        for e in errors:
            print(f"  ✗ {e}")
        print()

    if errors:
        print(f"FAIL：{len(errors)} error / {len(warnings)} warning")
        return 1
    if args.strict and warnings:
        print(f"结果：FAIL --strict（{len(warnings)} warning）")
        return 1
    print(f"结果：PASS（{len(warnings)} warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
