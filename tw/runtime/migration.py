"""Opt-in copy migration. Legacy files are always read-only."""

import copy
import hashlib
from pathlib import Path

from .context import MODES, resolve
from .contracts import fingerprints
from .store import Conflict, digest, inside, locked, new_directory, now, read_json, replace, replace_bytes, require


def preview_legacy(engine, folder, state, checked, issues, code):
    cursor = state["current_stage"]
    mode = state.get("mode", "manual")
    entries = [state["stages"][key] for key in engine.keys]
    statuses = [entry.get("status") for entry in entries]
    unfinished = next((i for i, value in enumerate(statuses, 1)
                       if value not in ("done", "skipped")), engine.end)
    invalid = []
    if type(cursor) is not int or not 1 <= cursor <= engine.end:
        invalid.append("current_stage 越界")
    if mode not in MODES:
        invalid.append("任务模式未知")
    if any(value not in ("done", "skipped", "in_progress", "pending", "failed") for value in statuses):
        invalid.append("发现未知阶段状态")
    if statuses.count("in_progress") > 1:
        invalid.append("需先确定唯一活动阶段")
    if "in_progress" in statuses and statuses.index("in_progress") + 1 != cursor:
        invalid.append("活动阶段与任务指针冲突")
    rounds = entries[engine.code - 1].get("rework_round", 0)
    if engine.record and (type(rounds) is not int or not 0 <= rounds <= 2):
        invalid.append("录制回拨次数无效或超限")
    failed_at = [i for i, value in enumerate(statuses, 1) if value == "failed"]
    if any(i not in ((4, 5) if engine.record else (5,)) for i in failed_at):
        invalid.append("非预期阶段出现失败")
    if cursor != unfinished and not (not engine.record and failed_at == [5]
                                     and cursor in (4, 6) and unfinished == 5):
        invalid.append("首个未完成阶段与指针不符")

    pointer_file = inside(folder.parent, ".current")
    pointer = pointer_file.read_text(encoding="utf-8").strip() if pointer_file.is_file() else None
    if pointer != engine.feature:
        invalid.append("本线 .current 缺失或指向其他任务，先人工核对具名任务")
    if engine.directory.exists():
        invalid.append("已存在同名试点目录，不可覆盖")
    if mode not in engine.context.allowed_modes:
        invalid.append("当前组合未开放试写")
    if "skipped" in statuses or state.get("bypasses"):
        invalid.append("原任务有跳过记录，试点尚不支持等价导入")
    if set(state["stages"]) != set(engine.keys):
        invalid.append("原任务存在未识别的阶段")

    reviews = [i for i, entry in enumerate(entries, 1) if entry.get("review_needed")]
    single = engine.record and (state.get("expansion_mode") == "single" or
                                (inside(folder, "stage2_cases.json").is_file() and
                                 _single_record(folder)))
    if engine.record and "expansion_mode" in state:
        if (state["expansion_mode"] not in ("full", "single") or
                ("stage2_cases.json" in checked and
                 _single_record(folder) != (state["expansion_mode"] == "single"))):
            invalid.append("录制派生范围不一致")
    if any(entry.get("human_intervention") is True and
           not (entry.get("intervention_note") or "").strip() for entry in entries):
        invalid.append("历史人工干预缺少说明")
    pending = [i for i in reviews if mode != "full-auto" or (i == 1 and single)]
    deferred = [i for i in reviews if i not in pending]
    if invalid:
        action, target = "manual_reconciliation", None
    elif pending:
        action, target = "review_before_resume", min(pending)
    elif not engine.record and failed_at:
        action, target = "diagnose_before_repair", engine.code
    elif cursor == engine.end:
        action, target = "archive_unverified", None
    elif engine.record and cursor == engine.code and rounds:
        action, target = "check_rework", engine.code
    elif failed_at:
        action, target = "diagnose_failure", min(failed_at)
    elif cursor > engine.code:
        action, target = "verify_code_and_rerun", engine.code
    else:
        action, target = "review_inputs", cursor
    issues.extend(invalid)
    manifest = source_manifest(engine, folder, code)
    blockers = list(issues)
    if failed_at or cursor == engine.end:
        blockers.append("已失败或历史完成的任务暂时只读")
    if statuses[engine.code - 1] == "done" and not code:
        blockers.append("代码已实现，需在预演及迁移时用 --test 和 --source 声明代码基准")
    try:
        engine.context.allow_init(mode, engine.record)
        engine.context.check_tests(engine.root, [])
    except ValueError as exc:
        blockers.append(str(exc))
    # No v1 receipt can prove a v2 gate. Reuse only a validated, ungated prefix.
    resume = None
    if not blockers:
        resume = min(target, engine.code)
        for stage in range(1, resume):
            if engine.policy.gate(stage, mode, single):
                resume = stage
                break
    if read_json(inside(folder, engine.path.name)) != state:
        raise Conflict("预演期间旧状态已变化，请刷新")
    return dict(dry_run=True, writes=[], mode=mode, proposed_action=action, proposed_stage=target,
                pending_stages=pending, deferred_stages=deferred, rework_round=rounds,
                source_digest=digest(manifest), manifest=manifest, single=single,
                resume_stage=resume, apply_blockers=blockers,
                proposed_directory=str(engine.directory), external_effects="unknown",
                evidence_files=sorted(checked), requires_manual_confirmation=True)


