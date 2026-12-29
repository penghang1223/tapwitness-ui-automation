"""Run with unittest discover. TW_TEST_PYTHON enables the real pytest round trips."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TW = Path(__file__).resolve().parents[1]
HOST = os.environ.get("TW_TEST_PYTHON")
PASSING_TEST = 'def test_save(tw_evidence): tw_evidence.terminal("A01", lambda: True, lambda: False)\n'
sys.path.insert(0, str(TW))
from runtime.contracts import junit
from runtime.store import locked
from runtime_cli import dispatch, parse_args


class PilotHost(unittest.TestCase):
    def setUp(self):
        self.new_host()

    def new_host(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / ".claude").mkdir()
        self.profile = self.root / ".claude/project_profile.md"
        self.profile.write_text("---\npack: playwright-python\nrun: {base_url: 'https://example.test'}\n---\n",
                                encoding="utf-8")
        (self.root / "test_web.py").write_text(PASSING_TEST)
        (self.root / "page.py").write_text("selector = 'old'\n")
        self.number = 0

    def start(self, workflow="8-stage", mode="semi-auto", single=False):
        self.wf = workflow
        self.args = ["--project-root", str(self.root), "--feature", "waybill", "--workflow", workflow]
        result, status = dispatch(parse_args(["init", *self.args, "--mode", mode,
                                             *(["--single"] if single else [])]))
        self.assertEqual(status, 0)
        self.directory = Path(result["directory"])
        self.record = workflow == "record-driven"
        self.state = self.directory / ("record_state.json" if self.record else "state.json")
        self.cases = self.directory / ("stage2_cases.json" if self.record else "stage1_cases.json")
        self.assertions = self.directory / "stage3_assertions.json"
        self.single = single

    def cli(self, *args, status=0):
        proc = subprocess.run([sys.executable, "-IB", str(TW / "runtime_cli.py"), *self.args, *args],
                              cwd=self.root, capture_output=True, text=True)
        self.assertEqual(proc.returncode, status, proc.stderr + proc.stdout)
        return json.loads(proc.stdout)

    def plan(self):
        return dispatch(parse_args(["plan", *self.args]))[0]

    def request(self, action, *options):
        self.number += 1
        return [action, "--revision", str(self.plan()["revision"]), "--op-id", f"op{self.number}", *options]

    def write(self, action, *options, status=0):
        result, code = dispatch(parse_args([*self.args, *self.request(action, *options)]))
        self.assertEqual(code, status, result)
        return result

    def decide(self, decision="approve", *options, status=0):
        return self.write("decide", "--decision", decision, "--digest",
                          self.plan()["pending_review"]["digest"], *options, status=status)

    def prepare(self):
        plan = self.plan()
        assertion = dict(id="A01", point="上限 50 字", case_id="TC01", assertion_type="negative",
                         observation="terminal", wait_condition="校验结束", route=["UI"])
        data_plan = dict(access="read", data_source="fixture", cleanup="none")
        case = dict(id="TC01", title="拒绝 51 字", evidence="规则 1", evidence_level="confirmed",
                    steps=["填写 51 字", "提交"], implemented=False)
        if self.record:
            case.update(assertions=[assertion], data_plan=data_plan)
        for name in plan["files"]:
            path = self.directory / name
            if path == self.cases:
                value = dict(cases=[case], feature="waybill", workflow=self.wf,
                             source_record="recorded/flow.py", evidence=dict(degraded=False),
                             expansion_mode="single" if self.single else "full")
                path.write_text(json.dumps(value))
            elif path == self.assertions:
                path.write_text(json.dumps(dict(assertions=[assertion])))
            elif name == "stage2_data.json":
                path.write_text(json.dumps(dict(plans={"TC01": data_plan})))
            elif name == "execution.json":
                path.write_text(json.dumps(dict(nodes=[dict(case_id="TC01", nodeid="test_web.py::test_save")])))
            else:
                path.write_text("reviewed content\n")
        if self.record and plan["stage"] == 1:
            (self.directory / "recorded").mkdir(exist_ok=True)
            (self.directory / "recorded/flow.py").write_text("page.click('save')\n")
        if plan["action"] == "implement":
            data = json.loads(self.cases.read_text())
            data["cases"][0]["implemented"] = True
            self.cases.write_text(json.dumps(data))
            if not self.record:
                data = json.loads(self.assertions.read_text())
                data["assertions"][0]["stage4_implemented"] = True
                self.assertions.write_text(json.dumps(data))
            return ["--test", "test_web.py", "--source", "page.py"]
        if self.record and plan["stage"] == 5:
            return ["--reviewer", "independent", "--conclusion", "pass"]
        return []

    def until(self, stage, action="submit"):
        for _ in range(24):
            plan = self.plan()
            if (plan["stage"], plan["action"]) == (stage, action):
                return
            if plan["action"] == "await_decision":
                self.decide()
            elif plan["action"] == "run":
                extra = ["--suite", "test_web.py"] if plan["stage"] == 6 else []
                self.write("run", "--python", HOST, *extra)
            else:
                self.write("submit", *self.prepare())
        self.fail(self.plan())


class Pilot(PilotHost):
    def test_invalid_paths_and_config(self):
        self.start()
        self.cli("init", status=5)
        self.cli("plan", "--feature", "../escape", status=3)
        for profile in ("pack: missing", "pack: [", "pack: playwright-python\nsubsystems: {a: {}}",
                        "pack: playwright-python\npack: playwright-python"):
            self.profile.write_text("---\n" + profile + "\n---\n")
            self.cli("doctor", status=3)

    def test_resume_approval_and_idempotency(self):
        self.start()
        self.until(3, "await_decision")
        before = self.cli("plan")
        self.assertEqual(before["pending_review"]["gate"], "assertions")
        self.cli(*self.request("submit"), status=3)
        event = self.request("decide", "--digest", before["pending_review"]["digest"],
                             "--decision", "approve")
        self.assertEqual(self.cli(*event)["action"], "plan_code")
        self.assertTrue(self.cli(*event)["replay"])
        self.cli(*event, "--reason", "different", status=4)
        self.cli(*event, "--op-id", "stale", status=4)
        self.until(4, "await_decision")
        self.assertEqual(self.cli("plan")["pending_review"]["gate"], "plan")
        (self.directory / "stage4_plan.md").write_text("new plan")
        self.cli(*self.request("decide", "--decision", "approve", "--digest",
                               self.plan()["pending_review"]["digest"]), status=4)
        self.decide("revise")
        self.assertEqual(self.plan()["action"], "plan_code")
        with locked(self.directory):
            self.cli(*self.request("submit"), status=4)

    def test_frozen_expected_value_but_not_locator(self):
        self.start()
        self.until(4, "implement")
        args = self.prepare()
        value = json.loads(self.assertions.read_text())
        row = value["assertions"][0]
        for field, replacement in (("point", "上限 100 字"), ("assertion_type", "conditional")):
            old, row[field] = row[field], replacement
            self.assertions.write_text(json.dumps(value))
            self.cli(*self.request("submit", *args), status=3)
            row[field] = old
        row["selector_source"] = "page.py:1"
        self.assertions.write_text(json.dumps(value))
        self.assertEqual(self.write("submit", *args)["action"], "run")
        self.cli("validate", "--require-pass", status=6)


    def test_cross_workflow_process_race(self):
        commands = []
        for workflow, stage in [("8-stage", 4), ("record-driven", 3)]:
            self.start(workflow, "full-auto")
            self.until(stage, "implement")
            commands.append([sys.executable, "-IB", str(TW / "runtime_cli.py"), *self.args,
                             *self.request("reserve", "--source", "page.py", "--test", workflow + ".py")])
        procs = [subprocess.Popen(cmd, cwd=self.root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  text=True) for cmd in commands]
        results = [p.communicate(timeout=20) for p in procs]
        codes = [p.returncode for p in procs]
        self.assertEqual(sorted(codes), [0, 4], results)
        self.assertIn("page.py", json.loads(results[codes.index(4)][0])["error"])
        winner = commands[codes.index(0)]
        self.assertTrue(json.loads(subprocess.check_output(winner, cwd=self.root))["replay"])
        loser = commands[codes.index(4)]
        loser[loser.index("page.py")] = "independent.py"
        self.assertIn("independent.py", json.loads(subprocess.check_output(loser, cwd=self.root))["reserved"])

    def test_same_revision_competing_processes(self):
        self.start()
        self.prepare()
        requests = [self.request("submit") for _ in range(2)]
        procs = [subprocess.Popen([sys.executable, "-IB", str(TW / "runtime_cli.py"), *self.args, *event],
                                  cwd=self.root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  text=True) for event in requests]
        outputs = [p.communicate(timeout=20) for p in procs]
        self.assertEqual(sorted(p.returncode for p in procs), [0, 4], outputs)
        self.assertEqual(self.plan()["revision"], 1)
        self.assertEqual(len(json.loads(self.state.read_text())["_tw"]["receipts"]), 1)

    def test_interrupted_initialization_is_not_visible(self):
        from unittest.mock import patch
        with patch("runtime_cli.replace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.start()
        self.assertFalse((self.root / ".claude/tw-pilot/workflows/waybill").exists())
        self.start()
        self.assertEqual(self.plan()["revision"], 0)

    def test_manual_run_report_is_preserved(self):
        from unittest.mock import patch
        self.start()
        self.until(5, "run")
        report = self.directory / self.plan()["files"][0]
        report.write_text("备注")
        self.cli(*self.request("run", "--python", sys.executable), status=4)
        self.assertEqual(self.plan()["attempts"], 0)
        report.unlink()

        def edited(*args):
            report.write_text("运行中修改")
            return dict(outcome="passed")

        with patch("runtime_cli.execute_tests", side_effect=edited):
            view = self.write("run", "--python", sys.executable, status=6)
        self.assertEqual(view["run_result"]["outcome"], "unverified")
        self.assertEqual(report.read_text(), "运行中修改")

    def test_reservation_and_submit_consistency(self):
        self.start()
        self.until(4, "implement")
        self.write("reserve", "--test", "new.py", "--source", "Page.py")
        args = self.prepare()
        self.cli(*self.request("submit", *args), status=3)
        self.start("record-driven")
        self.until(3, "implement")
        self.cli(*self.request("submit", *self.prepare()), status=4)
        self.cli(*self.request("reserve", "--test", "../outside.py"), status=3)
        self.assertEqual(self.plan()["reserved"], [])
        self.write("reserve", "--test", "another.py")
        self.assertEqual(self.plan()["reserved"], ["another.py"])

    def test_dashboard_rebuild_and_manual_edits(self):
        self.start()
        board = self.directory.parent / "dashboard.md"
        original = board.read_bytes()
        self.start("record-driven")
        record = self.directory.parent / "dashboard.md"
        record.unlink()
        self.assertTrue(self.cli("reconcile")["changed"])
        self.assertFalse(record.exists())
        self.assertTrue(self.cli("reconcile", "--apply")["written"])
        self.assertFalse(self.cli("reconcile", "--apply")["written"])
        self.assertIn("0 / 1 完成", record.read_text())
        record.write_text("用户备注")
        self.prepare()
        view = self.write("submit")
        self.assertIn("dashboard_warning", view)
        self.assertEqual(self.plan()["phase"], "awaiting_review")
        self.cli("reconcile", "--apply", status=4)
        self.assertEqual(record.read_text(), "用户备注")
        self.assertEqual(board.read_bytes(), original)

    def test_invalid_files_and_ids(self):
        self.start()
        self.prepare()
        for payload in ("", "{}", "{", "[]"):
            self.cases.write_text(payload)
            self.cli(*self.request("submit"), status=3)
        self.prepare()
        self.until(3)
        self.prepare()
        item = dict(id="A01", case_id="TC01", point="required")
        for rows in ([], [item, item], [dict(item, case_id="unknown")]):
            self.assertions.write_text(json.dumps({"assertions": rows}))
            self.cli(*self.request("submit"), status=3)
        self.assertEqual(self.plan()["stage"], 3)

    def test_isolation_single_and_degraded(self):
        self.start()
        old = self.state
        snapshot = old.read_bytes()
        self.start("record-driven", "full-auto", True)
        self.prepare()
        self.assertEqual(self.write("submit")["pending_review"]["gate"], "capture")
        self.decide()
        self.prepare()
        self.cases.write_text(self.cases.read_text().replace("false", "true"))
        self.cli(*self.request("submit"), status=3)
        self.assertEqual(old.read_bytes(), snapshot)
        self.assertFalse((self.root / ".claude/workflows").exists())

    def test_count_only_real_executions(self):
        path = self.root / "report.xml"
        for rows, code, expected in [
            ("", 0, "unverified"), ("<testcase><skipped/></testcase>", 0, "unverified"),
            ("<testcase><failure/></testcase>", 0, "failed"),
            ("<testcase/>", 5, "unverified"), ("<testcase/>", 0, "passed")
        ]:
            path.write_text("<testsuite>" + rows + "</testsuite>")
            self.assertEqual(junit(path, code)["outcome"], expected)

    @unittest.skipUnless(HOST, "set TW_TEST_PYTHON to a Python with pytest")
    def test_end_to_end_both_workflows(self):
        for workflow, end in (("8-stage", 9), ("record-driven", 6)):
            self.start(workflow)
            self.until(end, "finished")
            self.assertEqual(self.cli("validate", "--require-pass")["stage"], end)
            self.assertEqual(self.cli("validate", "--require-assertions")["stage"], end)

    @unittest.skipUnless(HOST, "set TW_TEST_PYTHON to a Python with pytest")
    def test_failure_retry_and_regression(self):
        self.start(mode="full-auto")
        test = self.root / "test_web.py"
        test.write_text("def test_save(): assert False\n")
        self.until(5, "run")
        event = self.request("run", "--python", HOST)
        result = self.cli(*event, status=6)
        self.assertEqual(result["phase"], "blocked")
        self.assertTrue(self.cli(*event, status=6)["replay"])
        self.cli(*self.request("submit"), status=3)
        test.write_text(PASSING_TEST)
        self.write("retry", "--reason", "修复脚本")
        self.until(6, "run")
        (self.root / "test_reg.py").write_text("def test_reg(): assert False\n")
        result = self.write("run", "--python", HOST, "--suite", "test_reg.py", status=6)
        self.assertEqual((result["stage"], result["reason"]), (5, "regression_failed"))
        self.write("retry", "--reason", "环境恢复")
        self.until(9, "finished")

    @unittest.skipUnless(HOST, "set TW_TEST_PYTHON to a Python with pytest")
    def test_record_review_and_limit(self):
        self.start("record-driven")
        for i in range(3):
            self.until(5)
            self.prepare()
            self.write("submit", "--reviewer", "other", "--conclusion", "needs_fix")
            self.assertEqual(self.cli("plan")["action"], "await_decision")
            self.cli(*self.request("decide", "--decision", "approve", "--digest",
                                   self.plan()["pending_review"]["digest"]), status=3)
            view = self.decide("fix", status=6 if i == 2 else 0)
            self.assertEqual(view["stage"], 5 if i == 2 else 3)
        self.assertEqual(view["reason"], "rework_limit")
        self.assertEqual(json.loads(self.state.read_text())["stages"]["3_case"]["rework_round"], 2)


    def test_legacy_inspect_and_validator_paths(self):
        for wf in ("8-stage", "record-driven"):
            self.start(wf)
            root = self.root / ".claude" / self.directory.parent.name
            root.mkdir()
            validator = (TW / "workflows/record-driven/tools/validate_record_workflow.py"
                         if self.record else TW / "tools/validate_workflow.py")
            (root / "dashboard.md").write_text("**0 / 0 完成** | **0 进行中** | **0 未启动**")

            def validate(cwd, expected, *extra):
                proc = subprocess.run([sys.executable, "-IB", str(validator), "--workflows-dir",
                                       str(root), *extra], cwd=cwd, capture_output=True, text=True)
                self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)
                self.assertNotIn("Traceback", proc.stderr)
                self.assertIn(str(root), proc.stdout)
                return proc.stdout

            validate(self.root, 0)
            validate(self.root, 1, "--feature", "absent")
            state = json.loads(self.state.read_text())
            del state["_tw"]
            folder = root / "waybill"
            folder.mkdir()
            legacy = folder / self.state.name
            legacy.write_text(json.dumps(state))
            validate(self.root, 1)
            (root / ".current").write_text("waybill")
            for cwd in (TW.parent, self.root, self.directory):
                validate(cwd, 0, "--feature", "waybill")
            self.assertTrue(self.cli("inspect")["read_only"])
            for step in state["stages"].values():
                step.update(status="done", human_intervention=False)
            for files in self.definition_files(wf):
                for name in files:
                    (folder / name).touch()
            state["current_stage"] = len(state["stages"]) + 1
            legacy.write_text(json.dumps(state))
            original = {p.name: p.read_bytes() for p in folder.iterdir()}
            result = self.cli("inspect", status=3)
            self.assertGreaterEqual(len(result["issues"]), 7 if self.record else 12)
            self.assertEqual(original, {p.name: p.read_bytes() for p in folder.iterdir()})
            state["stages"][next(iter(state["stages"]))] = "bad"
            legacy.write_text(json.dumps(state))
            self.assertIn("对象", validate(self.root, 1))

    @staticmethod
    def definition_files(workflow):
        from runtime.contracts import load_yaml
        path = TW / ("packs/playwright-python/pack.yaml" if workflow == "8-stage"
                     else "workflows/record-driven/workflow.yaml")
        return load_yaml(path.read_text())["artifacts"].values()

    def test_exhaustion_and_reentry_all_modes(self):
        from unittest.mock import patch
        for wf in ("8-stage", "record-driven"):
            for mode in ("manual", "semi-auto", "full-auto"):
                with self.subTest(wf=wf, mode=mode):
                    self.start(wf, mode)
                    self.until(4 if self.record else 5, "run")
                    with patch("runtime_cli.execute_tests", return_value={"outcome": "failed"}):
                        for i in range(8):
                            if i:
                                self.write("retry", "--reason", "诊断完成")
                            self.write("run", "--python", sys.executable, status=6)
                    view = self.cli("plan")
                    if not self.record:
                        self.assertEqual((view["stage"], view["reason"]), (4, "repair_required"))
                        self.write("retry", "--reason", "重开计划")
                        self.until(5, "run")
                    elif mode == "full-auto":
                        self.assertEqual((view["stage"], view["reason"]), (4, "manual_diagnosis"))
                    else:
                        self.assertEqual(view["stage"], 3)
                        self.until(4, "run")
                    # Each mode gets a separate scratch host.
                    self.new_host()

    def test_crash_no_automatic_replay(self):
        from unittest.mock import patch
        self.start()
        self.until(5, "run")
        event = self.request("run", "--python", sys.executable)
        backup = self.cli("backup", "--revision", str(self.plan()["revision"]))
        with patch("runtime_cli.execute_tests", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                dispatch(parse_args([*self.args, *event]))
        self.assertEqual(self.cli("plan")["action"], "reconcile_run")
        self.assertFalse(Path(backup["backup"]).exists())
        self.cli("backup", "--revision", str(self.plan()["revision"]), status=3)
        self.cli(*event, status=4)
        self.write("interrupt", "--reason", "进程终止，已核对环境", status=6)
        self.assertEqual(self.plan()["phase"], "blocked")
        self.write("retry", "--reason", "已核对")
        self.cli(*event, "--revision", str(self.plan()["revision"]), status=4)

    def test_recovery_preserves_approval_and_receipts(self):
        for workflow in ("8-stage", "record-driven"):
            self.start(workflow)
            self.prepare()
            event = self.request("submit")
            view = self.cli(*event)
            backup = self.cli("backup", "--revision", "1")
            recover = ["recover", "--digest", backup["digest"], "--reason", "恢复损坏状态"]
            self.cli(*recover, status=4)
            self.state.write_text("{")
            self.cli(*recover, "--digest", "0" * 64, status=4)
            result = self.cli(*recover)
            self.assertEqual((Path(result["evidence"]) / "damaged").read_text(), "{")
            self.assertEqual(result["pending_review"], view["pending_review"])
            self.assertTrue(self.cli(*event)["replay"])
            self.decide()
            self.assertFalse(Path(backup["backup"]).exists())
            self.cli(*recover, status=5)
            self.assertEqual(self.plan()["revision"], 2)

    def test_recovery_rejects_changed_evidence(self):
        self.start()
        self.until(3, "await_decision")
        backup = self.cli("backup", "--revision", str(self.plan()["revision"]))
        recover = ["recover", "--digest", backup["digest"], "--reason", "已核对"]
        self.state.unlink()
        old = self.assertions.read_text()
        self.assertions.write_text(old.replace("50", "100"))
        self.cli(*recover, status=3)
        self.assertFalse(self.state.exists())
        self.assertions.write_text(old)
        self.assertTrue(self.cli(*recover)["recovered"])

    def test_release_and_retry_recheck_owner(self):
        from unittest.mock import patch
        self.start()
        self.until(5, "run")
        with patch("runtime_cli.execute_tests", return_value={"outcome": "failed"}):
            self.write("run", "--python", sys.executable, status=6)
        released = self.write("release", "--reason", "暂停修复", status=6)
        self.assertEqual((released["reserved"], released["phase"]), ([], "blocked"))
        retry = [*self.args, *self.request("retry", "--reason", "重新领取")]
        self.start("record-driven")
        self.until(3, "implement")
        self.write("reserve", "--test", "test_web.py")
        self.cli(*retry, status=4)

    @unittest.skipUnless(HOST, "set TW_TEST_PYTHON to a Python with pytest")
    def test_skipped_regression_and_changed_final_code(self):
        self.start("record-driven")
        test = self.root / "test_web.py"
        test.write_text("import pytest\n@pytest.mark.skip\ndef test_save(): pass\n")
        self.until(4, "run")
        result = self.write("run", "--python", HOST, status=6)
        self.assertEqual(result["run_result"]["outcome"], "unverified")
        test.write_text(PASSING_TEST)
        self.write("retry", "--reason", "测试已启用")
        self.until(5, "await_decision")
        (self.root / "page.py").write_text("selector = 'new'\n")
        with self.assertRaisesRegex(ValueError, "代码已改变"):
            self.decide()
        self.assertEqual(self.decide("fix")["stage"], 3)

    @unittest.skipUnless(HOST, "set TW_TEST_PYTHON to a Python with pytest")
    def test_regression_interrupt_requires_local_reverification(self):
        from unittest.mock import patch
        self.start(mode="full-auto")
        self.until(6, "run")
        with patch("runtime_cli.execute_tests", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                self.write("run", "--python", HOST, "--suite", "test_web.py")
        result = self.write("interrupt", "--reason", "进程已结束，无残留", status=6)
        self.assertEqual((result["stage"], result["verification"]), (5, None))
        self.assertEqual(self.write("retry", "--reason", "恢复")["action"], "run")
        self.until(9, "finished")
        receipt = self.plan()["verification"]
        (self.directory / next(iter(receipt["evidence"]))).write_text("<testsuite/>")
        self.cli("validate", "--require-pass", status=3)

    @unittest.skipUnless(HOST, "set TW_TEST_PYTHON to a Python with pytest")
    def test_one_selected_file_was_not_collected(self):
        self.start()
        self.until(4, "implement")
        args = self.prepare()
        (self.root / "test_empty.py").write_text("# No tests here\n")
        self.write("submit", *args, "--test", "test_empty.py")
        result = self.write("run", "--python", HOST, status=6)["run_result"]
        self.assertEqual(result["returncode"], 0)
        self.assertEqual(result["missing_files"], ["test_empty.py"])
        self.assertEqual(result["outcome"], "unverified")

    @unittest.skipUnless(HOST, "set TW_TEST_PYTHON to a Python with pytest")
    def test_record_accept_does_not_turn_into_quality_pass(self):
        self.start("record-driven")
        self.until(5)
        self.prepare()
        self.write("submit", "--reviewer", "reviewer", "--conclusion", "needs_fix")
        with self.assertRaises(ValueError):
            self.decide("accept")
        view = self.decide("accept", "--reason", "保留已登记风险")
        self.assertEqual(view["disposition"], "accepted_with_risk")
        self.assertEqual(view["stage"], 6)
        self.cli("validate", "--require-pass", status=6)
