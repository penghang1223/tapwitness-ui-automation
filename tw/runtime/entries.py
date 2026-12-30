"""Read-only skill routing. A suggestion never claims a task or runs an action."""

import importlib
import re

from .contracts import load_yaml
from .store import Conflict, digest, inside, require

CREATE = {"new-feature": "manual", "auto": "semi-auto", "auto-full": "full-auto",
          "record-feature": "manual", "record-auto": "semi-auto"}
CONTROL = {
    "continue": "resume", "workflow-next": "advance", "workflow-status": "inspect",
    "record-status": "inspect", "workflow-bypass": "stop",
}
AUXILIARY = {
    "project-init": "scaffold", "project-scan": "scan", "env-setup": "doctor",
    "setup-mcp": "capabilities", "live-check": "observe", "dump-page": "capture",
    "record": "standalone_record", "ui-test-extend": "change_plan",
    "ui-test-lint": "lint", "ui-test-diagnosis": "diagnose", "feedback": "preview_feedback",
}
RECORD = "record-driven"
STANDARD = "8-stage"


def commands(tw):
    result = {}
    for name, mode in CREATE.items():
        result[name] = dict(intent="create", mode=mode)
    for name, intent in CONTROL.items():
        result[name] = dict(intent=intent)
    for name, intent in AUXILIARY.items():
        result[name] = dict(intent=intent, standalone=True)
    for workflow, path in ((STANDARD, "packs/playwright-python/pack.yaml"),
                           (RECORD, "workflows/record-driven/workflow.yaml")):
        stages = load_yaml((tw / path).read_text(encoding="utf-8"))["stages"]
        for number, stage in stages.items():
            name = stage["command"]
            require(name not in result, f"重复命令 {name}")
            result[name] = dict(intent="stage", stage=int(number), workflow=workflow)
    for name, spec in result.items():
        if not spec.get("standalone"):
            spec.setdefault("workflow", RECORD if name.startswith("record-") else STANDARD)
        spec.setdefault("workflow", None)
    return result


def route(tw, args, plan):
    name = args.entry
    registry = commands(tw)
    require(name in registry, "未知命令，使用 entries 查询")
    spec = registry[name]
    workflow = spec["workflow"] or args.workflow
    require(args.workflow in (None, workflow), "命令与工作流冲突")
    result = dict(entry=name, workflow=workflow, read_only=True, **{
        k: v for k, v in spec.items() if k != "workflow"})
    require(not args.single or name in ("record-feature", "record-auto"), "该入口不接受 --single")
    require(not args.full or name == "record-auto", "--full 仅用于 record-auto")
    if spec.get("standalone") and not args.feature:
        return dict(result, action=spec["intent"], scope="standalone"), 0
    require(workflow and re.fullmatch("[a-z][a-z0-9_]*", args.feature or ""),
            "关联试点须给定 --feature 和明确的工作流")
    require(name not in ("project-init", "project-scan", "record"), "工程初始化、扫描和独立录制需单独调用")
    module = "record-driven" if workflow == RECORD else "standard"
    policy = importlib.import_module("workflows." + module + ".policy")
    directory = inside(args.project_root.resolve(strict=True), f".claude/tw-pilot/{policy.DIRECTORY}/{args.feature}")
    result.update(feature=args.feature, scope="pilot")
    if not directory.exists():
        require(name in CREATE, "具名试点不存在，请先核对任务名和工作流")
        require(not inside(args.project_root.resolve(strict=True),
                           f".claude/{policy.DIRECTORY}/{args.feature}").exists(),
                "存在同名旧任务，请先 migrate --dry-run 或另选新任务名")
        mode = "full-auto" if args.full else spec["mode"]
        return dict(result, action="init", mode=mode, single=args.single), 0
    require(name not in CREATE or name == "record-auto", "同名试点已存在，请使用恢复入口")
    view = plan(workflow)
    if (args.single and not view["single"]) or (args.full and view["mode"] != "full-auto"):
        raise Conflict("请求与已保存模式或派生范围冲突")
    if spec["intent"] == "resume":
        require(view["mode"] != "manual", "手动任务使用 workflow-next")
    if spec["intent"] == "advance":
        require(view["mode"] == "manual", "自动任务使用 continue")
    if spec["intent"] == "stage" and (view["stage"] != spec["stage"] or view.get("command") != "/tw:" + name):
        raise Conflict(f"阶段不匹配，当前动作 {view['action']}，命令 {view.get('command')}")
    auxiliary = spec.get("standalone") or spec["intent"] in ("inspect", "stop")
    action = spec["intent"] if auxiliary else view["action"]
    attempt = view["active_run"]
    return dict(result, action=action, mode=view["mode"], stage=view["stage"], revision=view["revision"],
                task_action=view["action"], command=view.get("command"), attempt=attempt["op"] if attempt else None,
                single=view["single"], binding=view["binding"]), 0


def knowledge(tw, pack, terms, limit):
    """Index each source row by content, preserving links to the original lines."""
    require(re.fullmatch("[a-z0-9-]+", pack) and 1 <= limit <= 20, "域包或返回条数无效")
    require(terms and all(t.strip() for t in terms), "请指定 --term 故障关键词或阶段")
    folder = inside(tw, "packs/" + pack)
    manifest = load_yaml(inside(folder, "pack.yaml").read_text(encoding="utf-8"))
    require(manifest["pack_id"] == pack, "域包身份错误")
    path = inside(folder, manifest["pitfalls"])
    raw = path.read_text(encoding="utf-8")
    matches = []
    for number, line in enumerate(raw.splitlines(), 1):
        if not re.match(r"^\|\s*\d{4}-\d\d-\d\d\s*\|", line):
            continue
        parts = re.split(r"(?<!\\)\|", line.strip().strip("|"))
        require(len(parts) >= 5, f"{path.name}:{number} 坑点记录不完整")
        body = "|".join(parts[1:-1]).casefold()
        if all(term.casefold() in body for term in terms):
            matches.append(dict(id=digest([pack, line]), line=number, stage=parts[1].strip(),
                                symptom=parts[2].strip(), remedy=parts[4].strip()))
    return dict(pack=pack, path=str(path.relative_to(tw)), source_digest=digest(raw), read_only=True,
                count=len(matches), matches=matches[-limit:][::-1])
