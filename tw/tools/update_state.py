#!/usr/bin/env python3
"""8 阶段工作流的部分状态操作：摘要、模式、审查与跳过。"""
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
import validate_workflow as validator
from runtime.capability import check_stage as check_slot
STAGE_KEYS, STAGE_ARTIFACTS = validator.STAGE_KEYS, validator.DEFAULT_ARTIFACTS

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, OSError):
    pass

ROOT = Path(__file__).resolve().parents[2]
STATE_FILE = "state.json"


class StateError(Exception):
    pass


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check(path):
    # Validate the candidate before replacing the authoritative legacy JSON.
    validator.errors.clear()
    validator.warnings.clear()
    try:
        validator.validate_feature(path.parent, STAGE_ARTIFACTS, state_file=path)
    except (TypeError, AttributeError, KeyError, ValueError, IndexError) as exc:
        raise StateError(f"状态校验异常 {exc}") from exc
    if validator.errors:
        raise StateError("状态校验失败：" + "；".join(validator.errors))


def check_stage(pack_dir, stage, errors):
    return check_slot(pack_dir, stage, errors)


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
        raise StateError("域包能力检查失败：" + "；".join(errors))
    artifacts = cfg.get("artifacts")
    declared = artifacts.get(str(stage)) if isinstance(artifacts, dict) else None
    required = STAGE_ARTIFACTS[STAGE_KEYS[stage - 1]]
    if (not isinstance(declared, list) or not all(isinstance(v, str) and v for v in declared)
            or not set(required).issubset(set(declared))):
        raise StateError("域包阶段产物声明缺失或非法")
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
    if stage in (1, 3):
        try:
            result = subprocess.run([sys.executable, str(ROOT / "tw/tools/validate_artifacts.py"),
                                     "--workflow", "8-stage", "--feature-dir", str(feature_dir),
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
        if state["stages"]["5_verify"]["status"] == "failed":
            first = next((i for i, key in enumerate(STAGE_KEYS, 1)
                          if state["stages"][key]["status"] not in ("done", "skipped")), 9)
            state["current_stage"] = 4 if value in ("manual", "semi-auto") and first >= 4 else first
        return
    if type(stage) is not int or not 1 <= stage <= len(STAGE_KEYS):
        raise StateError("阶段号非法")
    entry = state["stages"][STAGE_KEYS[stage - 1]]
    if action == "complete":
        if state["current_stage"] != stage or entry.get("status") != "in_progress":
            raise StateError("只能完成当前进行中的阶段")
        if value not in ("none", "approve", "edit", "skip", "deferred"):
            raise StateError("审查结论非法")
        if stage in (1, 3, 4) and value == "none":
            raise StateError("该阶段要求审查结论")
        if value == "deferred" and state["mode"] == "manual":
            raise StateError("手动模式不能延后强制审查")
        if value in ("edit", "skip") and (not isinstance(note, str) or not note.strip()):
            raise StateError("人工修改或跳过审查必须提供说明")
        if value in ("edit", "skip"):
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
        next_stage = next((i for i, key in enumerate(STAGE_KEYS, 1)
                           if state["stages"][key]["status"] not in ("done", "skipped")), 9)
        if (state["mode"] in ("manual", "semi-auto")
                and state["stages"]["5_verify"]["status"] == "failed" and next_stage >= 4):
            next_stage = 4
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
        if stage != 5 or state["current_stage"] != 5 or entry.get("status") != "in_progress":
            raise StateError("只允许将进行中的阶段 5 标记为失败")
        entry["status"] = "failed"
        state["current_stage"] = 4 if state["mode"] in ("manual", "semi-auto") else 5
        return
    if action == "rework":
        if (stage != 4 or state["current_stage"] != 4 or entry.get("status") != "done"
                or state["stages"]["5_verify"].get("status") != "failed"):
            raise StateError("只允许将阶段 5 失败后的阶段 4 重新设为进行中")
        entry.update(status="in_progress", started_at=datetime.now(timezone.utc).isoformat())
        entry.pop("completed_at", None)
        return
    if action == "enter":
        special = (stage == 5 and state["current_stage"] == 4
                   and state["stages"]["4_case"]["status"] == "done"
                   and entry.get("status") == "failed")
        if ((state["current_stage"] != stage and not special)
                or entry.get("status") not in ("pending", "failed")):
            raise StateError("当前阶段或状态不允许进入")
        entry["status"] = "in_progress"
        entry["started_at"] = datetime.now(timezone.utc).isoformat()
        if special:
            state["current_stage"] = 5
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
    if action == "bypass":
        if entry.get("status") not in ("pending", "in_progress"):
            raise StateError("只能跳过 pending 或 in_progress 阶段")
        if not isinstance(note, str) or len(note.strip()) < 5:
            raise StateError("跳过原因至少 5 个字符")
        timestamp = datetime.now(timezone.utc).isoformat()
        entry.update(status="skipped", human_intervention=True, intervention_note=note.strip())
        state["bypasses"].append({"stage": stage, "reason": note.strip(), "timestamp": timestamp})
        state["current_stage"] = next((i for i, key in enumerate(STAGE_KEYS, 1)
                                       if state["stages"][key]["status"] not in ("done", "skipped")),
                                      len(STAGE_KEYS) + 1)
        if (state["mode"] in ("manual", "semi-auto")
                and state["stages"]["5_verify"]["status"] == "failed"
                and state["current_stage"] >= 4):
            state["current_stage"] = 4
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
        if action == "complete":
            if type(stage) is not int or not 1 <= stage <= len(STAGE_KEYS):
                raise StateError("阶段号非法")
            check_completion_artifacts(feature_dir, pack_dir, stage)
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
    complete.add_argument("--value", choices=("none", "approve", "edit", "skip", "deferred"), required=True)
    complete.add_argument("--note")
    fail = sub.add_parser("fail")
    fail.add_argument("--expected", required=True)
    fail.add_argument("--stage", type=int, required=True)
    rework = sub.add_parser("rework")
    rework.add_argument("--expected", required=True)
    rework.add_argument("--stage", type=int, choices=(4,), required=True)
    bypass = sub.add_parser("bypass")
    bypass.add_argument("--expected", required=True)
    bypass.add_argument("--stage", type=int, required=True, help="实际跳过阶段（命令的 target_stage 减一）")
    bypass.add_argument("--note", required=True)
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