def _single_record(folder):
    try:
        return read_json(inside(folder, "stage2_cases.json")).get("expansion_mode") == "single"
    except (ValueError, OSError):
        return False  # A draft is validated again at submit.


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def originals(engine, folder):
    names = [engine.path.name]
    for stage in range(1, engine.end):
        names.extend(engine.names(stage))
    if engine.record:
        names.extend(str(p.relative_to(folder)) for p in inside(folder, "recorded").glob("*.py"))
    return {name: checksum(inside(folder, name)) for name in sorted(names)
            if inside(folder, name).exists()}


def source_manifest(engine, folder, code):
    shared = {name: checksum(inside(folder.parent, name)) for name in (".current", "dashboard.md")
              if inside(folder.parent, name).exists()}
    return dict(directory=str(folder), files=originals(engine, folder), shared=shared, code=code,
                binding=engine.context.binding, versions=engine.context.versions,
                profile=engine.context.fingerprint)


def check_frozen(engine, state):
    migration = state["_tw"].get("migration")
    if not migration:
        return
    manifest = read_json(inside(engine.directory, ".legacy/manifest.json"))
    require(digest(manifest) == migration["source_digest"], "迁移清单损坏")
    folder = inside(engine.root, f".claude/{engine.policy.DIRECTORY}/{engine.feature}")
    if manifest["directory"] != str(folder) or originals(engine, folder) != manifest["files"]:
        raise Conflict("旧任务已改变，暂停试点写入并人工对账")
    for key in ("files", "shared"):
        for name, expected in manifest[key].items():
            require(checksum(inside(engine.directory, f".legacy/{key}/{name}")) == expected,
                    f"迁移备份摘要不符 {name}")
    return manifest


def archive_path(engine, source_digest):
    return inside(engine.directory.parents[1],
                  f".rollback/{engine.policy.DIRECTORY}/{engine.feature}/{source_digest}")


def check_baseline(engine, manifest):
    if fingerprints(engine.root, manifest["code"]) != manifest["code"]:
        raise Conflict("宿主代码与迁移基准不符，请人工对账")


def draft_files(engine, manifest):
    names = {name for stage in range(1, engine.code + 1) for name in engine.names(stage)}
    return {k: v for k, v in manifest["files"].items() if k.startswith("recorded/") or k in names}


