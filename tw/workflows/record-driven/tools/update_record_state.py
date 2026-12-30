#!/usr/bin/env python3
"""录制工作流的部分状态操作：摘要、模式与审查。"""
import argparse
import hashlib
import json
import os
import re
import socket
import stat
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_record_workflow as validator
from runtime.capability import check_stage as check_slot
STAGE_KEYS = validator.STAGE_KEYS
STAGE_ARTIFACTS = validator.STAGE_ARTIFACTS
MAX_STAGE = validator.MAX_STAGE
FAILED_ALLOWED = validator.FAILED_ALLOWED

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, OSError):
    pass

ROOT = Path(__file__).resolve().parents[4]
STATE_FILE = "record_state.json"


class StateError(Exception):
    pass


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check(path):
    # Validate the candidate before replacing the authoritative legacy JSON.
    validator.errors.clear()
    validator.warnings.clear()
    try:
        validator.validate_feature(path.parent, STAGE_KEYS, STAGE_ARTIFACTS, MAX_STAGE, FAILED_ALLOWED, state_file=path)
    except (TypeError, AttributeError, KeyError, ValueError, IndexError) as exc:
        raise StateError(f"状态校验异常 {exc}") from exc
    if validator.errors:
        raise StateError("状态校验失败：" + "；".join(validator.errors))


def check_stage(pack_dir, stage, errors):
    return check_slot(pack_dir, stage, errors, validator.WORKFLOW_YAML)


def read_snapshot(feature_dir):
    if "tw-pilot" in feature_dir.resolve().parts:
        raise StateError("试点目录由 runtime_cli.py 管理，旧入口禁止写入")
    path = feature_dir / STATE_FILE
    if path.is_symlink() or not path.is_file():
        raise StateError("状态文件不存在或是符号链接：%s" % path)
    data = path.read_bytes()
    try:
        value = json.loads(data.decode("utf-8"))
    except (ValueError, UnicodeError) as exc:
        raise StateError("状态文件无法解析：%s" % exc)
    if isinstance(value, dict) and "_tw" in value:
        raise StateError("试点状态由 runtime_cli.py 管理，旧入口禁止写入")
    check(path)
    return data, value


def check_completion_artifacts(feature_dir, pack_dir, stage):
    if pack_dir is None:
        raise StateError("完成阶段必须指定激活域包目录")
    errors = []
    cfg = check_stage(pack_dir, stage, errors)
    if errors or cfg is None:
        raise StateError("录制能力检查失败：" + "；".join(errors))
    artifacts = cfg.get("artifacts")
    declared = artifacts.get(str(stage)) if isinstance(artifacts, dict) else None
    required = STAGE_ARTIFACTS[STAGE_KEYS[stage - 1]]
    if (not isinstance(declared, list) or not all(isinstance(v, str) and v for v in declared)
            or not set(required).issubset(set(declared))):
        raise StateError("录制阶段产物声明缺失或非法")
    for name in declared:
        path = Path(name)
        try:
            if path.is_absolute():
                raise ValueError()
            target = (feature_dir / path).resolve()
            target.relative_to(feature_dir.resolve())
            if not target.is_file():
                raise ValueError()
        except (OSError, RuntimeError, ValueError):
            raise StateError("阶段产物缺失或路径非法：%s" % name)
    if stage == 2:
        try:
            result = subprocess.run([sys.executable, str(ROOT / "tw/tools/validate_artifacts.py"),
                                     "--workflow", "record-driven", "--feature-dir", str(feature_dir),
                                     "--stage", str(stage)], capture_output=True, text=True,
                                    encoding="utf-8", errors="replace", timeout=30)
        except subprocess.TimeoutExpired:
            raise StateError("结构化产物校验超时")
        if result.returncode:
            raise StateError("结构化产物校验失败：" + (result.stdout + result.stderr).strip())


