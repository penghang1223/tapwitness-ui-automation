"""Host-wide coordination. Only task state is authoritative, never the dashboard."""

import re
import unicodedata
from contextlib import contextmanager
from pathlib import Path

from .store import Conflict, digest, inside, locked, read_json, replace_bytes, require


@contextmanager
def host_lock(root, create=False):
    pilot = inside(root, ".claude/tw-pilot")
    if create:
        pilot.mkdir(mode=0o700, exist_ok=True)
    with locked(pilot, wait=3):
        if create:
            ignore = inside(pilot, ".gitignore")
            if not ignore.exists():
                replace_bytes(ignore, b"*\n")
            require(ignore.read_text().strip() == "*", "请先核对试点目录的 Git 忽略规则")
        yield pilot


def tasks(pilot, policy, exclude=None):
    folder = inside(pilot, policy.DIRECTORY)
    if not folder.exists():
        return
    for child in sorted(folder.iterdir()):
        if child == exclude or child.name.startswith(".") or not child.is_dir():
            continue
        require(re.fullmatch("[a-z][a-z0-9_]*", child.name), f"无法识别任务目录 {child}")
        path = inside(child, Path(policy.TEMPLATE).name)
        state = read_json(path)
        meta = state["_tw"]
        n = state["current_stage"]
        require(state["feature"] == child.name and meta["workflow_id"] == policy.ID
                and meta["state_schema"] == 2 and type(meta["revision"]) is int
                and type(n) is int and 1 <= n <= policy.END
                and meta["phase"] in ("ready", "running", "awaiting_review", "blocked", "finished")
                and (meta["phase"] == "finished") == (n == policy.END)
                and (meta["phase"] == "running") == bool(meta["active_run"]),
                f"任务状态无效 {path}")
        yield child, state


def claims(meta):
    if meta["phase"] == "finished" or (meta.get("released") and meta["phase"] == "blocked"):
        return set()
    paths = set(meta.get("reserved", [])).union(meta["code"], meta.get("suite", {}))
    if meta["active_run"]:
        paths.update(meta["active_run"]["inputs"])
    return {unicodedata.normalize("NFC", str(Path(key))).casefold() for key in paths}


def check_claims(engine, state, policies):
    """Call inside host_lock, before persisting new reservations or a run intent."""
    wanted = claims(state["_tw"])
    if not wanted:
        return
    for policy in policies:
        for folder, other in tasks(engine.directory.parents[1], policy, exclude=engine.directory):
            overlap = wanted & claims(other["_tw"])
            if overlap:
                raise Conflict(f"{policy.ID}/{folder.name} 已占用 {sorted(overlap)}")


def reconcile(pilot, policy, apply=False):
    path = inside(pilot, policy.DIRECTORY + "/dashboard.md")
    rows = []
    for child, state in tasks(pilot, policy):
        meta = state["_tw"]
        phase = meta["phase"]
        if meta.get("disposition") == "accepted_with_risk":
            phase = "accepted_with_risk"
        rows.append((state["current_stage"], child.name, phase, meta["revision"]))
    done = sum(n == policy.END for n, *_ in rows)
    risk = sum(phase == "accepted_with_risk" for _, _, phase, _ in rows)
    lines = [f"**{done} / {len(rows)} 完成** | **{len(rows)-done} 进行中** | **0 未启动**",
             "", f"其中带风险放行 {risk} 项。仅统计流程进度。", ""]
    previous = None
    for stage, feature, phase, revision in sorted(rows):
        if stage != previous:
            lines.append("## 完成" if stage == policy.END else f"## 阶段 {stage}")
            previous = stage
        lines.append(f"- {feature} — {phase} (r{revision})")
    content = "\n".join(lines) + "\n"
    marker = "\n<!-- tw-pilot "
    expected = content + marker + digest(content) + " -->\n"
    old = path.read_bytes().decode() if path.exists() else None
    changed = old != expected
    if apply and changed:
        if old is not None:
            body, _, checksum = old.rpartition(marker)
            if checksum != digest(body) + " -->\n":
                raise Conflict("看板含手动修改，请保存差异并移走旧看板后重建")
        path.parent.mkdir(exist_ok=True)
        replace_bytes(path, expected.encode())
    return dict(workflow=policy.ID, dashboard=str(path), total=len(rows), completed=done,
                accepted_with_risk=risk, changed=changed, written=apply and changed, read_only=not apply)


def projected(engine, result):
    """A stale view must never make a committed operation look like a failed write."""
    view, status = result
    try:
        reconcile(engine.directory.parents[1], engine.policy, apply=True)
    except (OSError, ValueError, KeyError, AttributeError, TypeError) as exc:
        view = dict(view, dashboard_warning=f"{exc}，修复后执行 reconcile --apply")
    return view, status
