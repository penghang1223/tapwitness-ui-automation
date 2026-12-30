# -*- coding: utf-8 -*-
"""TW 工作流状态机校验脚本 v2（参数化版）

常规校验从宿主目录读取任务。自检模式不依赖宿主。
  --workflows-dir <path>   指定 .claude/workflows 目录（默认当前目录下 .claude/workflows）
  --feature <name>        核对指定任务确实在扫描结果中，仍检查整个看板
  --profile <path>         项目 profile 路径；读取 pack 字段，用 plugin 内对应域包
                           pack.yaml 的 artifacts 覆盖内置产出清单；
                           另校验 frontmatter subsystems 注册表 ↔ profiles/ 文件一致性
  --pack-manifest <path>   直接指定 pack.yaml 覆盖产出清单（优先于 --profile）
  --check-pack [pack_dir]  只校验域包自身完整性（C1/C2/C5 正向 + C2R 反向：
                           stages/references/tools 下存在的 .md 必须在 pack.yaml
                           中声明；C2R 为 WARNING，--strict 升级为失败），不校验 feature
  --check-profile-contract 只校验 profile 字段契约：skills/域包/协议/工作流中消费的
                           `<section>.<field>`（run/paths/kb/data_layer/...）必须在
                           两个 profile 模板 frontmatter 中有定义（防 base_url 类漂移）
  --check-dump-contract    只校验 dump 产物落盘契约：tw/protocols/dump-artifact-protocol.md
                           存在、各域包 dump-page 实现均引用它、全域无裸 dump 文件名
                           （防"同一份文件三套位置口径"类漂移）
  --strict                 WARNING 也视为失败（与 v1 相同语义）

校验内容（与 v1 相同）：
  1. state.json schema（顶层字段、8 阶段键、status 枚举、human_intervention 规范）
  2. current_stage 与各阶段 status 的自洽性（含阶段 5 failed 回拨 4）
  3. done 阶段的产出文件是否存在
  4. bypasses 与 skipped 阶段的对应关系
  5. .current 指针有效性
  6. dashboard.md 与实际 state.json 的一致性
"""

import argparse
import json
import re
import sys
from pathlib import Path, PurePosixPath

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# ---- 内置默认（= v1 硬编码，schema 冻结）----
STAGE_KEYS = [
    "1_business", "2_data", "3_assertion", "4_case",
    "5_verify", "6_e2e", "7_report", "8_kb_feedback",
]
STATUS_ENUM = {"pending", "in_progress", "done", "skipped", "failed"}
DEFAULT_ARTIFACTS = {
    "1_business": ["stage1_business.md", "stage1_cases.md", "stage1_cases.json"],
    "2_data": ["stage2_data.md"],
    "3_assertion": ["stage3_assertions.md", "stage3_assertions.json"],
    "4_case": ["stage4_plan.md", "stage4_files.md"],
    "5_verify": ["stage5_verify.log"],
    "6_e2e": ["stage6_e2e.md"],
    "7_report": ["stage7_report.md"],
    "8_kb_feedback": ["stage8_kb_feedback.md"],
}

PLUGIN_ROOT = Path(__file__).resolve().parent.parent.parent  # tw/tools/x.py -> plugin 根
sys.path.insert(0, str(PLUGIN_ROOT / "tw"))
from runtime.context import check_version, frontmatter, pack_info, resolve, validate_slots
from runtime.contracts import load_yaml
from runtime.capability import audit_slots, stage_cli
from runtime.store import is_relative_to
from workflows.standard import policy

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


