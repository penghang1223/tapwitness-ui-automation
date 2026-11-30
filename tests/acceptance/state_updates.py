"""状态更新入口的真实进程与故障注入验收。"""
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

from .common import ROOT, base8_statuses, baseR_statuses, fresh_8, fresh_rec, py, read, write_8, write_rec

U8 = ROOT / "tw/tools/update_state.py"
UR = ROOT / "tw/workflows/record-driven/tools/update_record_state.py"


def snapshot(tool, feat):
    rc, out = py(tool, "--feature-dir", feat, "snapshot")
    match = re.search(r"SHA256：([0-9a-f]{64})", out)
    if rc or not match:
        raise AssertionError("读取摘要失败：%s" % out)
    return match.group(1)


def command(tool, feat, *args):
    return py(tool, "--feature-dir", feat, *args)


def c_state_update_actions():
    with tempfile.TemporaryDirectory(prefix="tw-state-actions-") as tmp:
        f8, fr = fresh_8(tmp), fresh_rec(tmp)
        write_8(f8, base8_statuses(1), 1)
        write_rec(fr, baseR_statuses(1), 1)
        for tool, feat, fname in ((U8, f8, "state.json"), (UR, fr, "record_state.json")):
            expected = snapshot(tool, feat)
            rc, out = command(tool, feat, "mode", "--expected", expected, "--value", "semi-auto")
            if rc or json.loads(read(feat / fname))["mode"] != "semi-auto":
                return False, "模式更新失败：%s" % out
            rc, out = command(tool, feat, "mode", "--expected", expected, "--value", "full-auto")
            if rc != 1 or "状态已变化" not in out:
                return False, "过期摘要未拦截：%s" % out
            before = snapshot(tool, feat)
            rc, out = command(tool, feat, "review", "--expected", before, "--stage", "1",
                              "--value", "edit")
            if rc != 1 or "说明" not in out or before != snapshot(tool, feat):
                return False, "审核缺说明未拒绝或修改了状态：%s" % out
            rc, out = command(tool, feat, "review", "--expected", before, "--stage", "1",
                              "--value", "edit", "--note", "已人工修订")
            state = json.loads(read(feat / fname))
            entry = next(iter(state["stages"].values()))
            if rc or entry.get("human_intervention") is not True or entry.get("review_needed") is not False:
                return False, "审核回写失败：%s" % out
            for decision, note, expected_hi, expected_review in (
                    ("exit", None, True, True),
                    ("approve", None, False, False),
                    ("skip", "已确认跳过审查", True, False)):
                args = ["review", "--expected", snapshot(tool, feat), "--stage", "1", "--value", decision]
                if note:
                    args.extend(["--note", note])
                rc, out = command(tool, feat, *args)
                state = json.loads(read(feat / fname))
                entry = next(iter(state["stages"].values()))
                if (rc or entry.get("human_intervention") is not expected_hi
                        or entry.get("review_needed") is not expected_review or state["bypasses"]):
                    return False, "审核动作 %s 语义错误：%s" % (decision, out)
        expected = snapshot(U8, f8)
        rc, out = command(U8, f8, "bypass", "--expected", expected, "--stage", "2", "--note", "用户决定跳过此阶段")
        state = json.loads(read(f8 / "state.json"))
        if rc or state["stages"]["2_data"]["status"] != "skipped" or state["bypasses"][0]["stage"] != 2 or state["current_stage"] != 1:
            return False, "阶段跳过或对账失败：%s" % out
        expected = snapshot(U8, f8)
        rc, out = command(U8, f8, "bypass", "--expected", expected, "--stage", "2", "--note", "用户决定跳过此阶段")
        if rc != 1 or "只能跳过" not in out or snapshot(U8, f8) != expected:
            return False, "重复跳过未拒绝：%s" % out
    return True, "PASS / 模式、审查、跳过、重复请求及过期摘要"