def apply_migration(engine, legacy, preview, args):
    if engine.directory.exists() or archive_path(engine, args.source_digest).exists():
        raise Conflict("同名试点或该版本的退出存档已存在，请检查 plan 或 restore")
    folder = Path(preview["directory"])
    manifest = preview["manifest"]
    drafts = draft_files(engine, manifest)
    with new_directory(engine.directory) as directory:
        staged = copy.copy(engine)
        staged.directory = directory
        staged.path = staged.directory / engine.path.name
        backup = staged.directory / ".legacy"
        backup.mkdir()
        replace(backup / "manifest.json", manifest)
        for key, base in (("files", folder), ("shared", folder.parent)):
            for name, expected in manifest[key].items():
                data = inside(base, name).read_bytes()
                if hashlib.sha256(data).hexdigest() != expected:
                    raise Conflict(f"复制时原件改变 {name}")
                target = inside(backup / key, name)
                target.parent.mkdir(parents=True, exist_ok=True)
                replace_bytes(target, data)
                # Keep legacy reports and downstream conclusions out of the active task.
                if key == "files" and name in drafts:
                    draft = inside(staged.directory, name)
                    draft.parent.mkdir(parents=True, exist_ok=True)
                    replace_bytes(draft, data)
        state = staged.initial(preview["mode"], preview["single"])
        state["created"] = legacy.get("created", state["created"])
        meta = state["_tw"]
        meta["migration"] = dict(source_digest=args.source_digest, at=now(), reason=args.reason,
                                 previous_stage=legacy["current_stage"], external_effects="unknown",
                                 deferred_stages=preview["deferred_stages"])
        for n in range(1, preview["resume_stage"]):
            state["stages"][staged.keys[n-1]] = copy.deepcopy(staged.stage(legacy, n))
            if n in staged.policy.GATES:
                staged.stage(state, n)["review_needed"] = True
            state["current_stage"] += 1
            staged.stage(state)["status"] = "in_progress"
            staged.stage(state)["started_at"] = now()
        if engine.record:
            staged.stage(state, engine.code)["rework_round"] = preview["rework_round"]
        prefix = [file for n in range(1, state["current_stage"]) for file in staged.names(n)]
        if engine.record and state["current_stage"] > 1:
            prefix.extend(name for name in manifest["files"] if name.startswith("recorded/"))
        meta["files"] = staged.snapshot(state, prefix)
        replace(staged.path, state)
        loaded = read_json(staged.path)
        require(loaded == state, "迁移重载失败")
        view = engine.plan(loaded)
        staged.snapshot(loaded)
        check_frozen(staged, loaded)
        check_baseline(engine, manifest)
        latest = resolve(Path(__file__).resolve().parents[1], engine.root / ".claude/project_profile.md",
                         engine.policy, legacy, args.subsystem, args.platform)
        if (source_manifest(engine, folder, manifest["code"]) != manifest or
                latest.fingerprint != manifest["profile"] or latest.versions != manifest["versions"]
                or state["mode"] not in latest.allowed_modes):
            raise Conflict("迁移期间输入或配置已改变")
        replace(backup / "initial.json", state)
    return dict(view, committed=True, backup=str(engine.directory / ".legacy")), 0


def move_migration(engine, args):
    """Only untouched imports can change writer. Never rewind an operation or overwrite a task."""
    archive = archive_path(engine, args.source_digest)
    restoring = args.action == "restore"
    source, target = (archive, engine.directory) if restoring else (engine.directory, archive)
    if target.exists() or not source.is_dir():
        raise Conflict("找不到对应存档或目标已存在，禁止覆盖")
    current = copy.copy(engine)
    current.directory = source
    current.path = inside(source, engine.path.name)
    with locked(source):
        state = read_json(current.path)
        view = engine.plan(state)
        meta = state["_tw"]
        if meta["revision"] != 0 or meta.get("migration", {}).get("source_digest") != args.source_digest:
            raise Conflict("仅允许切换未发生试点写入的原始迁移版本")
        manifest = check_frozen(current, state)
        check_baseline(engine, manifest)
        require(read_json(inside(source, ".legacy/initial.json")) == state, "初始状态不匹配")
        active = {str(p.relative_to(source)): checksum(inside(source, p.relative_to(source)))
                  for p in source.rglob("*") if p.is_file() and
                  p.relative_to(source).parts[0] not in (".legacy", ".lock", ".recovery", engine.path.name)}
        if active != draft_files(engine, manifest):
            raise Conflict("试点产物已修改，请保存差异并人工对账")
        current.snapshot(state)
        target.parent.mkdir(parents=True, exist_ok=True)
        transitions = inside(source, ".legacy/transitions.json")
        history = read_json(transitions) if transitions.exists() else {"intents": []}
        history["intents"].append(dict(at=now(), action=args.action, reason=args.reason))
        replace(transitions, history)
        source.rename(target)
    if restoring:
        return dict(view, restored=True), 0
    return dict(rolled_back=True, archive=str(archive), legacy=manifest["directory"],
                external_effects="unknown"), 0
