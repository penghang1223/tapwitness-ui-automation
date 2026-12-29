"""Cross-check both dispatchers and both legacy validators against mixed host profiles."""

import importlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

TW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TW))
from runtime.context import resolve, validate_slots, version
from runtime.contracts import load_yaml
from runtime.store import Conflict
from workflows.standard import policy as standard

record = importlib.import_module("workflows.record-driven.policy")

ROOT = """---
pack: ios-appium
core_version: 1.4.0
subsystems:
  sales: {pack: playwright-python, profile: profiles/sales.md}
  ops: {pack: ios-appium, profile: profiles/ops.md}
kb: {path: shared}
---
"""
SALES = """---
subsystem: sales
pack: playwright-python
platforms: [web, android-appium, android-airtest]
pack_by_platform: {web: playwright-python, android-appium: android-appium, android-airtest: android-airtest}
paths: {test_root: sales/tests}
run: {base_url: 'https://sales.example.test'}
data_layer: {example: never-print-me}
---
"""
OPS = """---
subsystem: ops
pack: ios-appium
platforms: [ios]
---
"""


class ContextTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.claude = self.root / ".claude"
        directory = self.claude / "profiles"
        directory.mkdir(parents=True)
        self.profile = self.claude / "project_profile.md"
        self.profile.write_text(ROOT)
        self.sales = directory / "sales.md"
        self.sales.write_text(SALES)
        self.ops = directory / "ops.md"
        self.ops.write_text(OPS)

    def cli(self, action, *extra, wf="8-stage", code=0):
        invocation = [sys.executable, "-IB", str(TW / "runtime_cli.py"), action,
                      "--feature", "query", "--workflow", wf, "--project-root", str(self.root), *extra]
        proc = subprocess.run(invocation, capture_output=True, text=True, cwd=self.root)
        self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
        self.assertNotIn("never-print-me", proc.stdout + proc.stderr)
        return json.loads(proc.stdout)

    def test_all_packs_and_capabilities(self):
        for sub, platform, expected in (("sales", "web", "playwright-python"),
                                        ("sales", "android-airtest", "android-airtest"),
                                        ("sales", "android-appium", "android-appium"),
                                        ("ops", "ios", "ios-appium")):
            with self.subTest(platform=platform):
                result = self.cli("resolve", "--subsystem", sub, "--platform", platform)
                self.assertEqual(result["binding"], dict(subsystem=sub, platform=platform, pack=expected))
                self.assertEqual(result["versions"]["legacy_core_declaration"], "1.4.0")
                self.assertEqual(result["sources"]["kb"], "project_profile.md")
                self.assertFalse(result["device_verified"])
                self.assertEqual(result["execution"], "pytest" if platform == "web" else "contract_only")
                self.assertEqual(result["recording"], platform == "web")
                if platform != "web":
                    self.assertEqual(result["pilot_modes"], [])
                    self.cli("init", "--subsystem", sub, "--platform", platform, code=3)
                    self.cli("init", "--subsystem", sub, "--platform", platform,
                             wf=record.ID, code=3)
        self.assertFalse((self.claude / "tw-pilot").exists())

    def test_ambiguity_and_conflicting_selectors(self):
        self.assertIn("--subsystem", self.cli("init", code=3)["error"])
        self.assertIn("--platform", self.cli("init", "--subsystem", "sales", code=3)["error"])
        self.cli("init", "--subsystem", "ops", "--platform", "web", code=3)
        self.assertFalse((self.claude / "tw-pilot").exists())

    def test_persist_and_resume_both_lines(self):
        for wf in (standard.ID, record.ID):
            result = self.cli("init", "--subsystem", "sales", "--platform", "web", wf=wf)
            self.assertEqual(result["sources"]["run"], "profiles/sales.md")
            self.assertEqual(result["binding"]["pack"], "playwright-python")
            for action in ("validate", "plan"):
                resumed = self.cli(action, wf=wf)
                self.assertEqual(result["binding"], resumed["binding"])
                self.assertEqual(result["versions"], resumed["versions"])
            self.cli("plan", "--platform", "android-airtest", wf=wf, code=4)
            self.cli("plan", "--subsystem", "ops", wf=wf, code=4)
        self.ops.write_text(OPS.replace("platforms:", "paths: {test_root: other}\nplatforms:"))
        self.cli("plan")
        self.sales.write_text(SALES.replace("sales/tests", "new/tests"))
        self.cli("plan", code=3)

    def test_rollout_applies_only_to_new_tasks(self):
        args = ("--subsystem", "sales", "--platform", "web")
        self.cli("init", *args)
        self.profile.write_text(ROOT.replace("kb:", "pilot_modes: {8-stage: [], record-driven: [manual]}\nkb:"))
        self.cli("plan")
        self.cli("init", "--feature", "other", *args, code=3)
        self.cli("init", "--mode", "semi-auto", *args, wf=record.ID, code=3)
        self.cli("init", *args, wf=record.ID)

    def test_bad_registry_and_mapping(self):
        for invalid in (SALES.replace("subsystem: sales", "subsystem: ops"),
                        SALES.replace("pack: playwright-python", "pack: ios-appium"),
                        SALES.replace("android-appium: android-appium", "android-appium: broken"),
                        SALES.replace("web: playwright-python", "web: ios-appium"),
                        SALES.replace("web: playwright-python, ", ""),
                        SALES.replace("paths:", "pack: playwright-python\npaths:"),
                        SALES.replace("paths:", "profile_schema: 3\npaths:")):
            self.sales.write_text(invalid)
            with self.assertRaises(ValueError):
                resolve(TW, self.profile, standard, subsystem="sales", platform="web")
        self.profile.write_text(ROOT.replace("profiles/sales.md", "../outside.md"))
        self.cli("init", "--subsystem", "sales", "--platform", "web", code=3)

    def test_versions(self):
        self.assertGreater(version("1.10.0", "v"), version("1.9.0", "v"))
        with patch("runtime.context.CORE_VERSION", "1.4.0"):
            web = resolve(TW, self.profile, standard, subsystem="sales", platform="web")
            self.assertEqual(web.binding["pack"], "playwright-python")
            with self.assertRaisesRegex(ValueError, "1.5.0"):
                resolve(TW, self.profile, standard, subsystem="sales", platform="android-appium")
        result = self.cli("init", "--subsystem", "sales", "--platform", "web")
        path = Path(result["directory"]) / "state.json"
        state = json.loads(path.read_text())
        state["_tw"]["versions"]["contract_digest"] = "stale"
        path.write_text(json.dumps(state))
        self.cli("plan", code=3)

    def test_missing_base_url_and_empty_manifest(self):
        self.sales.write_text(SALES.replace("base_url", "unconfigured"))
        self.cli("init", "--subsystem", "sales", "--platform", "web", wf=record.ID, code=3)
        self.assertFalse((self.claude / "tw-pilot").exists())
        pack = load_yaml((TW / "packs/playwright-python/pack.yaml").read_text())
        pack["stages"]["1"].pop("command")
        with self.assertRaisesRegex(ValueError, "command"):
            validate_slots(pack, 8, "file")
        for field in ("gate", "end", "outputs", "rollback"):
            wf = load_yaml((TW / record.DEFINITION).read_text())
            if field == "gate":
                wf["stages"]["2"]["review_gate"] = "maybe"
            elif field == "end":
                wf["state"]["max_stage"] = 14
            elif field == "outputs":
                wf["artifacts"]["1"] = []
            else:
                wf["rollback"]["5"] = 4
            with self.assertRaises(ValueError):
                record.check_definition(wf)

    def test_bound_test_directory(self):
        context = resolve(TW, self.profile, standard, subsystem="sales", platform="web")
        context.check_tests(self.root, ["sales/tests/test_a.py"])
        with self.assertRaisesRegex(ValueError, "test_root"):
            context.check_tests(self.root, ["ops/tests/test_b.py"])
        self.sales.write_text(SALES.replace("sales/tests", "../elsewhere"))
        self.cli("init", "--subsystem", "sales", "--platform", "web", code=3)
        self.assertFalse((self.claude / "tw-pilot").exists())

    def test_legacy_per_feature_resolution(self):
        for policy in (standard, record):
            main = policy is standard
            folder = self.claude / policy.DIRECTORY
            names = ["query", "sync"] if main else ["query"]
            folder.mkdir()
            (folder / ".current").write_text("query")
            (folder / "dashboard.md").write_text(
                f"**0 / {len(names)} 完成** | **{len(names)} 进行中** | **0 未启动**\n" + "\n".join(names))
            for name in names:
                state = json.loads((TW / policy.TEMPLATE).read_text().replace(
                    "<ISO-8601>", "2026-01-01T00:00:00+00:00"))
                state.update(feature=name, subsystem="sales" if name == "query" else "ops",
                             platform="web" if name == "query" else "ios")
                (folder / name).mkdir()
                (folder / name / Path(policy.TEMPLATE).name).write_text(json.dumps(state))
            self.assertEqual(self.cli("resolve", "--legacy", wf=policy.ID)["pack"], "playwright-python")
            self.assertEqual(self.cli("inspect", wf=policy.ID)["binding"]["subsystem"], "sales")
            validator = TW / ("tools/validate_workflow.py" if main
                              else "workflows/record-driven/tools/validate_record_workflow.py")
            proc = subprocess.run([sys.executable, "-IB", str(validator), "--profile", str(self.profile),
                                   "--workflows-dir", str(folder), "--strict"], cwd=self.root,
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("query -> playwright-python", proc.stdout)
            if main:
                self.assertIn("sync -> ios-appium", proc.stdout)
            with self.assertRaises(Conflict):
                resolve(TW, self.profile, policy, dict(subsystem="sales", platform="web", pack="ios-appium"))
