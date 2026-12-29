"""Plan, runtime and source contracts for both Web workflows."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

TW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TW))
from runtime_tests.test_pilot import HOST, PilotHost
from runtime.evidence import data_plan
from runtime.source_index import Hooks, compare

DEMO = TW.parent / "docs/验收样例/frontend-demo"


class EvidenceTests(PilotHost):
    @unittest.skipUnless(HOST, "requires pytest")
    def test_previous_pilot_can_finish_without_invented_assertions(self):
        self.start(mode="full-auto")
        state = json.loads(self.state.read_text())
        del state["_tw"]["evidence_schema"]
        self.state.write_text(json.dumps(state))
        (self.root / "test_web.py").write_text("def test_save(): assert 51 > 50\n")
        self.until(9, "finished")
        self.assertEqual(self.cli("validate", "--require-pass")["evidence_level"], "files")
        self.cli("validate", "--require-assertions", status=6)
        self.assertFalse((self.directory / "execution.json").exists())

    @unittest.skipUnless(HOST, "requires pytest")
    def test_product_limit_is_not_rewritten(self):
        self.start(mode="semi-auto")
        self.until(3)
        self.prepare()
        doc = json.loads(self.assertions.read_text())
        rule = doc["assertions"][0]
        rule.update(observation="check", assertion_type="hard", expected_limit=50)
        self.assertions.write_text(json.dumps(doc))
        self.write("submit")
        self.decide()
        test = self.root / "test_web.py"
        test.write_text('from page import accepts\ndef test_save(tw_evidence):\n'
                        '    tw_evidence.check("A01", not accepts("x" * 51))\n')
        product = self.root / "page.py"
        product.write_text("def accepts(text): return len(text) <= 100\n")
        self.until(5, "run")
        failed = self.write("run", "--python", HOST, status=6)["run_result"]
        self.assertEqual(failed["outcome"], "failed")
        original = self.assertions.read_text()
        self.assertions.write_text(original.replace("50", "100"))
        self.cli(*self.request("retry", "--reason", "改预期"), status=3)
        self.assertEqual(self.plan()["phase"], "blocked")
        self.assertions.write_text(original)
        product.write_text("def accepts(text): return len(text) <= 50\n")
        self.write("retry", "--reason", "修复产品")
        passed = self.write("run", "--python", HOST)
        self.assertEqual(passed["action"], "await_decision")
        self.assertNotEqual(failed["run_id"], passed["run_result"]["run_id"])

    def test_source_plan_for_both_lines(self):
        self.profile.write_text(self.profile.read_text().replace("run:", f"""frontend:
  root: {DEMO}
  route_file: src/router/index.js
  component_root: src/views
  version_ref: demo-v1
run:"""))
        for workflow, stage in (("8-stage", 4), ("record-driven", 3)):
            self.start(workflow)
            self.until(stage, "plan_code")
            self.prepare()
            before = self.state.read_bytes()
            index = self.cli("source-index")
            self.assertEqual(before, self.state.read_bytes())
            hooks = {h["value"]: h for h in index["hooks"]}
            self.assertEqual(len(hooks), 4)
            self.assertEqual(hooks["waybill.list.keyword"]["line"], 5)
            self.assertFalse(hooks["row-<id>"]["direct"])
            self.assertTrue(hooks["waybill.list.empty"]["conditional"])
            path = self.directory / "execution.json"
            execution = json.loads(path.read_text())
            data = dict(digest=index["digest"], dom_hooks=["waybill.list.keyword", "extra"],
                        used_hooks=["waybill.list.keyword"], comparable=True, version_ref="demo-v1")
            execution["source"] = data
            path.write_text(json.dumps(execution))
            diff = self.cli("source-index", "--compare", status=3)
            self.assertEqual(diff["suspected_drift"], ["waybill.list.submit"])
            self.assertEqual(diff["conditional_missing"], ["waybill.list.empty"])
            self.assertEqual(diff["dom_only"], ["extra"])
            self.cli(*self.request("submit"), status=3)
            data["dom_hooks"].append("waybill.list.submit")
            with self.assertRaises(ValueError):
                compare(index, dict(data, used_hooks=["row-<id>"]))
            path.write_text(json.dumps(execution))
            self.assertEqual(self.write("submit")["action"], "await_decision")
            data["version_ref"] = "other"
            data["dom_hooks"].pop()
            self.assertFalse(compare(index, data)["suspected_drift"])

    def test_custom_attribute(self):
        folder = self.root / "front"
        shutil.copytree(DEMO, folder)
        page = folder / "src/views/WaybillList.vue"
        page.write_text(page.read_text().replace("data-testid", "data-qa"))
        self.profile.write_text(self.profile.read_text().replace("run:", f"""frontend:
  root: {folder}
  component_root: src/views
  test_id_attr: data-qa
