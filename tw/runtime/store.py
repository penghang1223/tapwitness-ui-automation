"""Local pilot store. Status reads never create directories or lock files."""

import hashlib
import json
import os
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


class Conflict(ValueError):
    pass


def now():
    return datetime.now(timezone.utc).isoformat()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value):
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def is_relative_to(path, root):
    """Path.is_relative_to for the Python 3.8 legacy validators."""
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True


def inside(root, relative):
    path = Path(relative)
    require(not path.is_absolute() and ".." not in path.parts, f"路径越界: {relative}")
    target = root / path
    require(target.resolve() == target, f"试点不接受符号链接: {target}")
    return target


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"{path}: 重复字段 {key}")
            result[key] = value
        return result

    try:
        value = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: {exc}") from exc
    require(isinstance(value, dict), f"{path}: 顶层必须是对象")
    return value


def replace(path, data):
    replace_bytes(path, (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode())


def replace_bytes(path, data):
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".pending-")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


@contextmanager
def new_directory(target):
    """Publish a complete task while the caller holds the host lock."""
    target.parent.mkdir(exist_ok=True)
    if target.exists():
        raise FileExistsError(f"任务目录已存在 {target}")
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".creating-") as tmp:
        staged = Path(tmp) / "task"
        staged.mkdir(mode=0o700)
        yield staged
        if target.exists():
            raise Conflict("创建期间同名任务已出现")
        staged.rename(target)


@contextmanager
def locked(directory, wait=0):
    try:
        import fcntl
    except ImportError as exc:
        raise ValueError("试写仅支持本地 POSIX 文件锁") from exc
    with inside(directory, ".lock").open("a") as lock:
        deadline = time.monotonic() + wait
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError as exc:
                if time.monotonic() >= deadline:
                    raise Conflict("任务正在提交，请重新 plan") from exc
                time.sleep(0.025)
        yield