def c_state_update_concurrency():
    with tempfile.TemporaryDirectory(prefix="tw-state-race-") as tmp:
        for tool, feat, filename, writer, statuses in (
                (U8, fresh_8(tmp), "state.json", write_8, base8_statuses(1)),
                (UR, fresh_rec(tmp), "record_state.json", write_rec, baseR_statuses(1))):
            writer(feat, statuses, 1)
            expected = snapshot(tool, feat)
            base = [sys.executable, str(tool), "--feature-dir", str(feat), "mode", "--expected", expected]
            processes = [subprocess.Popen(base + ["--value", mode], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                         for mode in ("semi-auto", "full-auto")]
            results = [p.communicate(timeout=30) + (p.returncode,) for p in processes]
            if sorted(result[2] for result in results) != [0, 1]:
                return False, "两个相同摘要的竞争请求未恰好提交一次：%r" % (results,)
            state = json.loads(read(feat / filename))
            if state["mode"] not in ("semi-auto", "full-auto"):
                return False, "并发后状态损坏"
            lock = feat / ("." + filename + ".lock")
            lock.mkdir()
            expected = snapshot(tool, feat)
            rc, out = command(tool, feat, "mode", "--expected", expected, "--value", "manual")
            if rc != 1 or "锁" not in out or snapshot(tool, feat) != expected:
                return False, "陈旧锁未阻止更新：%s" % out
            lock.rmdir()
    return True, "PASS / 两个进程竞争仅提交一次，陈旧锁需人工核对"


def c_state_update_interruption():
    with tempfile.TemporaryDirectory(prefix="tw-state-failure-") as tmp:
        for tool, feat, filename, writer, statuses in (
                (U8, fresh_8(tmp), "state.json", write_8, base8_statuses(1)),
                (UR, fresh_rec(tmp), "record_state.json", write_rec, baseR_statuses(1))):
            writer(feat, statuses, 1)
            spec = importlib.util.spec_from_file_location("tw_atomic_test", tool)
            module = importlib.util.module_from_spec(spec)
            sys.path.insert(0, str(tool.parent))
            try:
                spec.loader.exec_module(module)
            finally:
                sys.path.pop(0)
            path = feat / filename
            old = path.read_bytes()
            expected = module.digest(old)
            with mock.patch.object(module.os, "replace", side_effect=OSError("injected")):
                try:
                    module.atomic_update(feat, expected, "mode", value="full-auto")
                    return False, "写入前异常未传播"
                except module.StateError:
                    pass
            if path.read_bytes() != old or list(feat.glob(".tw-state-*")):
                return False, "写入中断损坏原文件或未清理临时文件"
            real_replace = module.os.replace
            def replace_then_fail(src, dest):
                real_replace(src, dest)
                raise OSError("injected after replace")
            with mock.patch.object(module.os, "replace", side_effect=replace_then_fail):
                try:
                    module.atomic_update(feat, expected, "mode", value="full-auto")
                    return False, "替换后异常未传播"
                except module.StateError as exc:
                    if "结果不明" not in str(exc):
                        return False, "替换后异常未提示核对"
            if json.loads(read(path))["mode"] != "full-auto":
                return False, "替换后状态不可读"
            rc, out = command(tool, feat, "mode", "--expected", expected, "--value", "manual")
            if rc != 1 or "状态已变化" not in out:
                return False, "替换结果不明后使用旧摘要未拦截：%s" % out
    return True, "PASS / 替换前后故障保留有效状态并拒绝盲目重试"


def c_state_update_process_crash():
    # 真实子进程在替换前或替换后直接退出，不执行 finally；锁必须保留以供人工核对。
    script = r'''
import importlib.util, os, sys
from pathlib import Path
script, directory, expected, timing = sys.argv[1:]
sys.path.insert(0, str(Path(script).parent))
spec = importlib.util.spec_from_file_location("tw_crash", script)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
replace = module.os.replace
def crash(src, dst):
    if timing == "after":
        replace(src, dst)
    os._exit(91)
module.os.replace = crash
module.atomic_update(Path(directory), expected, "mode", value="full-auto")
'''
    with tempfile.TemporaryDirectory(prefix="tw-state-crash-") as tmp:
        for tool, feat, filename, writer, statuses in (
                (U8, fresh_8(tmp), "state.json", write_8, base8_statuses(1)),
                (UR, fresh_rec(tmp), "record_state.json", write_rec, baseR_statuses(1))):
            for timing in ("before", "after"):
                writer(feat, statuses, 1)
                expected = snapshot(tool, feat)
                result = subprocess.run([sys.executable, "-c", script, str(tool), str(feat), expected, timing],
                                        capture_output=True, timeout=30)
                lock = feat / ("." + filename + ".lock")
                state = json.loads(read(feat / filename))
                if result.returncode != 91 or not (lock / "owner.json").is_file():
                    return False, "异常退出未保留待核对的锁"
                if state["mode"] != ("manual" if timing == "before" else "full-auto"):
                    return False, "异常退出后状态不是完整的旧值或新值"
                rc, out = command(tool, feat, "mode", "--expected", snapshot(tool, feat), "--value", "semi-auto")
                if rc != 1 or "锁" not in out:
                    return False, "异常退出后锁未阻止写入：%s" % out
                # fixture 在明确确认子进程已退出后模拟人工清理。
                (lock / "owner.json").unlink()
                lock.rmdir()
                for leftover in feat.glob(".tw-state-*"):
                    leftover.unlink()
    return True, "PASS / 真实进程替换前后退出，保留完整状态和待核对锁"


def c_state_update_enter():
    with tempfile.TemporaryDirectory(prefix="tw-state-enter-") as tmp:
        for tool, feat, filename, writer, count in (
                (U8, fresh_8(tmp), "state.json", write_8, 8),
                (UR, fresh_rec(tmp), "record_state.json", write_rec, 5)):
            writer(feat, ["pending"] * count, 1)
            expected = snapshot(tool, feat)
            rc, out = command(tool, feat, "enter", "--expected", expected, "--stage", "2")
            if rc != 1 or "不允许进入" not in out or snapshot(tool, feat) != expected:
                return False, "非当前阶段未拒绝：%s" % out
            rc, out = command(tool, feat, "enter", "--expected", expected, "--stage", "1")
            state = json.loads(read(feat / filename))
            entry = next(iter(state["stages"].values()))
            if rc or entry["status"] != "in_progress" or not entry.get("started_at"):
                return False, "当前待启动阶段未能进入：%s" % out
            expected = snapshot(tool, feat)
            rc, out = command(tool, feat, "enter", "--expected", expected, "--stage", "1")
            if rc != 1 or snapshot(tool, feat) != expected:
                return False, "重复进入未拒绝：%s" % out
        statuses = base8_statuses(5)
        statuses[4] = "failed"
        write_8(fresh_8(tmp), statuses, 4)
        feat = fresh_8(tmp)
        expected = snapshot(U8, feat)
        rc, out = command(U8, feat, "enter", "--expected", expected, "--stage", "5")
        state = json.loads(read(feat / "state.json"))
        if rc or state["current_stage"] != 5 or state["stages"]["5_verify"]["status"] != "in_progress":
            return False, "阶段 5 特殊恢复失败：%s" % out
        statuses = baseR_statuses(4)
        statuses[3] = "failed"
        feat = fresh_rec(tmp)
        write_rec(feat, statuses, 4)
        expected = snapshot(UR, feat)
        rc, out = command(UR, feat, "enter", "--expected", expected, "--stage", "4")
        state = json.loads(read(feat / "record_state.json"))
        if rc or state["current_stage"] != 4 or state["stages"]["4_run"]["status"] != "in_progress":
            return False, "录制阶段 4 恢复失败：%s" % out
    return True, "PASS / 两套入口、越级与重复拒绝，以及各自失败恢复语义"


def c_state_complete_and_fail_8():
    pack = ROOT / "tw/packs/playwright-python"
    with tempfile.TemporaryDirectory(prefix="tw-complete8-") as tmp:
        feat = fresh_8(tmp)
        write_8(feat, base8_statuses(1), 1)
        for name in ("stage1_business.md", "stage1_cases.md"):
            (feat / name).write_text("证据", encoding="utf-8")
        args = ["complete", "--stage", "1", "--pack-dir", str(pack), "--value", "approve"]
        expected = snapshot(U8, feat)
        rc, out = command(U8, feat, *args, "--expected", expected)
        if rc != 1 or "缺失" not in out or snapshot(U8, feat) != expected:
            return False, "缺失产物未拒绝：%s" % out
        cases = {"feature": feat.name, "workflow": "8-stage", "expansion_mode": "full",
                 "evidence": {"degraded": False}, "cases": []}
        (feat / "stage1_cases.json").write_text("{}", encoding="utf-8")
        rc, out = command(U8, feat, *args, "--expected", expected)
        if rc != 1 or "结构化产物校验失败" not in out or snapshot(U8, feat) != expected:
            return False, "非法结构化产物未拒绝：%s" % out
        (feat / "stage1_cases.json").write_text(json.dumps(cases), encoding="utf-8")
        rc, out = command(U8, feat, "bypass", "--stage", "2", "--note", "用户跳过此阶段", "--expected", expected)
        if rc:
            return False, "跳过阶段失败：%s" % out
        expected = snapshot(U8, feat)
        rc, out = command(U8, feat, *args, "--expected", expected)
        state = json.loads(read(feat / "state.json"))
        if (rc or state["current_stage"] != 3 or state["stages"]["2_data"]["status"] != "skipped"
                or state["stages"]["3_assertion"]["status"] != "in_progress"):
            return False, "完成阶段未保留跳过并推进：%s" % out
        rc, out = command(U8, feat, *args, "--expected", snapshot(U8, feat))
        if rc != 1:
            return False, "重复完成阶段未拒绝"
        for mode, expected_stage in (("manual", 4), ("semi-auto", 4), ("full-auto", 5)):
            write_8(feat, base8_statuses(5), 5, mode=mode)
            rc, out = command(U8, feat, "fail", "--stage", "5", "--expected", snapshot(U8, feat))
            state = json.loads(read(feat / "state.json"))
            if rc or state["current_stage"] != expected_stage or state["stages"]["5_verify"]["status"] != "failed":
                return False, "%s 失败路径错误：%s" % (mode, out)
            if mode == "full-auto":
                rc, out = command(U8, feat, "mode", "--value", "manual", "--expected", snapshot(U8, feat))
                if rc or json.loads(read(feat / "state.json"))["current_stage"] != 4:
                    return False, "失败后切换模式未保持自洽：%s" % out
            rc, out = command(U8, feat, "rework", "--stage", "4", "--expected", snapshot(U8, feat))
            state = json.loads(read(feat / "state.json"))
            if rc or state["stages"]["4_case"]["status"] != "in_progress":
                return False, "失败后回拨阶段 4 错误：%s" % out
            rc, out = command(U8, feat, "complete", "--stage", "4", "--pack-dir", str(pack),
                              "--value", "approve", "--expected", snapshot(U8, feat))
            if rc or json.loads(read(feat / "state.json"))["current_stage"] != 4:
                return False, "回拨完成后未等待重试阶段 5：%s" % out
            rc, out = command(U8, feat, "enter", "--stage", "5", "--expected", snapshot(U8, feat))
            if rc or json.loads(read(feat / "state.json"))["current_stage"] != 5:
                return False, "阶段 5 特殊重试失败：%s" % out
    return True, "PASS / 产物、审查、跳过、重复完成与三种失败模式"


def c_state_complete_failure_record():
    pack = ROOT / "tw/packs/playwright-python"
    with tempfile.TemporaryDirectory(prefix="tw-record-complete-") as tmp:
        feat = fresh_rec(tmp)
        for mode in ("manual", "semi-auto", "full-auto"):
            write_rec(feat, baseR_statuses(4), 4, mode=mode)
            rc, out = command(UR, feat, "fail", "--stage", "4", "--expected", snapshot(UR, feat))
            state = json.loads(read(feat / "record_state.json"))
            expected_stage = 4 if mode == "full-auto" else 3
            rounds = state["stages"]["3_case"].get("rework_round", 0)
            if (rc or state["current_stage"] != expected_stage or state["stages"]["4_run"]["status"] != "failed"
                    or rounds != (0 if mode == "full-auto" else 1)):
                return False, "录制 4 失败模式 %s 错误：%s" % (mode, out)
            write_rec(feat, baseR_statuses(5), 5, mode=mode)
            rc, out = command(UR, feat, "fail", "--stage", "5", "--expected", snapshot(UR, feat))
            state = json.loads(read(feat / "record_state.json"))
            if rc or state["current_stage"] != 5 or state["stages"]["5_review"]["status"] != "failed" or "rework_round" in state["stages"]["3_case"]:
                return False, "审核链路失败路径错误：%s" % out
        write_rec(feat, baseR_statuses(5), 5, mode="semi-auto")
        expected = snapshot(UR, feat)
        args = ["rework", "--stage", "5", "--pack-dir", str(pack), "--note", "审核发现阻塞问题", "--value", "auto"]
        rc, out = command(UR, feat, *args, "--expected", expected)
        if rc != 1 or "产物缺失" not in out or snapshot(UR, feat) != expected:
            return False, "缺审核报告未拒绝：%s" % out
        (feat / "stage5_review.md").write_text("审核报告", encoding="utf-8")
        rc, out = command(UR, feat, *args, "--expected", expected)
        state = json.loads(read(feat / "record_state.json"))
        if (rc or state["current_stage"] != 3 or state["stages"]["3_case"]["rework_round"] != 1
                or state["stages"]["4_run"]["status"] != "pending"
                or state["stages"]["5_review"].get("_tw_rework_pending") is not True
                or state["stages"]["5_review"]["human_intervention"] is not False):
            return False, "需修回拨状态错误：%s" % out
        for stage in (3, 4):
            rc, out = command(UR, feat, "complete", "--stage", str(stage), "--pack-dir", str(pack),
                              "--value", "none", "--expected", snapshot(UR, feat))
            if rc:
                return False, "返工阶段 %s 完成失败：%s" % (stage, out)
        state = json.loads(read(feat / "record_state.json"))
        if state["current_stage"] != 5 or state["stages"]["5_review"]["status"] != "in_progress":
            return False, "返工后没有重新进入审核"
        rc, out = command(UR, feat, "complete", "--stage", "5", "--pack-dir", str(pack),
                          "--value", "deferred", "--expected", snapshot(UR, feat))
        state = json.loads(read(feat / "record_state.json"))
        if rc or state["current_stage"] != 6:
            return False, "最终审核完成失败：%s" % out
        # 旧的中断返工状态先停止，显式迁移后重跑阶段 4。
        statuses = ["done", "done", "in_progress", "done", "done"]
        write_rec(feat, statuses, 3, stage_extra={"3_case": {"rework_round": 1}})
        expected = snapshot(UR, feat)
        rc, out = command(UR, feat, "complete", "--stage", "3", "--pack-dir", str(pack),
                          "--value", "none", "--expected", expected)
        if rc != 1 or "adopt-rework" not in out or snapshot(UR, feat) != expected:
            return False, "旧返工状态未安全阻止：%s" % out
        rc, out = command(UR, feat, "adopt-rework", "--stage", "3", "--expected", expected)
        if rc:
            return False, "旧返工状态迁移失败：%s" % out
        rc, out = command(UR, feat, "complete", "--stage", "3", "--pack-dir", str(pack),
                          "--value", "none", "--expected", snapshot(UR, feat))
        state = json.loads(read(feat / "record_state.json"))
        if rc or state["current_stage"] != 4 or state["stages"]["4_run"]["status"] != "in_progress":
            return False, "旧返工状态未重跑阶段 4：%s" % out
    return True, "PASS / 录制失败、需修回拨、重新审核与旧状态迁移"


def c_record_completion_safety():
    pack = ROOT / "tw/packs/playwright-python"
    with tempfile.TemporaryDirectory(prefix="tw-record-safety-") as tmp:
        feat = fresh_rec(tmp)
        write_rec(feat, baseR_statuses(2), 2, mode="full-auto")
        (feat / "stage2_cases.md").write_text("用例", encoding="utf-8")
        cases = {"feature": feat.name, "workflow": "record-driven", "expansion_mode": "full",
                 "evidence": {"degraded": True}, "cases": []}
        (feat / "stage2_cases.json").write_text(json.dumps(cases), encoding="utf-8")
        expected = snapshot(UR, feat)
        rc, out = command(UR, feat, "complete", "--stage", "2", "--pack-dir", str(pack),
                          "--value", "deferred", "--expected", expected)
        if rc != 1 or "依据降级" not in out or snapshot(UR, feat) != expected:
            return False, "全自动降级证据未拦截：%s" % out
        write_rec(feat, baseR_statuses(5), 5, mode="semi-auto", stage_extra={"3_case": {"rework_round": 2}})
        (feat / "stage5_review.md").write_text("审核报告", encoding="utf-8")
        rc, out = command(UR, feat, "complete", "--stage", "5", "--pack-dir", str(pack),
                          "--value", "deferred", "--expected", snapshot(UR, feat))
        if rc:
            return False, "阶段 5 审核完成失败：%s" % out
        rc, out = command(UR, feat, "rework", "--stage", "5", "--pack-dir", str(pack),
                          "--value", "human", "--note", "用户要求返工", "--expected", snapshot(UR, feat))
        if rc:
            return False, "出口后的用户 fix 未回拨：%s" % out
        expected = snapshot(UR, feat)
        rc, out = command(UR, feat, "complete", "--stage", "3", "--pack-dir", str(pack),
                          "--value", "none", "--expected", expected)
        if rc != 1 or "超过上限" not in out or snapshot(UR, feat) != expected:
            return False, "回拨超过上限仍可推进：%s" % out
    return True, "PASS / 降级证据必停、出口 fix 回拨、超过上限停止"


def c_completion_next_stage_capability():
    import yaml
    from .workflow import isolated_plugin
    with tempfile.TemporaryDirectory(prefix="tw-complete-stub-") as tmp:
        plugin = isolated_plugin(tmp)
        pack = plugin / "tw/packs/playwright-python"
        manifest = pack / "pack.yaml"
        cfg = yaml.safe_load(read(manifest))
        cfg["stages"]["2"]["status"] = "stub"
        manifest.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
        feat = fresh_8(tmp)
        write_8(feat, base8_statuses(1), 1)
        for name in ("stage1_business.md", "stage1_cases.md"):
            (feat / name).write_text("证据", encoding="utf-8")
        cases = {"feature": feat.name, "workflow": "8-stage", "expansion_mode": "full",
                 "evidence": {"degraded": False}, "cases": []}
        (feat / "stage1_cases.json").write_text(json.dumps(cases), encoding="utf-8")
        tool = plugin / "tw/tools/update_state.py"
        rc, out = command(tool, feat, "complete", "--stage", "1", "--pack-dir", str(pack),
                          "--value", "approve", "--expected", snapshot(tool, feat))
        state = json.loads(read(feat / "state.json"))
        if rc or state["current_stage"] != 2 or state["stages"]["2_data"]["status"] != "pending":
            return False, "8 阶段下一个 stub 被提前启动：%s" % out
        workflow = plugin / "tw/workflows/record-driven/workflow.yaml"
        cfg = yaml.safe_load(read(workflow))
        cfg["stages"]["2"]["status"] = "stub"
        workflow.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
        feat = fresh_rec(tmp)
        write_rec(feat, baseR_statuses(1), 1)
        (feat / "stage1_record.md").write_text("录制记录", encoding="utf-8")
        tool = plugin / "tw/workflows/record-driven/tools/update_record_state.py"
        rc, out = command(tool, feat, "complete", "--stage", "1", "--pack-dir", str(pack),
                          "--value", "none", "--expected", snapshot(tool, feat))
        state = json.loads(read(feat / "record_state.json"))
        if rc or state["current_stage"] != 2 or state["stages"]["2_casegen"]["status"] != "pending":
            return False, "录制下一个 stub 被提前启动：%s" % out
    return True, "PASS / 两套工作流均保留下一个未实现阶段为 pending"