run:"""))
        self.start()
        config = self.root / "conftest.py"
        config.write_text("# selectors.set_test_id_attribute('data-qa')")
        self.cli("source-index", status=3)
        config.write_text("selectors.set_test_id_attribute('data-qa')")
        self.assertEqual(len(self.cli("source-index")["hooks"]), 4)
        parser = Hooks("test", "data-qa")
        parser.feed('<div v-if="ok"><span v-for="x in xs" data-qa="element"/></div>')
        self.assertTrue(parser.hooks[0]["conditional"] and parser.hooks[0]["repeated"])

    def test_row_and_plan_gates(self):
        self.start(mode="full-auto")
        self.assertFalse(self.cli("source-index")["enabled"])
        self.prepare()
        case_file = json.loads(self.cases.read_text())
        case = case_file["cases"][0]
        case["data_rows"] = [{"id": "50"}, {"id": "50"}]
        self.cases.write_text(json.dumps(case_file))
        self.cli(*self.request("submit"), status=3)
        case["data_rows"][1]["id"] = "51"
        self.cases.write_text(json.dumps(case_file))
        self.write("submit")
        self.until(3)
        self.prepare()
        assertions = json.loads(self.assertions.read_text())
        rule = assertions["assertions"][0]
        rule.update(row_ids=["50"])
        self.assertions.write_text(json.dumps(assertions))
        self.cli(*self.request("submit"), status=3)
        rule.update(row_ids=["50", "51"], observation="never", window_ms=0)
        self.assertions.write_text(json.dumps(assertions))
        self.cli(*self.request("submit"), status=3)
        rule.update(window_ms=10)
        self.assertions.write_text(json.dumps(assertions))
        self.write("submit")
        self.prepare()
        mapping = self.directory / "execution.json"
        node = dict(case_id="TC01", row_id="50", nodeid="test_web.py::test_save[50]")
        for nodes in ([node], [node, dict(node, row_id="51")]):
            mapping.write_text(json.dumps(dict(nodes=nodes)))
            self.cli(*self.request("submit"), status=3)

    @unittest.skipUnless(HOST, "requires pytest")
    def test_passing_exit_is_not_complete_coverage(self):
        self.start(mode="full-auto")
        self.prepare()
        doc = json.loads(self.cases.read_text())
        doc["cases"][0]["data_rows"] = [{"id": "50"}, {"id": "51"}]
        self.cases.write_text(json.dumps(doc))
        self.write("submit")
        self.until(4, "plan_code")
        self.prepare()
        nodes = [dict(case_id="TC01", row_id=str(i), nodeid=f"test_web.py::test_save[{i}]") for i in (50, 51)]
        (self.directory / "execution.json").write_text(json.dumps(dict(nodes=nodes)))
        self.write("submit")
        test = self.root / "test_web.py"
        script = """import pytest
@pytest.mark.parametrize("size", [50])
def test_save(size, tw_evidence):
    if size == 50:
        tw_evidence.terminal("A01", lambda: True, lambda: False)
"""
        test.write_text(script)
        self.until(5, "run")
        result = self.write("run", "--python", HOST, status=6)["run_result"]
        self.assertEqual(result["returncode"], 0)
        self.assertEqual(result["missing_nodes"], [nodes[1]["nodeid"]])
        test.write_text(script.replace("[50]", "[50,51]"))
        self.write("retry", "--reason", "补回第二行")
        result = self.write("run", "--python", HOST, status=6)["run_result"]
        self.assertEqual(result["passed_nodes"], 2)
        self.assertEqual(result["missing_assertions"], {nodes[1]["nodeid"]: ["A01"]})
        test.write_text(script.replace("[50]", "[50,51]").replace("if size == 50:", "if size >= 50:"))
        self.write("retry", "--reason", "补回断言")
        result = self.write("run", "--python", HOST)["run_result"]
        self.assertEqual(result["passed_assertions"], 2)
        receipt = self.directory / ".runs" / self.plan()["verification"]["op"] / "nodes.json"
        receipt.write_text("{}")
        self.cli("validate", status=3)

    @unittest.skipUnless(HOST, "requires pytest")
    def test_continuous_observation(self):
        self.start("record-driven", "full-auto")
        self.until(2)
        self.prepare()
        doc = json.loads(self.cases.read_text())
        rule = doc["cases"][0]["assertions"][0]
        rule.update(observation="never", window_ms=20)
        self.cases.write_text(json.dumps(doc))
        self.write("submit")
        test = self.root / "test_web.py"
        script = """from contextlib import contextmanager
