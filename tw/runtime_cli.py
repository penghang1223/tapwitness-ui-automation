"""Opt-in, isolated Web pilot. See docs/runtime-pilot.md."""

import argparse
import copy
import importlib
import json
import re
import subprocess
import sys
from pathlib import Path

TW = Path(__file__).resolve().parent
sys.path.insert(0, str(TW))  # Also works with python -I.
from runtime.contracts import code_files, fingerprints, junit
from runtime.context import resolve
from runtime.engine import Engine
from runtime.entries import commands, knowledge, route
from runtime.evidence import coverage
from runtime.migration import apply_migration, check_frozen, move_migration
from runtime.recovery import checkpoint, save_state, validate_inputs
from runtime.registry import check_claims, host_lock, projected, reconcile
from runtime.source_index import compare, source_index
from runtime.store import Conflict, digest, inside, locked, new_directory, now, read_json, replace, replace_bytes, require

POLICIES = {"8-stage": "standard", "record-driven": "record-driven"}


def get_policy(workflow):
    return importlib.import_module("workflows." + POLICIES[workflow] + ".policy")


def report_target(engine, state):
    name = engine.outputs(state)[0]
    path = inside(engine.directory, name)
    if path.exists():
        previous = state["_tw"].get("reports", {}).get(name)
        if not previous or fingerprints(engine.directory, [name])[name] != previous:
            raise Conflict(f"运行产物 {name} 已修改或来源未知，请保存并移走后再运行")
    return path


def parse_args(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("doctor", "resolve", "inspect", "migrate", "init", "plan", "validate", "submit",
                                           "decide", "run", "retry", "interrupt", "reserve", "release",
                                           "rollback", "restore", "reconcile", "backup", "recover", "source-index",
                                           "entries", "route", "knowledge"))
    parser.add_argument("--entry", help="Skill 目录名")
    parser.add_argument("--full", action="store_true", help="record-auto 请求全自动")
    parser.add_argument("--pack")
    parser.add_argument("--term", action="append", default=[])
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--compare", action="store_true", help="比对 execution.json 中的 DOM 钩子")
    parser.add_argument("--project-root", required=True, type=Path)
    parser.add_argument("--workflow", choices=POLICIES)
    parser.add_argument("--feature")
    parser.add_argument("--subsystem")
    parser.add_argument("--platform")
    parser.add_argument("--legacy", action="store_true", help="按原工作流目录的任务身份解析配置")
    parser.add_argument("--dry-run", action="store_true", help="只读迁移预演，不接管旧任务")
    parser.add_argument("--apply", action="store_true", help="执行迁移或重建看板")
    parser.add_argument("--source-digest", help="已核对的旧任务预演摘要")
    parser.add_argument("--mode", choices=("manual", "semi-auto", "full-auto"))
    parser.add_argument("--single", action="store_true")
    parser.add_argument("--revision", type=int)
    parser.add_argument("--op-id")
    parser.add_argument("--decision", choices=("approve", "revise", "fix", "accept"))
    parser.add_argument("--digest")
    parser.add_argument("--reason", default="")
    parser.add_argument("--conclusion", choices=("pass", "needs_fix"))
    parser.add_argument("--reviewer")
    for name in ("test", "source", "suite"):
        parser.add_argument("--" + name, action="append", default=[])
    parser.add_argument("--python", help="absolute path to host Python with pytest")
    parser.add_argument("--require-pass", action="store_true")
    parser.add_argument("--require-assertions", action="store_true", help="仅接受有逐节点及断言回执的完整通过")
    args = parser.parse_args(argv)
    if args.action not in ("entries", "route", "knowledge"):
        require(args.workflow, "需要 --workflow")
    require(not args.entry and not args.full or args.action == "route", "--entry 和 --full 仅用于 route")
    require(not args.pack and not args.term and args.limit == 5 or args.action == "knowledge",
            "--pack、--term 和 --limit 仅用于 knowledge")
    if args.action not in ("reconcile", "entries", "route", "knowledge") or args.feature:
        require(re.fullmatch("[a-z][a-z0-9_]*", args.feature or ""), "feature 需用小写 snake_case")
    require(args.project_root.is_absolute(), "--project-root 需要绝对路径")
    require(not args.legacy or args.action == "resolve", "--legacy 仅可用于 resolve")
    require(not args.compare or args.action == "source-index", "--compare 仅用于 source-index")
    require(not args.apply or args.action in ("migrate", "reconcile"), "--apply 仅用于 migrate 或 reconcile")
    require(not args.dry_run or args.action == "migrate", "--dry-run 仅用于 migrate")
    if args.action == "migrate":
        require(args.apply != args.dry_run, "迁移需指定 --dry-run 或 --apply")
    if (args.action == "migrate" and args.apply) or args.action in ("rollback", "restore"):
        require(re.fullmatch("[a-f0-9]{64}", args.source_digest or "") and args.reason.strip(),
                "迁移、回滚及恢复需提供 --source-digest 和 --reason")
    else:
        require(args.source_digest is None, "当前动作不接受 --source-digest")
    require(args.action == "init" or (not args.mode and (not args.single or args.action == "route")),
            "模式仅用于 init，单条还可用于 route")
    require(args.action == "validate" or not (args.require_pass or args.require_assertions),
            "--require-pass 和 --require-assertions 仅用于 validate")
    if args.action == "recover":
        require(re.fullmatch("[a-f0-9]{64}", args.digest or "") and args.reason.strip(),
                "恢复状态需要 backup 返回的 --digest 和 --reason")
    if args.action == "backup":
        require(args.revision is not None, "备份需要 --revision")
    if args.action == "run":
        require(args.python and Path(args.python).is_absolute() and Path(args.python).is_file(),
                "run 需要 --python 指向宿主环境的解释器绝对路径")
    return args


