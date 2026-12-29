"""Regression tests for read-only legacy migration advice."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TW = Path(__file__).resolve().parents[1]


class PreviewTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.claude = self.root / ".claude"
        self.claude.mkdir()
        (self.claude / "project_profile.md").write_text(
            "---\npack: playwright-python\nrun: {base_url: 'https://demo.test'}\n---\n")

    def seed(self, record, cursor, mode="semi-auto"):
        self.workflow = "record-driven" if record else "8-stage"
        template = TW / ("workflows/record-driven/templates/record_state.json" if record
                         else "templates/_template/state.json")
        folder = self.claude / ("record-workflows" if record else "workflows")
        self.file = folder / "shipment" / template.name
        self.file.parent.mkdir(parents=True)
        self.pointer = folder / ".current"
        self.pointer.write_text("shipment")
        state = json.loads(template.read_text())
        state.update(feature="shipment", current_stage=cursor, mode=mode)
        for i, entry in enumerate(state["stages"].values(), 1):
            entry["status"] = "done" if i < cursor else "in_progress" if i == cursor else "pending"
        return state

    def snapshot(self):
        return {str(p.relative_to(self.root)): p.read_bytes() if p.is_file() else None
                for p in self.root.rglob("*")}

    def preview(self, state, code=3, dry=True):
        self.file.write_text(json.dumps(state))
        before = self.snapshot()
        result = subprocess.run(
            [sys.executable, "-IB", str(TW / "runtime_cli.py"), "migrate", "--workflow",
             self.workflow, "--project-root", str(self.root), "--feature", "shipment"] +
            (["--dry-run"] if dry else []), cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        self.assertEqual(before, self.snapshot())
        item = json.loads(result.stdout)
        if dry:
            self.assertTrue(item["read_only"])
            self.assertTrue(item["requires_manual_confirmation"])
            self.assertEqual(item["writes"], [])
            self.assertEqual(item["verification"], "unknown")
        return item

    def test_clean_read_only_and_unsupported_write(self):
        state = self.seed(False, 1)
        self.assertIn("dry-run", self.preview(state, dry=False)["error"])
        view = self.preview(state, 0)
        self.assertEqual(view["proposed_stage"], 1)
        self.assertEqual(view["source_digest"], self.preview(state, 0)["source_digest"])
        self.pointer.write_text("other")
        self.assertEqual(self.preview(state)["proposed_action"], "manual_reconciliation")


    def cli(self, *args, status=0):
        proc = subprocess.run([sys.executable, "-IB", str(TW / "runtime_cli.py"), *args,
                               "--workflow", self.workflow, "--project-root", str(self.root),
                               "--feature", "shipment"], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(proc.returncode, status, proc.stderr + proc.stdout)
        return json.loads(proc.stdout)

    def test_copy_rollback_restore_and_freeze(self):
        state = self.seed(False, 2)
        state["created"] = "2024-01-01T00:00:00Z"
        state["stages"]["1_business"].update(human_intervention=True, intervention_note="改过范围")
        dashboard = self.pointer.parent / "dashboard.md"
        dashboard.write_text("旧看板")
        case = self.file.parent / "stage1_cases.json"
        case.write_text(json.dumps(dict(feature="shipment", workflow=self.workflow, cases=[{"id": "A"}])))
        for name in ("stage1_business.md", "stage1_cases.md"):
            (self.file.parent / name).write_text("已有业务记录")
        preview = self.preview(state, 0)
        self.assertEqual(preview["resume_stage"], 1)
        self.assertFalse(preview["apply_blockers"])
        options = ["--source-digest", preview["source_digest"], "--reason", "已暂停旧入口"]
        original = self.snapshot()
        result = self.cli("migrate", "--apply", *options)
        self.assertEqual((result["stage"], result["revision"]), (1, 0))
        backup = Path(result["backup"])
        directory = Path(result["directory"])
        self.assertEqual((backup / "files/state.json").read_bytes(), self.file.read_bytes())
        self.assertEqual((backup / "shared/dashboard.md").read_text(), "旧看板")
        self.assertEqual((directory / case.name).read_bytes(), case.read_bytes())
        self.assertIsNone(self.cli("validate")["verification"])
        self.assertEqual(self.cli("validate", "--require-assertions", status=6)["evidence_level"], "files")
        self.assertEqual(original, {k: v for k, v in self.snapshot().items() if "tw-pilot" not in k})
        self.cli("migrate", "--apply", *options, status=3)
        dashboard.write_text("其他任务更新")
        self.pointer.write_text("another")
        archive = Path(self.cli("rollback", *options)["archive"])
        self.assertFalse(directory.exists())
        self.assertTrue(archive.is_dir())
        self.assertEqual(dashboard.read_text(), "其他任务更新")
        self.assertEqual(self.pointer.read_text(), "another")
        self.assertTrue(self.cli("restore", *options)["restored"])
        self.assertFalse(archive.exists())
        self.assertEqual(self.cli("plan")["stage"], 1)
        case.write_text(case.read_text() + " ")
        submit = ["submit", "--op-id", "first", "--revision", "0"]
        self.cli(*submit, status=4)
        case.write_bytes((directory / case.name).read_bytes())
        self.assertEqual(self.cli(*submit)["action"], "await_decision")
        self.cli("rollback", *options, status=4)
        self.assertEqual(self.cli("plan")["revision"], 1)

    def test_stale_drafts_backup_and_code(self):
        state = self.seed(False, 1)
        file = self.file.parent / "stage1_business.md"
        file.write_text("draft")
        test = self.root / "test_local.py"
        test.write_text("pass")
        self.file.write_text(json.dumps(state))
        args = ["--test", test.name]
        preview = self.cli("migrate", "--dry-run", *args)
        options = ["--source-digest", preview["source_digest"], "--reason", "已核对"]
        file.write_text("new")
        self.cli("migrate", "--apply", *options, *args, status=4)
        self.assertFalse((self.claude / "tw-pilot").exists())
        file.write_text("draft")
        test.write_text("pass\n")
        self.cli("migrate", "--apply", *options, *args, status=4)
        test.write_text("pass")
        view = self.cli("migrate", "--apply", *options, *args)
        directory = Path(view["directory"])
        (directory / file.name).write_text("changed")
        self.cli("rollback", *options, status=4)
        (directory / file.name).write_text("draft")
        (Path(view["backup"]) / "files/state.json").write_text("{}")
        self.cli("rollback", *options, status=3)
        self.cli("validate", status=3)
        self.assertTrue(directory.exists())

    def test_record_preserves_rework_and_capture(self):
        state = self.seed(True, 2, "full-auto")
        state["stages"]["3_case"]["rework_round"] = 2
        (self.file.parent / "stage1_record.md").write_text("真实录制")
        (self.file.parent / "recorded").mkdir()
        file = self.file.parent / "recorded/take.py"
        file.write_text("page.click('start')")
        view = self.preview(state, 0)
        self.assertEqual(view["resume_stage"], 2)
        options = ["--source-digest", view["source_digest"], "--reason", "冻结"]
        result = self.cli("migrate", "--apply", *options)
        self.assertEqual(result["stage"], 2)
        directory = Path(result["directory"])
        current = json.loads((directory / self.file.name).read_text())
        self.assertEqual(current["stages"]["3_case"]["rework_round"], 2)
        self.assertTrue(current["stages"]["1_capture"]["review_needed"])
        self.assertFalse(current["_tw"]["receipts"])
        self.assertEqual(self.cli("validate")["checked_files"], 2)
        self.cli("rollback", *options)
        self.cli("restore", *options)
        self.assertEqual(self.cli("plan")["stage"], 2)

    def test_early_advance_and_failed_verification(self):
        state = self.seed(False, 4)
        state["stages"]["3_assertion"]["review_needed"] = True
        view = self.preview(state)
        self.assertEqual(view["pending_stages"], [3])
        self.assertEqual(view["proposed_stage"], 3)
        state["stages"]["3_assertion"].pop("review_needed")
        state["stages"]["4_case"]["status"] = "done"
        state["stages"]["5_verify"]["status"] = "failed"
        state["stages"]["6_e2e"]["status"] = "in_progress"
        state["current_stage"] = 6
        self.assertEqual(self.preview(state)["proposed_action"], "diagnose_before_repair")

    def test_final_review_vs_deferred_and_limit(self):
        state = self.seed(True, 6)
        state["stages"]["5_review"]["review_needed"] = True
        self.assertEqual(self.preview(state)["proposed_stage"], 5)
        state["mode"] = "full-auto"
        view = self.preview(state)
        self.assertEqual(view["deferred_stages"], [5])
        self.assertEqual(view["proposed_action"], "archive_unverified")
        state["stages"]["1_capture"]["review_needed"] = True
        state["expansion_mode"] = "single"
        self.assertEqual(self.preview(state)["pending_stages"], [1])
        state["stages"]["3_case"]["rework_round"] = 3
        self.assertEqual(self.preview(state)["proposed_action"], "manual_reconciliation")
