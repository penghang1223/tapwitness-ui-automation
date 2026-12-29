"""Explicit state checkpoints, valid only until the next attempted state write."""

import tempfile
from pathlib import Path

from .migration import check_frozen
from .registry import check_claims
from .store import Conflict, digest, inside, now, read_json, replace, replace_bytes, require


def save_state(engine, state):
    # Invalidate before publishing even a run intent. A crash in between may cost
    # a checkpoint, but can never authorize replay of an earlier operation.
    checkpoint = inside(engine.directory, ".recovery/latest.json")
    if checkpoint.exists():
        checkpoint.replace(inside(checkpoint.parent, "superseded.json"))
    replace(engine.path, state)


def validate_inputs(engine, state):
    check_frozen(engine, state)
    files = engine.snapshot(state)
    pending = state["_tw"]["pending_review"]
    if pending:
        require(engine.snapshot(state, pending["files"]) == pending["files"], "待审候选已变")
    return len(files)


def checkpoint(engine, args, policies):
    folder = inside(engine.directory, ".recovery")
    path = inside(folder, "latest.json")
    recovering = args.action == "recover"
    state = read_json(path if recovering else engine.path)
    view = engine.plan(state)
    require(not view["active_run"], "存在未结运行，请先对账")
    key = digest([str(engine.path), state])
    if recovering and args.digest != key:
        raise Conflict("恢复摘要与当前备份不一致")
    validate_inputs(engine, state)
    if not recovering:
        if view["revision"] != args.revision:
            raise Conflict("修订号已过期，先 plan")
        folder.mkdir(mode=0o700, exist_ok=True)
        replace(path, state)
        require(read_json(path) == state, "状态备份重载失败")
        return dict(view, backup=str(path), digest=key), 0

    check_claims(engine, state, policies)
    damaged = None
    if engine.path.exists():
        try:
            read_json(engine.path)
        except ValueError:
            damaged = engine.path.read_bytes()
        else:
            raise Conflict("存在可读取的状态对象，拒绝回退或覆盖")
    evidence = Path(tempfile.mkdtemp(dir=folder, prefix="recovery-"))
    if damaged is not None:
        replace_bytes(evidence / "damaged", damaged)
    replace(evidence / "event.json", dict(at=now(), reason=args.reason, digest=key))
    replace(engine.path, state)
    return dict(view, recovered=True, evidence=str(evidence)), 0
