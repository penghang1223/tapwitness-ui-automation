"""Host-side pytest adapter. Only pytest and the standard library are required."""

import hashlib
import json
import os
import sys
import time
from pathlib import Path

import pytest


class Evidence:
    def __init__(self, target, record, run_id, nodeid):
        self.target = target
        self.record = record
        identity = [run_id, nodeid, target["case_id"], target["row_id"]]
        self.owner = hashlib.sha256(json.dumps(identity).encode()).hexdigest()

    def _check(self, key, mode, evaluate):
        rule = self.target["assertions"].get(key)
        results = self.record["checks"].setdefault(key, [])
        results.append(False)
        if not rule or rule["mode"] != mode or len(results) != 1:
            raise AssertionError(f"{key} 未声明、重复或观察模式不符")
        if evaluate(rule) is not True:
            raise AssertionError(f"{key} 断言失败或缺少可验证的观察结果")
        results[-1] = True

    def check(self, key, passed):
        self._check(key, "check", lambda rule: passed)

    def terminal(self, key, completed, present):
        """Both callbacks must return actual bool values, in this order."""
        self._check(key, "terminal", lambda rule: completed() is True and present() is False)

    def never(self, key, watch, trigger, wait=time.sleep):
        """watch installs a continuous observer and yields a latched seen() callback."""
        def evaluate(rule):
            duration = rule["window_ms"] / 1000
            with watch() as seen:
                start = time.monotonic()
                trigger()
                wait(max(0, duration - (time.monotonic() - start)))
                return time.monotonic() - start >= duration and seen() is False
            return False

        self._check(key, "never", evaluate)

    def cleanup(self, actual_owner, remove_owned):
        """Caller must atomically match the owner at deletion, not just the business key."""
        results = self.record["cleanup"]
        results.append(False)
        if (not self.target["write"] or type(actual_owner) is not str
                or actual_owner != self.owner or len(results) != 1):
            raise AssertionError("无法确认本次数据归属或重复清理")
        if remove_owned(self.owner) is not True:
            raise AssertionError("按归属清理未确认成功")
        results[-1] = True


class Recorder:
    def __init__(self, folder):
        request = json.loads((folder / "request.json").read_text(encoding="utf-8"))
        self.folder = folder
        self.run_id = request["run_id"]
        self.targets = request["targets"]
        self.nodes = {}

    def node(self, name):
        return self.nodes.setdefault(name, dict(phases=[], checks={}, cleanup=[]))

    @pytest.fixture
    def tw_evidence(self, request):
        name = request.node.nodeid
        if name not in self.targets:
            pytest.fail("节点未列入 execution.json")
        return Evidence(self.targets[name], self.node(name), self.run_id, name)

    def pytest_runtest_logreport(self, report):
        self.node(report.nodeid)["phases"].append([report.when, report.outcome])

    def pytest_sessionfinish(self, session, exitstatus):
        with (self.folder / "nodes.json").open("x", encoding="utf-8") as stream:
            json.dump(dict(run_id=self.run_id, nodes=self.nodes), stream, ensure_ascii=False)


if __name__ == "__main__":
    sys.path.insert(0, os.getcwd())
    sys.exit(pytest.main(sys.argv[2:], plugins=[Recorder(Path(sys.argv[1]))]))