def load_pack_artifacts(pack_manifest_path):
    """显式指定的清单无效时禁止回退到默认产物。"""
    try:
        data = load_yaml(Path(pack_manifest_path).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("域包产物清单必须为对象")
        manifest = data
        check_version(manifest, "pack")
        validate_slots(manifest, len(STAGE_KEYS), "file")
        return {key: manifest["artifacts"][str(i)] for i, key in enumerate(STAGE_KEYS, 1)}
    except (OSError, ValueError, TypeError) as exc:
        err("pack", str(exc))
        return None


def validate_feature(feat_dir, artifacts, profile=None, *, state_file=None):
    feature = feat_dir.name
    state_file = state_file or feat_dir / "state.json"
    try:
        state = json.loads((state_file).read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError, OSError) as e:
        err(feature, f"state.json 无法解析: {e}")
        return None

    if not isinstance(state, dict):
        err(feature, "state.json 顶层不是对象")
        return None
    if "_tw" in state:
        err(feature, "试点状态请使用 runtime_cli.py validate")
        return None
    if profile:
        try:
            context = resolve(PLUGIN_ROOT / "tw", profile, policy, state)
            artifacts = {key: context.definition["artifacts"][str(i)]
                         for i, key in enumerate(STAGE_KEYS, 1)}
            print(f"[INFO] {feature} -> {context.binding['pack']} ({context.sources['pack']})")
        except (OSError, ValueError, TypeError, KeyError) as exc:
            err(feature, f"无法确定本任务配置: {exc}")
            return None
    # ---- 顶层字段 ----
    for field in ("feature", "created", "current_stage", "stages", "bypasses"):
        if field not in state:
            err(feature, f"缺顶层字段 {field}")
    if state.get("feature") != feature:
        err(feature, f"feature 字段 '{state.get('feature')}' 与目录名不一致")
    if not parse_iso(state.get("created", "")):
        err(feature, f"created 不是合法 ISO-8601: {state.get('created')!r}")
    if state.get("mode", "manual") not in ("manual", "semi-auto", "full-auto"):
        err(feature, f"mode 非法: {state.get('mode')!r}")
    current_stage = state.get("current_stage")
    if type(current_stage) is not int or not 1 <= current_stage <= 9:
        err(feature, f"current_stage 非法: {current_stage!r}（应为 1-9 整数）")
        current_stage = None
    if not isinstance(state.get("bypasses"), list):
        err(feature, "bypasses 不是数组")

    stages = state.get("stages")
    if not isinstance(stages, dict):
        err(feature, "stages 不是对象")
        return state

    # ---- 8 阶段键 ----
    missing = [k for k in STAGE_KEYS if k not in stages]
    extra = [k for k in stages if k not in STAGE_KEYS]
    if missing:
        err(feature, f"缺阶段键: {missing}")
    if extra:
        warn(feature, f"schema 外阶段键: {extra}")

    # ---- 每阶段校验 ----
    for key in STAGE_KEYS:
        st = stages.get(key)
        if not isinstance(st, dict):
            err(feature, f"{key} 不是对象")
            continue
        if "review_needed" in st and type(st["review_needed"]) is not bool:
            err(feature, f"{key} review_needed 必须是布尔")
        status = st.get("status")
        if not isinstance(status, str) or status not in STATUS_ENUM:
            err(feature, f"{key} status 非法: {status!r}")
            continue
        if "human_intervention" not in st:
            err(feature, f"{key} 缺 human_intervention 字段")
            hi = "MISSING"
        else:
            hi = st["human_intervention"]
            if hi is not None and type(hi) is not bool:
                err(feature, f"{key} human_intervention 必须为布尔或 null，拒绝字符串和数字: {hi!r}")
        if hi != "MISSING":
            if status in ("done", "skipped") and hi is None:
                err(feature, f"{key} status={status} 但 human_intervention=null（已执行阶段必须记录 true/false）")
            if status == "pending" and hi is not None:
                warn(feature, f"{key} status=pending 但 human_intervention={hi!r}（未执行应为 null）")
            if hi is True and not str(st.get("intervention_note") or "").strip():
                err(feature, f"{key} human_intervention=true 但缺 intervention_note")
        if status == "failed" and key != "5_verify":
            warn(feature, f"{key} status=failed（仅 5_verify 预期会出现 failed）")

    if any(not isinstance(stages.get(k), dict) for k in STAGE_KEYS):
        return None
    # ---- done 阶段产出文件 ----
    # 严重度说明：done 但产出缺失在本校验器是 WARNING（非 ERROR）——8 阶段存在存量
    # feature 且产出清单历经多轮演进（历史欠账），升 ERROR 会阻断所有存量项目的
    # Exit Gate Step 5 校验；录制驱动校验器零存量数据，同场景为 ERROR。差异是故意的，勿"修平"。
    for key in STAGE_KEYS:
        st = stages.get(key)
        if isinstance(st, dict) and st.get("status") == "done":
            for fname in artifacts[key]:
                if not (feat_dir / fname).exists():
                    warn(feature, f"{key}=done 但产出缺失: {fname}")

    # ---- current_stage 自洽 ----
    if current_stage is not None:
        statuses = {k: (stages.get(k) or {}).get("status") for k in STAGE_KEYS}
        first_unfinished = next(
            (i + 1 for i, k in enumerate(STAGE_KEYS)
             if statuses[k] not in ("done", "skipped")),
            9,
        )
        # 特殊路径：阶段 5 failed 时 current_stage 回拨到 4
        if (statuses["5_verify"] == "failed" and first_unfinished == 5
                and state.get("mode", "manual") != "full-auto"):
            first_unfinished = 4
        if current_stage != first_unfinished:
            err(feature, f"current_stage={current_stage} 与阶段状态不自洽（应为 {first_unfinished}）")

    # ---- bypasses ↔ skipped ----
    bypass_stages = set()
    for i, bp in enumerate(state["bypasses"] if isinstance(state.get("bypasses"), list) else []):
        if not isinstance(bp, dict):
            err(feature, f"bypasses[{i}] 不是对象")
            continue
        s = bp.get("stage")
        if type(s) is not int:
            err(feature, f"bypass.stage 非法，bypasses[{i}].stage 应为整数，实际 {s!r}")
        else:
            bypass_stages.add(s)
        reason = str(bp.get("reason") or "")
        if len(reason.strip()) < 5:
            err(feature, f"bypasses[{i}].reason 缺失或少于 5 字符")
    skipped_nums = {
        int(k.split("_")[0]) for k in STAGE_KEYS
        if (stages.get(k) or {}).get("status") == "skipped"
    }
    for n in sorted(skipped_nums - bypass_stages):
        err(feature, f"阶段 {n}=skipped 但无 bypasses 记录")
    for n in sorted(bypass_stages - skipped_nums):
        warn(feature, f"bypass 记录阶段 {n} 但对应阶段状态不是 skipped")

    return state


def classify(state):
    """按 state.json 分类：completed / in_progress / not_started。"""
    if not state or not isinstance(state.get("stages"), dict):
        return "in_progress"
    if state.get("current_stage") == 9:
        return "completed"
    statuses = [(state["stages"].get(k) or {}).get("status") for k in STAGE_KEYS]
    if all(s in ("done", "skipped") for s in statuses):
        return "completed"
    if all(s == "pending" for s in statuses):
        return "not_started"
    return "in_progress"


def check_current(states, workflows_dir):
    current_file = workflows_dir / ".current"
    if not current_file.exists():
        err(".current", ".claude/workflows/.current 不存在（skill Gate Check 依赖此指针）")
        return
    content = current_file.read_text(encoding="utf-8").strip()
    if content not in states:
        err(".current", f"指针 {content!r} 对应的功能目录不存在")


def check_dashboard(states, workflows_dir):
    dash = workflows_dir / "dashboard.md"
    if not dash.exists():
        err("dashboard", "dashboard.md 不存在")
        return
    text = dash.read_text(encoding="utf-8")

    actual = {"completed": [], "in_progress": [], "not_started": []}
    for name, state in states.items():
        actual[classify(state)].append(name)

    # 头部计数：**X / N 完成** | **Y 进行中** | **Z 未启动**
    m = re.search(r"\*\*(\d+)\s*/\s*(\d+)\s*完成\*\*\s*\|\s*\*\*(\d+)\s*进行中\*\*\s*\|\s*\*\*(\d+)\s*未启动\*\*", text)
    if m:
        done_n, total_n, prog_n, unstarted_n = (int(m.group(i)) for i in range(1, 5))
        if done_n != len(actual["completed"]):
            warn("dashboard", f"头部已完成={done_n}，state.json 实际 {len(actual['completed'])}")
        if prog_n != len(actual["in_progress"]):
            warn("dashboard", f"头部进行中={prog_n}，state.json 实际 {len(actual['in_progress'])}")
        if unstarted_n != len(actual["not_started"]):
            warn("dashboard", f"头部未启动={unstarted_n}，state.json 实际 {len(actual['not_started'])}")
        if total_n != len(states):
            warn("dashboard", f"头部总计={total_n}，实际功能数 {len(states)}")
    else:
        warn("dashboard", "头部统计行格式无法解析（期望：**X / N 完成** | **Y 进行中** | **Z 未启动**；"
             "dashboard 由 Exit Gate 机器生成，格式见 state-protocol §6）")

    # 每个功能至少在 dashboard 中出现一次
    for name in states:
        if name not in text:
            warn("dashboard", f"功能 {name} 未在 dashboard.md 中登记")
    if "_template" in text:
        warn("dashboard", "_template 被当作功能登记进 dashboard（它是模板，不应计数）")


# ---- 域包自检（--check-pack，约束 C1/C2/C5 正向 + C2R 反向）----

# C2R 反向校验扫描范围：这些目录下的 *.md 都应在 pack.yaml 中有声明。
# 新增顶层内容目录必须显式登记进 PACK_SCAN_DIRS（或 PACK_EXEMPT_DIRS），
# 否则 C2R 会告警「未纳入扫描范围」，防止静默逃逸。
PACK_SCAN_DIRS = ("stages", "references", "tools")
# 豁免顶层目录：workflows/ 录制子树由 validate_record_workflow.py --check-workflow 的 W8 反向校验覆盖
PACK_EXEMPT_DIRS = {"workflows"}


def _declared_pack_files(manifest):
    """收集 pack.yaml 声明的全部文件相对路径（stages/auxiliary/pitfalls/kb），正斜杠规范化。

    含 stub 槽位的声明（stub 的 file 可以先行声明）；C2 正向只查 implemented，
    C2R 反向的「已声明集合」取全部，避免 stub 引用被误报为未声明。
    """
    declared = set()

    def add(p):
        if isinstance(p, str) and p.strip():
            # PurePosixPath 消 ./ 前缀，与 C2 存在性语义（pathlib 吸收 ./）一致，
            # 避免带 ./ 的声明被 C2R 误报「未声明」
            declared.add(str(PurePosixPath(p.strip().replace("\\", "/"))))

    for entry in (manifest.get("stages") or {}).values():
        if not isinstance(entry, dict):
            continue
        add(entry.get("file"))
        for f in (entry.get("references") or []):
            add(f)
        for f in (entry.get("substeps") or []):
            add(f)
    for entry in (manifest.get("auxiliary") or {}).values():
        if isinstance(entry, dict):
            add(entry.get("file"))
    add(manifest.get("pitfalls"))
    kb = manifest.get("kb") or {}
    if isinstance(kb, dict):
        add(kb.get("recall_protocol"))
        add(kb.get("writeback_protocol"))
    return declared


def _undeclared_pack_files(pack_dir, manifest):
    """C2R：返回 PACK_SCAN_DIRS 下存在、但 pack.yaml 未声明的 *.md（正斜杠相对路径）。"""
    declared = _declared_pack_files(manifest)
    undeclared = []
    for d in PACK_SCAN_DIRS:
        sub = pack_dir / d
        if not sub.is_dir():
            continue
        for f in sorted(sub.rglob("*.md")):
            rel = f.relative_to(pack_dir).as_posix()
            if rel not in declared:
                undeclared.append(rel)
    return undeclared


def _uncovered_dirs(pack_dir):
    """返回未纳入 C2R 扫描范围、也未豁免的顶层目录名（防新增目录静默逃逸）。"""
    return [d.name for d in sorted(pack_dir.iterdir())
            if d.is_dir() and d.name not in PACK_SCAN_DIRS
            and d.name not in PACK_EXEMPT_DIRS]


def check_pack(pack_dir, strict=False):
    pack_dir = Path(pack_dir)
    ok = True
    manifest_path = pack_dir / "pack.yaml"
    if not manifest_path.exists():
        print(f"  ✗ 缺 pack.yaml: {pack_dir}")
        return False
    try:
        manifest = load_yaml(manifest_path.read_text(encoding="utf-8"))
        check_version(manifest, "pack")
        problems = audit_slots(pack_dir, manifest, "file", DEFAULT_ARTIFACTS)
        recall = manifest.get("kb", {}).get("recall_protocol")
        if recall and (not isinstance(recall, str)
                       or not is_relative_to((pack_dir / recall).resolve(), pack_dir.resolve())
                       or not (pack_dir / recall).is_file()):
            problems.append("kb.recall_protocol 必须是域包内文件")
        for issue in problems:
            print("  ✗ " + issue)
        if problems:
            return False
        validate_slots(manifest, len(STAGE_KEYS), "file", allow_stub=True)
    except Exception as e:
        print(f"  ✗ pack.yaml 解析失败: {e}")
        return False
    # 空文件（None）/顶层为列表、标量：safe_load 不抛异常，须干净 FAIL 而非 AttributeError 崩溃
    if not isinstance(manifest, dict):
        print(f"  ✗ pack.yaml 顶层不是映射（{type(manifest).__name__}，空文件/列表/标量；应为 key: value 结构）")
        return False

    # C1: 8 槽位必须全部声明，status ∈ implemented|stub
    stages = manifest.get("stages") or {}
    if not isinstance(stages, dict):
        print(f"  ✗ C1: stages 不是映射: {type(stages).__name__}")
        return False
    for num in range(1, 9):
        entry = stages.get(str(num))
        if not entry:
            print(f"  ✗ C1: 缺阶段槽位 {num}")
            ok = False
            continue
        if not isinstance(entry, dict):
            print(f"  ✗ C1: 阶段 {num} 槽位不是映射: {type(entry).__name__}")
            ok = False
            continue
        if entry.get("status") not in ("implemented", "stub"):
            print(f"  ✗ C1: 阶段 {num} status 非法: {entry.get('status')!r}")
            ok = False
        # C2: implemented 槽位引用的 file 必须存在
        if entry.get("status") == "implemented":
            for f in [entry.get("file")] + list(entry.get("references") or []) + list(entry.get("substeps") or []):
                if f and not (pack_dir / f).exists():
                    print(f"  ✗ C2: 阶段 {num} 引用文件不存在: {f}")
                    ok = False
    # C2（扩展）: auxiliary 能力声明也是引用契约——file 必须存在。
    # 能力键是 skills 与域包间的门控约定（skills 按键存在性判断可用性，不硬编码域包白名单）
    auxiliary = manifest.get("auxiliary") or {}
    if not isinstance(auxiliary, dict):
        print(f"  ✗ C2: auxiliary 不是映射: {type(auxiliary).__name__}")
        ok = False
        auxiliary = {}
    for name, entry in sorted(auxiliary.items()):
        f = entry.get("file") if isinstance(entry, dict) else None
        if not f:
            print(f"  ✗ C2: auxiliary.{name} 缺 file 字段")
            ok = False
        elif not (pack_dir / f).exists():
            print(f"  ✗ C2: auxiliary.{name} 引用文件不存在: {f}")
            ok = False
    # C5: pitfalls.md 必须存在
    pitfalls = manifest.get("pitfalls", "pitfalls.md")
    if not isinstance(pitfalls, str):
        print(f"  ✗ C5: pitfalls 字段不是字符串: {type(pitfalls).__name__}")
        ok = False
    elif not (pack_dir / pitfalls).exists():
        print(f"  ✗ C5: 缺坑点文件: {pitfalls}")
        ok = False
    # C2R（反向）：存在的 *.md 必须已声明。WARNING 级；--strict 升级为失败。
    undeclared = _undeclared_pack_files(pack_dir, manifest)
    for rel in undeclared:
        print(f"  ⚠ C2R: 文件存在但 pack.yaml 未声明: {rel}"
              "（在 stages/auxiliary/kb 中声明，或删除该文件）")
    uncovered = _uncovered_dirs(pack_dir)
    for name in uncovered:
        print(f"  ⚠ C2R: 顶层目录 {name}/ 未纳入反向校验扫描范围"
              "（登记进 PACK_SCAN_DIRS 或 PACK_EXEMPT_DIRS）")
    n_warn = len(undeclared) + len(uncovered)
    if strict and n_warn:
        ok = False
    if ok:
        note = f"，另有 {n_warn} 条 C2R WARNING" if n_warn else ""
        print(f"  ✓ 域包自检通过: {manifest.get('pack_id')}（8 槽位齐全、引用完整、pitfalls 存在{note}）")
    return ok


# ---- profile 字段契约自检（--check-profile-contract）----

PROFILE_SECTIONS = ("run", "paths", "kb", "data_layer", "feedback_channel",
                    "dashboard", "external_sync", "subsystems", "frontend")
FIELD_REF_RE = re.compile(
    r"\b(" + "|".join(PROFILE_SECTIONS) + r")\.([a-zA-Z_][a-zA-Z0-9_]*)")
# "dashboard.md" 之类文件名不是字段引用，排除常见扩展名
NON_FIELD_WORDS = {"md", "py", "json", "yaml", "yml", "log", "ini",
                   "txt", "html", "png", "css", "js", "ts"}


def parse_frontmatter(path):
    """提取 md 文件 YAML frontmatter 并解析；失败返回 {}。"""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {}
    m = re.match(r"^---\s*\n(.*?)\n---\s*(\n|$)", text, re.DOTALL)
    if not m:
        return {}
    try:
        import yaml
        data = yaml.safe_load(m.group(1))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def flatten_fields(data, prefix=""):
    """把嵌套 dict 拍平成点路径集合（含中间节点，如 run 与 run.base_url 都在）。"""
    out = set()
    if isinstance(data, dict):
        for k, v in data.items():
            p = f"{prefix}{k}"
            out.add(p)
            out |= flatten_fields(v, f"{p}.")
    return out


def check_profile_contract():
    """字段契约：消费方引用的 <section>.<field> 必须在 profile 模板中有定义。

    正向（引用未定义）判 ✗——base_url 曾有 3 个消费方而模板未定义，即此类漂移；
    反向（定义未引用）仅 [INFO]——预留字段不判错，避免常红淹没真回归。
    """
    tpl_dir = PLUGIN_ROOT / "tw" / "templates"
    templates = [tpl_dir / "project_profile.template.md",
                 tpl_dir / "subsystem_profile.template.md"]
    defined = set()
    for tpl in templates:
        if not tpl.exists():
            print(f"  ✗ 缺模板: {tpl}")
            return False
        fm = parse_frontmatter(tpl)
        if not fm:
            print(f"  ✗ 模板 frontmatter 解析失败（缺 PyYAML 或格式非法）: {tpl.name}")
            return False
        defined |= flatten_fields(fm)

    # 消费方扫描范围（tw/templates 是定义方、docs 是散文，均不扫）
    scan_roots = [PLUGIN_ROOT / "skills", PLUGIN_ROOT / "tw" / "packs",
                  PLUGIN_ROOT / "tw" / "protocols", PLUGIN_ROOT / "tw" / "workflows"]
    refs = {}  # "section.field" -> {引用文件相对路径}
    for root in scan_roots:
        if not root.exists():
            continue
        for md in sorted(root.rglob("*.md")):
            try:
                text = md.read_text(encoding="utf-8")
            except OSError:
                continue
            for m in FIELD_REF_RE.finditer(text):
                field = m.group(2)
                if field.lower() in NON_FIELD_WORDS:
                    continue
                key = f"{m.group(1)}.{field}"
                refs.setdefault(key, set()).add(
                    str(md.relative_to(PLUGIN_ROOT)).replace("\\", "/"))

    ok = True
    for key in sorted(refs):
        if key not in defined:
            print(f"  ✗ 消费字段未在模板定义: {key}")
            for f in sorted(refs[key]):
                print(f"      ← {f}")
            ok = False

    # 反向：模板定义（二级字段）但无人消费——预留，仅提示
    defined_2nd = {d for d in defined
                   if d.count(".") == 1 and d.split(".")[0] in PROFILE_SECTIONS}
    unused = sorted(defined_2nd - set(refs))
    if unused:
        print(f"  [INFO] 模板定义但未见消费方（预留字段，非错误）: {', '.join(unused)}")

    if ok:
        n = len([k for k in refs if k in defined])
        print(f"  ✓ profile 字段契约通过：{n} 个消费字段均在模板中有定义")
    return ok


# ---- dump 产物落盘契约自检（--check-dump-contract）----

DUMP_PROTOCOL_REL = "tw/protocols/dump-artifact-protocol.md"
# 裸文件名（无目录前缀）——落当前工作目录，阶段 4/5 引用不到，是历史漂移的形态
# 中间段用 [^\s/\\]*：漂移形态含 page_dump.xml / page_dump_{name}.html / page_dump_01_初始态.png
# （含 {} 与中文），限定不含空白与斜杠以免跨词误匹配
BARE_DUMP_PATH_RE = re.compile(
    r"\b(?:page_dump|page_source)[^\s/\\]*\.(?:html|png|xml)")


def check_dump_contract():
    """dump 产物落盘契约：唯一真相源存在，且各域包 dump 实现都指向它。

    教训来源：同一份 dump_page.md 内并存三套位置口径（缓存协议 / "临时目录" /
    CWD 裸文件名），移动端三个包则只有"存临时目录"没给路径，且与各自 stage4
    正文的 `.claude/workflows/<feature>/ui.xml` 互相矛盾——无唯一真相源必漂移。
    """
    protocol = PLUGIN_ROOT / DUMP_PROTOCOL_REL
    if not protocol.exists():
        print(f"  ✗ 缺落盘协议（唯一真相源）: {DUMP_PROTOCOL_REL}")
        return False
    ok = True

    # 1. 每个域包的 dump-page 实现必须存在且引用协议
    packs_root = PLUGIN_ROOT / "tw" / "packs"
    for pack_dir in sorted(packs_root.iterdir()) if packs_root.exists() else []:
        manifest_path = pack_dir / "pack.yaml"
        if not manifest_path.is_file():
            continue
        try:
            import yaml
            manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
        except Exception as e:
            print(f"  ✗ {pack_dir.name}: pack.yaml 解析失败: {e}")
            ok = False
            continue
        entry = (manifest.get("auxiliary") or {}).get("dump-page") or {}
        rel = entry.get("file")
        if not rel:
            print(f"  ✗ {pack_dir.name}: auxiliary 未声明 dump-page.file")
            ok = False
            continue
        tool_file = pack_dir / rel
        if not tool_file.exists():
            print(f"  ✗ {pack_dir.name}: dump-page 实现文件不存在: {rel}")
            ok = False
            continue
        if "dump-artifact-protocol.md" not in tool_file.read_text(encoding="utf-8"):
            print(f"  ✗ {pack_dir.name}: {rel} 未引用落盘协议（位置口径会各自漂移）")
            ok = False

    # 2. 全域不得残留裸 dump 文件名（含 skills/ 与域包正文）
    scan_roots = [PLUGIN_ROOT / "skills", packs_root]
    for root in scan_roots:
        if not root.exists():
            continue
        for md in sorted(root.rglob("*.md")):
            try:
                text = md.read_text(encoding="utf-8")
            except OSError:
                continue
            hits = sorted(set(BARE_DUMP_PATH_RE.findall(text)))
            if hits:
                rel = str(md.relative_to(PLUGIN_ROOT)).replace("\\", "/")
                print(f"  ✗ 裸 dump 文件名（应落 page_cache/<slug>/）: {', '.join(hits)}")
                print(f"      ← {rel}")
                ok = False

    if ok:
        print(f"  ✓ dump 落盘契约通过：{DUMP_PROTOCOL_REL} 存在，"
              f"各域包 dump 实现均已引用，无裸文件名残留")
    return ok


CONVENTION_HEADING_RE = re.compile(r"^#\s*项目约定", re.MULTILINE)
NEXT_H1_RE = re.compile(r"^#\s+\S", re.MULTILINE)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
BULLET_RE = re.compile(r"^(?:[-*+]\s+|#+\s*)")


def conventions_empty(text):
    """profile 正文的「项目约定」章节是否**无实质内容**。

    无实质 = 章节缺失，或去掉 HTML 注释（模板里的 TODO 块）、表格线、空值 bullet
    （`- 定位符风格：` 这种冒号后没东西的）之后什么都不剩。
    """
    m = CONVENTION_HEADING_RE.search(text)
    if not m:
        return True
    body = text[m.end():]
    body = body.split("\n", 1)[1] if "\n" in body else ""   # 丢掉标题行剩余部分
    nxt = NEXT_H1_RE.search(body)
    if nxt:
        body = body[:nxt.start()]
    body = HTML_COMMENT_RE.sub("", body)
    for raw in body.splitlines():
        line = BULLET_RE.sub("", raw.strip()).strip()
        if not line or line.startswith("|"):
            continue
        if line.rstrip("：:").strip():     # 只有"维度名："没有值 → 不算约定
            return False
    return True


def check_greenfield(profile_path):
    """greenfield 闭环：标了 `greenfield: true` 的 profile，「项目约定」不能一直空着。

    **为什么是 WARNING 不是 ERROR**：新项目约定为空是正常中间态（首个 feature 还没做完），
    判 error 会让刚接入 TW 的项目当场红。但它必须被看见——约定空着时阶段 4 只能回落域包
    默认基线，同项目多个 feature 各选一种风格就会**分叉**，而下次 project-scan 采样计数会把
    两种写法都数进"主流"，从此没有真相源。回填责任在阶段 8（见 stage8_kb_feedback.md）。

    只查带 greenfield 标记的 profile：存量项目约定为空是历史欠账，不归本检查追责。
    """
    path = Path(profile_path)
    targets = [(path.name, path)]
    fm = parse_frontmatter(path)
    subsystems = fm.get("subsystems") or {}
    if isinstance(subsystems, dict):
        base = path.resolve().parent                      # .claude/
        for name, meta in sorted(subsystems.items()):
            if isinstance(meta, dict) and meta.get("profile"):
                targets.append((name, base / meta["profile"]))
    for label, target in targets:
        if not target.exists():
            continue                                      # 文件缺失由 check_registry 报
        if not parse_frontmatter(target).get("greenfield"):
            continue
        try:
            text = target.read_text(encoding="utf-8")
        except OSError:
            continue
        if conventions_empty(text):
            warn("greenfield",
                 f"{label} 标记 greenfield: true 但「项目约定」为空——阶段 4 将回落域包默认基线"
                 "（该包 references 的 §0 节）；首个 feature 完成后"
                 "须由阶段 8 回填 5 维约定（定位符风格/用例结构/命名规范/fixture 约定/断言风格）"
                 "并摘掉 greenfield 标记，否则同项目多 feature 会风格分叉")


def check_registry(profile_path):
    """多子系统注册表一致性：frontmatter subsystems（唯一真相源）↔ profiles/ 文件。"""
    fm = parse_frontmatter(profile_path)
    subsystems = fm.get("subsystems") or {}
    if not isinstance(subsystems, dict):
        err("registry", f"subsystems 应为映射，实际为 {type(subsystems).__name__}")
        return
    base = Path(profile_path).resolve().parent  # .claude/
    for name, meta in sorted(subsystems.items(), key=lambda item: str(item[0])):
        if not isinstance(meta, dict):
            err("registry", f"subsystems.{name} 应为映射（pack/profile/since）")
            continue
        rel = meta.get("profile")
        if not isinstance(rel, str) or not rel:
            err("registry", f"subsystems.{name} 缺 profile 字段")
        elif not (base / rel).exists():
            err("registry", f"subsystems.{name} 指向的 profile 文件不存在: {rel}")
        pack = meta.get("pack")
        if not isinstance(pack, str) or not pack:
            err("registry", f"subsystems.{name} 缺 pack 字段")
        elif not (PLUGIN_ROOT / "tw" / "packs" / pack / "pack.yaml").exists():
            err("registry", f"subsystems.{name} 域包不存在: {pack}")


def main():
    # Windows 控制台默认 GBK，强制 UTF-8 输出
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="TW 工作流状态机校验")
    parser.add_argument("--workflows-dir", help="默认当前目录下 .claude/workflows")
    parser.add_argument("--feature", help="要求指定任务在扫描结果中")
    parser.add_argument("--profile", help="项目 profile 路径（读取 pack 覆盖产出清单）")
    parser.add_argument("--pack-manifest", help="直接指定 pack.yaml 覆盖产出清单")
    parser.add_argument("--check-pack", nargs="?", const="__default__",
                        help="只校验域包完整性（默认检查 plugin 内全部域包；含 C2R 反向声明校验）")
    parser.add_argument("--check-profile-contract", action="store_true",
                        help="只校验 profile 字段契约（消费字段须在模板中定义）")
    parser.add_argument("--check-dump-contract", action="store_true",
                        help="只校验 dump 产物落盘契约（协议存在 + 各域包引用 + 无裸文件名）")
    parser.add_argument("--strict", action="store_true", help="WARNING 也视为失败")
    parser.add_argument("--check-stage", type=Path, metavar="PACK_DIR", help="仅检查具名阶段与引用")
    parser.add_argument("--stage", type=int)
    args = parser.parse_args()
    if args.check_stage is not None or args.stage is not None:
        if args.check_stage is None or not args.stage:
            parser.error("请同时提供 --check-stage 和 --stage")
        return stage_cli(args.check_stage, args.stage)

    # ---- 域包自检模式 ----
    if args.check_pack is not None:
        if args.check_pack != "__default__":
            return 0 if check_pack(args.check_pack, strict=args.strict) else 1
        packs_root = PLUGIN_ROOT / "tw" / "packs"
        if not packs_root.exists():
            print("[INFO] 无域包目录")
            return 0
        all_ok = True
        for pack_dir in sorted(packs_root.iterdir()):
            if pack_dir.is_dir():
                all_ok &= check_pack(pack_dir, strict=args.strict)
        return 0 if all_ok else 1

    # ---- profile 字段契约模式 ----
    if args.check_profile_contract:
        return 0 if check_profile_contract() else 1

    # ---- dump 落盘契约模式 ----
    if args.check_dump_contract:
        return 0 if check_dump_contract() else 1

    # ---- 常规校验模式 ----
    if args.workflows_dir:
        workflows_dir = Path(args.workflows_dir).resolve()
    else:
        workflows_dir = Path.cwd() / ".claude" / "workflows"
    print(f"[INFO] 宿主工作流目录: {workflows_dir}")
    if not workflows_dir.is_dir():
        print(f"[ERROR] 工作流目录不存在: {workflows_dir}")
        return 1

    # 产出清单：默认内置，可被 pack manifest 覆盖
    artifacts = DEFAULT_ARTIFACTS
    profile = None
    if args.pack_manifest:
        pack_manifest_path = Path(args.pack_manifest)
        loaded = load_pack_artifacts(pack_manifest_path)
        if loaded:
            artifacts = loaded
        else:
            err("pack", f"无法加载指定清单 {pack_manifest_path}")
    elif args.profile:
        profile = Path(args.profile).resolve()
        try:
            config, _ = frontmatter(profile)
            if "pack" in config or not config.get("subsystems"):
                pack_info(PLUGIN_ROOT / "tw", config.get("pack"))
            check_registry(profile)
            if not errors:
                check_greenfield(profile)
        except (ValueError, TypeError, OSError) as exc:
            err("profile", str(exc))

    states = {}
    skipped_dirs = []
    for feat_dir in sorted(workflows_dir.iterdir()):
        if not feat_dir.is_dir() or feat_dir.name.startswith("_"):
            continue
        if not (feat_dir / "state.json").exists():
            skipped_dirs.append(feat_dir.name)
            continue
        state = validate_feature(feat_dir, artifacts, profile)
        states[feat_dir.name] = state

    if args.feature and args.feature not in states:
        err(args.feature, "指定任务未命中")
    if states or skipped_dirs or (workflows_dir / ".current").exists():
        check_current(states, workflows_dir)
    check_dashboard(states, workflows_dir)

    if skipped_dirs:
        print(f"[INFO] 无 state.json 的目录（未校验）: {', '.join(skipped_dirs)}")
    print(f"[INFO] 共校验 {len(states)} 个功能\n")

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
    print(f"结果：PASS（{len(warnings)} warning 为历史欠账，不阻断）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