def execute_tests(engine, state, args):
    """Run only on an explicit request. A crash leaves a durable, non-replayable intent."""
    active = state["_tw"]["active_run"]
    folder = inside(engine.directory, ".runs/" + args.op_id)
    folder.mkdir(parents=True, exist_ok=False)
    report = folder / "report.xml"
    log = folder / "output.log"
    runner = [args.python, "-m", "pytest"]
    evidence = [str(report.relative_to(engine.directory))]
    if "targets" in active:
        replace(folder / "request.json", dict(run_id=active["run_id"], targets=active["targets"]))
        adapter = TW / "packs/playwright-python/tools/tw_pytest.py"
        runner = [args.python, "-B", str(adapter), str(folder)]
    with log.open("xb") as output:
        process = subprocess.run([*runner, "-o", "junit_family=legacy",
                                  "--rootdir", str(engine.root), *active["tests"],
                                  "--junitxml=" + str(report)], cwd=engine.root,
                                 stdout=output, stderr=subprocess.STDOUT, check=False)
    try:
        result = junit(report, process.returncode, active["tests"])
        if "targets" in active:
            nodes = inside(folder, "nodes.json")
            coverage(read_json(nodes), active, result)
            evidence.extend(str((folder / name).relative_to(engine.directory))
                            for name in ("nodes.json", "request.json"))
        result["evidence"] = fingerprints(engine.directory, evidence)
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
        result = dict(outcome="unverified", reason=str(exc), returncode=process.returncode)
    result["log"] = str(log.relative_to(engine.directory))
    return result


def commit(engine, state, args, signature, result=None):
    meta = state["_tw"]
    meta["revision"] += 1
    view = engine.plan(state)
    view["committed"] = True
    if result:
        view["run_result"] = result
    failed = result and result["outcome"] != "passed"
    status = 6 if failed or meta["phase"] == "blocked" else 0
    meta["receipts"][args.op_id] = dict(signature=signature, at=now(), action=args.action,
                                        decision=args.decision, candidate=args.digest,
                                        reason=args.reason, reviewer=args.reviewer,
                                        status=status, view=view)
    save_state(engine, state)
    return view, status