def apply_action(state, action, stage=None, value=None, note=None, pack_dir=None):
    if action == "mode":
        if value not in ("manual", "semi-auto", "full-auto"):
            raise StateError("mode 非法")
        state["mode"] = value
        return
    if type(stage) is not int or not 1 <= stage <= len(STAGE_KEYS):
        raise StateError("阶段号非法")
    entry = state["stages"][STAGE_KEYS[stage - 1]]
    if action == "complete":
        if state["current_stage"] != stage or entry.get("status") != "in_progress":
            raise StateError("只能完成当前进行中的阶段")
        rounds = state["stages"]["3_case"].get("rework_round", 0)
        if type(rounds) is not int or rounds < 0 or (stage == 3 and rounds > 2):
            raise StateError("回拨次数非法或已超过上限")
        if (stage == 3 and state["stages"]["5_review"].get("status") == "done"
                and state["stages"]["5_review"].get("_tw_rework_pending") is not True):
            raise StateError("历史返工状态缺少重新审核标记，请核验后执行 adopt-rework")
        if value not in ("none", "approve", "edit", "skip", "accept", "deferred"):
            raise StateError("审查结论非法")
        if stage in (2, 5) and value == "none":
            raise StateError("该阶段要求审查结论")
        if value == "deferred" and state["mode"] == "manual":
            raise StateError("手动模式不能延后强制审查")
        if value in ("edit", "skip", "accept") and (not isinstance(note, str) or not note.strip()):
            raise StateError("人工修改或放行必须提供说明")
        if value in ("edit", "skip", "accept"):
            entry.update(human_intervention=True, intervention_note=note.strip(), review_needed=False)
        elif value == "approve":
            entry.update(human_intervention=False, intervention_note=None, review_needed=False)
        else:
            if entry.get("human_intervention") is None:
                entry["human_intervention"] = False
            if value == "deferred":
                entry["review_needed"] = True
        now = datetime.now(timezone.utc).isoformat()
        entry.update(status="done", completed_at=now)
        review = state["stages"]["5_review"]
        if stage == 4 and review.get("_tw_rework_pending") is True:
            if review.get("status") != "done":
                raise StateError("回拨审核标记与阶段状态不一致")
            review.update(status="pending", human_intervention=None, intervention_note=None)
            for key in ("_tw_rework_pending", "completed_at", "review_needed", "started_at"):
                review.pop(key, None)
        next_stage = next((i for i, key in enumerate(STAGE_KEYS, 1)
                           if state["stages"][key]["status"] not in ("done", "skipped")), 6)
        state["current_stage"] = next_stage
        if next_stage <= len(STAGE_KEYS):
            following = state["stages"][STAGE_KEYS[next_stage - 1]]
            if following["status"] == "pending":
                next_errors = []
                check_stage(pack_dir, next_stage, next_errors)
                if not next_errors:
                    following.update(status="in_progress", started_at=now)
        return
    if action == "fail":
        if stage not in (4, 5) or state["current_stage"] != stage or entry.get("status") != "in_progress":
            raise StateError("只允许将进行中的阶段 4 或 5 标记为失败")
        entry["status"] = "failed"
        if stage == 4 and state["mode"] in ("manual", "semi-auto"):
            case = state["stages"]["3_case"]
            rounds = case.get("rework_round", 0)
            if type(rounds) is not int or rounds < 0 or case.get("status") != "done":
                raise StateError("阶段 3 状态或回拨次数非法")
            case.update(status="in_progress", rework_round=rounds + 1,
                        started_at=datetime.now(timezone.utc).isoformat())
            case.pop("completed_at", None)
            if state["stages"]["5_review"].get("status") == "done":
                state["stages"]["5_review"]["_tw_rework_pending"] = True
            state["current_stage"] = 3
        return
    if action == "rework":
        active = state["current_stage"] == 5 and entry.get("status") == "in_progress"
        after_gate = (value == "human" and state["current_stage"] == 6
                      and entry.get("status") == "done")
        if stage != 5 or not (active or after_gate):
            raise StateError("只有进行中或刚完成的阶段 5 可提交需修结论")
        if not isinstance(note, str) or not note.strip():
            raise StateError("需修结论必须提供说明")
        if value not in ("human", "auto") or (value == "auto" and state["mode"] == "manual"):
            raise StateError("需修操作来源非法")
        case, run_entry = state["stages"]["3_case"], state["stages"]["4_run"]
        rounds = case.get("rework_round", 0)
        if type(rounds) is not int or rounds < 0 or case.get("status") != "done" or run_entry.get("status") != "done":
            raise StateError("阶段 3/4 状态或回拨次数非法")
        now = datetime.now(timezone.utc).isoformat()
        entry.update(status="done", completed_at=now, human_intervention=(value == "human"),
                     intervention_note=note.strip() if value == "human" else None,
                     review_needed=(value == "auto"), _tw_rework_pending=True)
        case.update(status="in_progress", rework_round=rounds + 1, started_at=now)
        case.pop("completed_at", None)
        run_entry.update(status="pending", human_intervention=None, intervention_note=None)
        for key in ("started_at", "completed_at", "review_needed"):
            run_entry.pop(key, None)
        state["current_stage"] = 3
        return
    if action == "adopt-rework":
        case, run_entry, review = state["stages"]["3_case"], state["stages"]["4_run"], state["stages"]["5_review"]
        rounds = case.get("rework_round", 0)
        if (stage != 3 or state["current_stage"] != 3 or case.get("status") != "in_progress"
                or review.get("status") != "done" or "_tw_rework_pending" in review
                or type(rounds) is not int or rounds < 1 or run_entry.get("status") not in ("done", "failed", "pending")):
            raise StateError("不符合历史返工状态的迁移条件")
        if run_entry["status"] == "done":
            run_entry.update(status="pending", human_intervention=None, intervention_note=None)
            for key in ("started_at", "completed_at", "review_needed"):
                run_entry.pop(key, None)
        review["_tw_rework_pending"] = True
        return
    if action == "enter":
        if state["current_stage"] != stage or entry.get("status") not in ("pending", "failed"):
            raise StateError("当前阶段或状态不允许进入")
        entry["status"] = "in_progress"
        entry["started_at"] = datetime.now(timezone.utc).isoformat()
        return
    if action == "review":
        if entry.get("status") not in ("in_progress", "done"):
            raise StateError("只能审核进行中或已完成的阶段")
        if value not in ("approve", "edit", "skip", "accept", "exit"):
            raise StateError("审核动作非法")
        if value == "exit":
            entry["review_needed"] = True
        elif value == "approve":
            entry["human_intervention"] = False
            entry["intervention_note"] = None
            entry["review_needed"] = False
        else:
            if not isinstance(note, str) or not note.strip():
                raise StateError("人工修改或放行必须提供说明")
            entry["human_intervention"] = True
            entry["intervention_note"] = note.strip()
            entry["review_needed"] = False
        return

    raise StateError("操作非法")


