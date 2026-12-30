"""Check real Skill names, two independent stores, legacy isolation and offline feedback."""

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest

TW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TW))
from runtime.entries import commands, knowledge
from runtime.store import Conflict
from runtime_cli import dispatch, parse_args
from runtime_tests.test_pilot import PilotHost


class EntryTests(PilotHost):
    def request_view(self, *args):
        view, status = dispatch(parse_args([*args, "--project-root", str(self.root)]))
        self.assertEqual(status, 0)
        return view

    def route(self, name, *flags):
        return self.request_view("route", "--entry", name, "--feature", "waybill", *flags)

    def test_all_skills_resolve_without_writes(self):
        entries = self.request_view("entries")["entries"]
        files = {p.parent.name: p for p in (TW.parent / "skills").glob("*/SKILL.md")}
        self.assertEqual(set(entries), set(files))
        self.assertEqual(len(entries), 34)
        self.assertEqual(sum(item["intent"] == "stage" for item in entries.values()), 13)
        for name, spec in entries.items():
            with self.subTest(name=name):
                self.assertIn("route --entry " + name + " ", files[name].read_text(encoding="utf-8"))
                if spec.get("standalone"):
                    view = self.request_view("route", "--entry", name)
                    self.assertEqual(view["scope"], "standalone")
                elif spec["intent"] == "create":
                    self.assertEqual(self.route(name)["action"], "init")
                else:
                    with self.assertRaises(ValueError):
                        self.route(name)
        self.assertEqual(self.route("record-auto", "--single", "--full")["mode"], "full-auto")
        self.assertFalse((self.root / ".claude/tw-pilot").exists())
        original = self.root / ".claude/workflows/waybill"
        original.mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "migrate"):
            self.route("auto")

    def test_two_flows_same_name_and_no_fallback(self):
        self.start()
        standard = self.state
        self.start("record-driven", "full-auto", True)
        before = {p: p.read_bytes() for p in (standard, self.state)}
        for name in ("business-context", "record-capture", "continue", "record-auto"):
            self.assertEqual(self.route(name)["action"], "submit")
        for name in ("record-status", "workflow-status"):
            self.assertEqual(self.route(name)["action"], "inspect")
        self.assertEqual(self.route("workflow-bypass")["action"], "stop")
        self.assertEqual(self.route("ui-test-extend", "--workflow", "record-driven")["action"], "change_plan")
        for entry, flags in (("continue", ["--workflow", "record-driven"]), ("record", []),
                             ("ui-test-diagnosis", []), ("workflow-next", []), ("new-feature", [])):
            with self.assertRaises(ValueError):
                self.route(entry, *flags)
        with self.assertRaises(Conflict):
            self.route("record-review")
        self.assertEqual(before, {p: p.read_bytes() for p in before})
        self.prepare()
        self.write("submit")
        self.assertEqual(self.route("record-auto")["action"], "await_decision")

    def test_stage_mapping_and_legacy_barrier(self):
        sys.path.insert(0, str(TW / "tools"))
        self.addCleanup(sys.path.pop, 0)
        for workflow, writer in (("8-stage", TW / "tools/update_state.py"),
                                 ("record-driven", TW / "workflows/record-driven/tools/update_record_state.py")):
            self.start(workflow)
            plan = self.plan()
            self.assertEqual(self.route(plan["command"].split(":")[1])["stage"], 1)
            tool = importlib.util.spec_from_file_location("writer", writer)
            module = importlib.util.module_from_spec(tool)
            sys.path.insert(0, str(writer.parent))
            try:
                tool.loader.exec_module(module)
            finally:
                sys.path.pop(0)
            original = self.root / ".claude" / self.directory.parent.name / "waybill"
            original.mkdir(parents=True)
            (original / self.state.name).write_bytes(self.state.read_bytes())
            for folder in (self.directory, original):
                with self.assertRaisesRegex(module.StateError, "runtime_cli"):
                    module.read_snapshot(folder)

    def test_packs_and_progressive_lookup(self):
        for path in (TW / "packs").glob("*/pack.yaml"):
            pack = path.parent.name
            result = knowledge(TW, pack, ["2"], 1)
            self.assertTrue(result["read_only"])
            self.assertLessEqual(len(result["matches"]), 1)
        result = self.request_view("knowledge", "--pack", "playwright-python", "--term", "iframe")
        self.assertGreater(result["count"], 0)
        lines = (TW / result["path"]).read_text(encoding="utf-8").splitlines()
        self.assertIn(result["matches"][0]["symptom"], lines[result["matches"][0]["line"] - 1])
        with self.assertRaises(ValueError):
            knowledge(TW, "../", ["timeout"], 3)
        with self.assertRaises(ValueError):
            knowledge(TW, "playwright-python", [], 3)

    def test_local_feedback_dedup_and_preview(self):
        command = [sys.executable, "-IB", str(TW / "tools/submit_feedback.py"),
                   "--project-root", str(self.root)]
        def call(*args, status=0):
            proc = subprocess.run([*command, *args], capture_output=True, text=True, cwd=self.root)
            self.assertEqual(proc.returncode, status, proc.stdout + proc.stderr)
            return proc.stdout

        event = ["--enqueue", "4", "弹窗遮挡", "层级错误", "联系 demo@example.test", "web", "waybill"]
        call(*event)
        queue = self.root / ".claude/tw_feedback.md"
        items = json.loads(call("--status", "--feature", event[-1]))["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["status"], "待提交")
        self.assertFalse(json.loads(call("--status", "--feature", "other"))["items"])
        call("--status", "--yes", status=2)
        snapshot = queue.read_bytes()
        self.assertNotIn("demo@example.test", snapshot.decode())
        call(*event)
        call(*event[:4], "其他方案", *event[5:], status=1)
        call(*event, "--yes", status=2)
        self.assertIn("预览校验值", call("--dry-run"))
        self.assertIn("关闭", call("--yes"))
        self.assertEqual(queue.read_bytes(), snapshot)
        self.assertFalse((queue.parent / "tw_feedback_submitted.json").exists())