def dispatch(args):
    root = args.project_root.resolve(strict=True)
    if args.action == "entries":
        return dict(entries=commands(TW), read_only=True), 0
    if args.action == "knowledge":
        require(args.pack and all(t.strip() for t in args.term), "请给出 --pack 和有效关键词")
        return knowledge(TW, args.pack, args.term, args.limit), 0
    if args.action == "route":
        def read_plan(workflow):
            request = copy.copy(args)
            request.action, request.workflow = "plan", workflow
            return dispatch(request)[0]
        return route(TW, args, read_plan)
    policy = get_policy(args.workflow)
    if args.action == "reconcile":
        if not args.apply:
            return reconcile(inside(root, ".claude/tw-pilot"), policy), 0
        with host_lock(root, create=True) as pilot:
            return reconcile(pilot, policy, apply=True), 0
    profile = inside(root, ".claude/project_profile.md")
    state = None
    if args.action not in ("doctor", "init", "resolve") or args.legacy:
        base = ".claude" if args.action in ("inspect", "migrate") or args.legacy else ".claude/tw-pilot"
        directory = f"{base}/{policy.DIRECTORY}/{args.feature}"
        if args.action == "restore":
            directory = f"{base}/.rollback/{policy.DIRECTORY}/{args.feature}/{args.source_digest}"
        filename = ".recovery/latest.json" if args.action == "recover" else Path(policy.TEMPLATE).name
        state = read_json(inside(root, f"{directory}/{filename}"))
        require(state.get("feature") == args.feature and state.get("workflow", "8-stage") == args.workflow,
                "任务名或工作流与目录不符")
    context = resolve(TW, profile, policy, state, args.subsystem, args.platform)
    engine = Engine(TW, root, args.workflow, policy, args.feature, context)
    if args.action == "source-index":
        engine.check(state)
        view = source_index(engine)
        if args.compare:
            require(view["enabled"], "未配置 frontend")
            view.update(compare(view, read_json(inside(engine.directory, "execution.json"))["source"]))
        return view, 3 if view.get("suspected_drift") else 0
    if args.action in ("doctor", "resolve"):
        return dict(python=sys.executable, project=str(root), plugin=str(TW.parent),
                    pilot=str(engine.directory), pack=context.binding["pack"], **context.public()), 0
    if args.action == "inspect":
        view = engine.inspect_legacy(state)
        return view, 3 if view["issues"] else 0
    if args.action == "migrate":
        context.check_tests(root, args.test)
        code = code_files(root, args.test, args.source) if args.test or args.source else {}
        view = engine.inspect_legacy(state, preview=True, code=code)
        if args.dry_run:
            return view, 3 if view["issues"] else 0
        if view["source_digest"] != args.source_digest:
            raise Conflict("预演摘要已过期，请重新 migrate --dry-run")
        require(not view["apply_blockers"], "迁移阻塞 " + "，".join(view["apply_blockers"]))
        with host_lock(root, create=True):
            return projected(engine, apply_migration(engine, state, view, args))
    if args.action in ("rollback", "restore"):
        with host_lock(root):
            return projected(engine, move_migration(engine, args))
    if args.action in ("backup", "recover"):
        with host_lock(root), locked(engine.directory):
            result = checkpoint(engine, args, map(get_policy, POLICIES))
            return projected(engine, result) if args.action == "recover" else result
    if args.action == "init":
        legacy = inside(root, f".claude/{policy.DIRECTORY}/{args.feature}")
        require(not legacy.exists(), "存在同名旧任务，请先 migrate --dry-run 或另选新任务名")
        context.allow_init(args.mode or "manual", engine.record)
        context.check_tests(root, [])
        state = engine.initial(args.mode or "manual", args.single)
        state["_tw"]["evidence_schema"] = 1
        with host_lock(root, create=True):
            view = engine.plan(state)
            with new_directory(engine.directory) as staged:
                replace(staged / engine.path.name, state)
            return projected(engine, (view, 0))
    if args.action in ("plan", "validate"):
        view = engine.plan(state)
        if args.action == "validate":
            view["checked_files"] = validate_inputs(engine, state)
            if args.require_assertions and view["evidence_level"] != "assertions":
                return dict(view, reason="只有文件级证据"), 6
            if (args.require_pass or args.require_assertions) and (view["action"] != "finished" or view["disposition"]):
                return view, 6
        return view, 0

    require(args.revision is not None and args.op_id and re.fullmatch("[a-zA-Z0-9_-]+", args.op_id),
            "每次写入需 --revision 和唯一 --op-id（字母、数字、下划线、短横线）")
    request = {k: v for k, v in vars(args).items()
               if k not in ("apply", "source_digest", "compare", "require_assertions",
                            "entry", "full", "pack", "term", "limit")}
    signature = digest({**request, "project_root": str(root)})
    with host_lock(root), locked(engine.directory):
        state = read_json(engine.path)
        engine.check(state)
        meta = state["_tw"]
        receipt = meta["receipts"].get(args.op_id)
        if receipt:
            if receipt["signature"] != signature:
                raise Conflict("操作号已用于不同请求")
            return dict(receipt["view"], replay=True), receipt["status"]
        if args.revision != meta["revision"] or (meta["active_run"] or {}).get("op") == args.op_id:
            raise Conflict("修订号已过期或运行未结束，先 plan")
        if any(event.get("unknown", {}).get("op") == args.op_id for event in meta["history"]):
            raise Conflict("该操作号已有未确认的运行，不可复用")
        if args.action != "interrupt":
            check_frozen(engine, state)
        if args.action != "run":
            handler = {"submit": engine.submit, "decide": engine.decide,
                       "reserve": engine.reserve, "release": engine.release,
                       "retry": engine.retry, "interrupt": engine.interrupt}[args.action]
            handler(state, args)
            if args.action in ("reserve", "submit", "retry"):
                check_claims(engine, state, map(get_policy, POLICIES))
            return projected(engine, commit(engine, state, args, signature))
        engine.begin_run(state, args)
        check_claims(engine, state, map(get_policy, POLICIES))
        report_target(engine, state)
        meta["revision"] += 1
        save_state(engine, state)
        projected(engine, ({}, 0))

    result = execute_tests(engine, state, args)
    with host_lock(root), locked(engine.directory):
        current = read_json(engine.path)
        latest = resolve(TW, profile, policy, current)
        if (current != state or latest.fingerprint != context.fingerprint or
                latest.versions["contract_digest"] != context.versions["contract_digest"]):
            raise Conflict("运行期间状态或配置已改变，请核对运行记录")
        check_frozen(engine, current)
        if result["outcome"] == "passed":
            try:
                path = report_target(engine, current)
            except (OSError, ValueError) as exc:
                result.update(outcome="unverified", reason=str(exc))
            else:
                log = inside(engine.directory, result["log"])
                content = (json.dumps(result, ensure_ascii=False) + "\n" +
                           log.read_text(encoding="utf-8", errors="replace")).encode()
                replace_bytes(path, content)
                name = engine.outputs(current)[0]
                current["_tw"].setdefault("reports", {}).update(fingerprints(engine.directory, [name]))
        engine.finish_run(current, result)
        return projected(engine, commit(engine, current, args, signature, result))


def main(argv=None):
    try:
        output, status = dispatch(parse_args(argv))
    except Conflict as exc:
        output, status = dict(error=str(exc)), 4
    except OSError as exc:
        output, status = dict(error=str(exc)), 5
    except (ValueError, TypeError, KeyError, AttributeError, IndexError) as exc:
        output, status = dict(error=f"输入或状态不合法: {exc}"), 3
    print(json.dumps(output, ensure_ascii=False))
    return status


if __name__ == "__main__":
    sys.exit(main())