def test_save(tw_evidence):
    events = []
    @contextmanager
    def watch():
        yield lambda: 'appeared' in events
    def trigger():
        events.extend(['appeared', 'removed'])
    tw_evidence.never("A01", watch, trigger)
"""
        test.write_text(script)
        self.until(4, "run")
        result = self.write("run", "--python", HOST, status=6)["run_result"]
        self.assertEqual(result["outcome"], "failed")
        test.write_text(script.replace("events.extend(['appeared', 'removed'])", "pass"))
        self.write("retry", "--reason", "产品已修复")
        self.assertEqual(self.write("run", "--python", HOST)["run_result"]["outcome"], "passed")

    @unittest.skipUnless(HOST, "requires pytest")
    def test_write_must_confirm_owned_cleanup(self):
        self.start("record-driven", "full-auto")
        self.until(2)
        self.prepare()
        doc = json.loads(self.cases.read_text())
        plan = doc["cases"][0]["data_plan"]
        plan.update(access="write", setup=["隔离新建"], cleanup=["按归属删除"], isolation_key="order",
                    precondition_data="已登录，测试账号下没有同名数据",
                    visibility="列表可见", verified=True)
        self.cases.write_text(json.dumps(doc))
        self.cli(*self.request("submit"), status=3)
        plan.update(isolation_key="order-{owner}")
        with self.assertRaises(ValueError):
            data_plan(dict(plan, verified=False), "TC01")
        self.cases.write_text(json.dumps(doc))
        self.write("submit")
        self.until(4, "run")
        result = self.write("run", "--python", HOST, status=6)["run_result"]
        self.assertEqual(result["missing_cleanup"], ["test_web.py::test_save"])
        test = self.root / "test_web.py"
        script = """def test_save(tw_evidence):
    records = {"other": 1, tw_evidence.owner: 1}
    tw_evidence.terminal("A01", lambda: True, lambda: False)
    tw_evidence.cleanup("other", lambda owner: records.pop(owner) == 1)
    assert records == {"other": 1}
"""
        test.write_text(script)
        self.write("retry", "--reason", "检查归属")
        self.assertEqual(self.write("run", "--python", HOST, status=6)["run_result"]["outcome"], "failed")
        test.write_text(script.replace('cleanup("other"', 'cleanup(tw_evidence.owner'))
        self.write("retry", "--reason", "按本轮隔离键清理")
        self.assertEqual(self.write("run", "--python", HOST)["run_result"]["outcome"], "passed")


class Scaffolding(unittest.TestCase):
    def test_init_and_scanners(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            def invoke(script, *args, code=0):
                result = subprocess.run([sys.executable, "-IB", str(TW / script), *args], cwd=root,
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                return result.stdout
            init = ["tools/init_project.py", "--target", str(root), "--pack", "playwright-python"]
            invoke(*init)
            invoke(*init, code=1)
            self.assertTrue((root / ".tw-scaffold").exists())
            env = os.environ.copy()
            env.pop("TW_BASE_URL", None)
            smoke = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"],
                                   cwd=root, capture_output=True, text=True, env=env)
            self.assertIn("skipped=1", smoke.stderr)
            invoke("packs/playwright-python/tools/check_code_boundary.py", "--root", ".", "--strict")
            protocol = (TW / "protocols/assertion-protocol.md").read_text()
            example = protocol.split("# Web 试点测试层。")[1].split("\n", 1)[1].split("```")[0]
            (root / "tests/test_permissions.py").write_text(example)
            invoke("tools/check_test_style.py", "--files", "tests/test_permissions.py")
            invoke("packs/playwright-python/tools/check_code_boundary.py", "--root", ".", "--strict")
            (root / "tests/test_bad.py").write_bytes(b"\xff")
            (root / "test_other.swift").write_text("import XCTest")
            for tool in ("tools/check_test_style.py", "packs/playwright-python/tools/check_code_boundary.py"):
                invoke(tool, "--files", "test_other.swift", code=2)
                output = invoke(tool, "--root", ".", "--strict", code=1)
                self.assertIn("test_bad.py", output)