def atomic_update(feature_dir, expected, action, stage=None, value=None, note=None, pack_dir=None):
    if not re.fullmatch(r"[0-9a-f]{64}", expected or ""):
        raise StateError("预期摘要必须是 64 位小写 SHA-256")
    lock = feature_dir / ("." + STATE_FILE + ".lock")
    try:
        lock.mkdir()
    except FileExistsError:
        raise StateError("状态正在更新或存在未清理的锁：%s；核实持有者后人工处理" % lock)
    temporary = None
    committed = False
    try:
        owner = {"pid": os.getpid(), "host": socket.gethostname(),
                 "created": datetime.now(timezone.utc).isoformat()}
        (lock / "owner.json").write_text(json.dumps(owner, ensure_ascii=False), encoding="utf-8")
        old, state = read_snapshot(feature_dir)
        if digest(old) != expected:
            raise StateError("状态已变化，请重新读取并重新决定操作")
        if action in ("complete", "rework"):
            if type(stage) is not int or not 1 <= stage <= len(STAGE_KEYS):
                raise StateError("阶段号非法")
            check_completion_artifacts(feature_dir, pack_dir, stage)
            if action == "complete" and stage == 2 and state.get("mode") == "full-auto":
                try:
                    cases = json.loads((feature_dir / "stage2_cases.json").read_text(encoding="utf-8"))
                except (OSError, ValueError) as exc:
                    raise StateError("无法重新读取录制用例：%s" % exc)
                evidence = cases.get("evidence") if isinstance(cases, dict) else None
                if not isinstance(evidence, dict) or not isinstance(evidence.get("degraded"), bool):
                    raise StateError("录制用例依据状态缺失或非法")
                if evidence["degraded"]:
                    raise StateError("全自动模式不能推进依据降级的录制用例")
        apply_action(state, action, stage, value, note, pack_dir)
        payload = (json.dumps(state, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        state_path = feature_dir / STATE_FILE
        permissions = stat.S_IMODE(state_path.stat().st_mode)
        with tempfile.NamedTemporaryFile(dir=str(feature_dir), prefix=".tw-state-", delete=False) as out:
            temporary = Path(out.name)
            os.chmod(str(temporary), permissions)
            out.write(payload)
            out.flush()
            os.fsync(out.fileno())
        check(temporary)
        if state_path.is_symlink() or digest(state_path.read_bytes()) != expected:
            raise StateError("状态在提交前发生变化，请重新读取")
        try:
            os.replace(str(temporary), str(state_path))
        except OSError as exc:
            raise StateError("状态替换结果不明，请读取状态核对后再操作：%s" % exc)
        temporary = None
        committed = True
        # 在支持目录 fsync 的系统尽力持久化目录项；不把已提交的替换误报为未提交。
        if os.name != "nt":
            try:
                fd = os.open(str(feature_dir), os.O_RDONLY)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
            except OSError:
                pass
        return digest(payload)
    finally:
        if temporary is not None:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass
            except OSError as exc:
                print("WARNING：临时文件清理失败：%s" % exc, file=sys.stderr)
        try:
            (lock / "owner.json").unlink(missing_ok=True)
            lock.rmdir()
        except OSError as exc:
            print("WARNING：%s状态锁清理失败：%s" % ("已提交；" if committed else "", exc), file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--feature-dir", required=True)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("snapshot", help="只读校验状态并输出摘要")
    mode = sub.add_parser("mode")
    mode.add_argument("--expected", required=True)
    mode.add_argument("--value", choices=("manual", "semi-auto", "full-auto"), required=True)
    review = sub.add_parser("review")
    review.add_argument("--expected", required=True)
    review.add_argument("--stage", type=int, required=True)
    review.add_argument("--value", choices=("approve", "edit", "skip", "accept", "exit"), required=True)
    review.add_argument("--note")
    enter = sub.add_parser("enter")
    enter.add_argument("--expected", required=True)
    enter.add_argument("--stage", type=int, required=True)
    complete = sub.add_parser("complete")
    complete.add_argument("--expected", required=True)
    complete.add_argument("--stage", type=int, required=True)
    complete.add_argument("--pack-dir", type=Path, required=True)
    complete.add_argument("--value", choices=("none", "approve", "edit", "skip", "accept", "deferred"), required=True)
    complete.add_argument("--note")
    fail = sub.add_parser("fail")
    fail.add_argument("--expected", required=True)
    fail.add_argument("--stage", type=int, required=True)
    rework = sub.add_parser("rework")
    rework.add_argument("--expected", required=True)
    rework.add_argument("--stage", type=int, choices=(5,), required=True)
    rework.add_argument("--pack-dir", type=Path, required=True)
    rework.add_argument("--note", required=True)
    rework.add_argument("--value", choices=("human", "auto"), required=True)
    adopt = sub.add_parser("adopt-rework")
    adopt.add_argument("--expected", required=True)
    adopt.add_argument("--stage", type=int, choices=(3,), required=True)

    args = parser.parse_args()
    feature_dir = Path(args.feature_dir).expanduser().resolve()
    try:
        if args.action == "snapshot":
            data, _ = read_snapshot(feature_dir)
            print("SHA256：%s" % digest(data))
        else:
            result = atomic_update(feature_dir, args.expected, args.action,
                                   getattr(args, "stage", None), getattr(args, "value", None),
                                   getattr(args, "note", None), getattr(args, "pack_dir", None))
            print("状态已提交；SHA256：%s" % result)
    except (StateError, OSError) as exc:
        print("ERROR：%s" % exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
