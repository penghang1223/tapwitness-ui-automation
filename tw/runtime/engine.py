"""Common mechanics for isolated, single-host pilot tasks."""

import copy
from pathlib import Path
from uuid import uuid4

from .contracts import business, capture_files, code_files, code_paths, fingerprints
from .context import WEB
from .evidence import contract, supplemental
from .store import Conflict, digest, inside, now, read_json, require


class Engine:
    def __init__(self, tw, root, workflow, policy, feature, context):
        self.root, self.policy, self.workflow = root, policy, workflow
        self.feature, self.context = feature, context
        self.directory = inside(root, f".claude/tw-pilot/{policy.DIRECTORY}/{feature}")
        self.path = inside(self.directory, Path(policy.TEMPLATE).name)
        self.template = read_json(tw / policy.TEMPLATE)
        self.keys = list(self.template["stages"])
        self.definition = context.definition
        self.record = workflow == "record-driven"
        self.code = policy.CODE
        self.run = policy.RUN
        self.end = policy.END
        require(len(self.keys) == self.end - 1, "模板阶段数量不匹配")
        for n in range(1, self.end):
            entry = self.definition["stages"][str(n)]
            require(entry.get("status") == "implemented" and entry.get("command")
                    and self.definition["artifacts"].get(str(n)), f"阶段 {n} 定义不完整")
            if self.record:
                require(entry["key"] == self.keys[n - 1], "录制模板与定义不符")

    def initial(self, mode, single):
        require(self.record or not single, "--single 仅用于录制试点")
        state = copy.deepcopy(self.template)
        state.pop("_schema_notes", None)
        state.update(feature=self.feature, created=now(), mode=mode)
        state["stages"][self.keys[0]]["started_at"] = state["created"]
        state["_tw"] = dict(state_schema=2, workflow_id=self.workflow, revision=0,
                            profile=self.context.fingerprint, binding=self.context.binding,
                            versions=self.context.versions, single=single, phase="ready", step="stage",
                            pending_review=None, receipts={}, files={}, code={}, tests=[],
                            history=[], verification=None, attempts=0, active_run=None)
        return state

    def stage(self, state, n=None):
        return state["stages"][self.keys[(n or state["current_stage"]) - 1]]

    def check(self, state):
        meta = state.get("_tw")
        require(isinstance(meta, dict) and meta.get("state_schema") == 2
                and meta.get("workflow_id") == self.workflow and state.get("feature") == self.feature,
                "试点格式或任务身份不匹配，拒绝接管")
        require(self.context.binding["pack"] == WEB, "移动端只开放配置解析与历史检查")
        if "binding" in meta:
            require(meta["binding"] == self.context.binding, "任务绑定已改变")
            require(meta["profile"] == self.context.fingerprint, "有效项目配置已变，请核对后恢复或另建试点")
            for field in ("contract_digest", "workflow_version", "core_version", "profile_schema"):
                require(meta["versions"][field] == self.context.versions[field],
                        f"任务版本不兼容: {field}，请使用原版本或另建试点")
        else:
            require(not self.context.binding["subsystem"] and "versions" not in meta
                    and meta["profile"] == self.context.previous_digest,
                    "早期试点仅支持原单栈配置，禁止自动改绑")
        n = state["current_stage"]
        require(type(n) is int and 1 <= n <= self.end, "当前阶段无效")
        require(state["mode"] in ("manual", "semi-auto", "full-auto"), "模式无效")
        require(isinstance(state["stages"], dict) and set(state["stages"]) == set(self.keys),
                "阶段键不一致")
        for i in range(1, self.end):
            entry = self.stage(state, i)
            expected = "done" if i < n else "in_progress" if i == n else "pending"
            require(isinstance(entry, dict) and entry.get("status") == expected,
                    f"阶段 {i} 与当前指针不一致")
        phase = meta["phase"]
        require(phase in ("ready", "blocked", "awaiting_review", "running", "finished")
                and (phase == "finished") == (n == self.end)
                and (phase == "awaiting_review") == bool(meta["pending_review"])
                and (phase == "running") == bool(meta["active_run"]), "阶段与执行状态不一致")
        require(meta["step"] == "stage" or (n == self.code and meta["step"] == "implement"),
                "无效的开发子步骤")
        required = {name for i in range(1, n) for name in self.names(i)}
        require(meta.get("evidence_schema", 0) in (0, 1), "未知执行证据版本")
        if meta.get("evidence_schema"):
            for i in range(1, n + (meta["step"] == "implement")):
                required.update(supplemental(i, self.record, self.code))
        if meta["step"] == "implement":
            required.add(self.names(n)[0])
        require(required <= set(meta["files"]), "缺少历史产物摘要")
        if n > self.run:
            require(meta["verification"] and meta["verification"]["outcome"] == "passed",
                    "本地测试没有通过回执")
        if meta.get("evidence_schema"):
            for stage in self.run_stages():
                if n > stage:
                    receipt = meta["verification" if stage == self.run else "regression"]
                    require(receipt.get("run_id") and receipt["required_nodes"] == receipt["passed_nodes"] > 0
                            and receipt["required_assertions"] == receipt["passed_assertions"] > 0
                            and not receipt["missing_cleanup"], "缺少节点、断言或清理回执")
        if not self.record and n > 6:
            require(meta.get("regression", {}).get("outcome") == "passed", "回归未通过")
        if self.record and n == self.end:
            require(meta.get("reviewer") and meta.get("review") in ("pass", "needs_fix")
                    and (meta["review"] == "pass" or meta.get("disposition") == "accepted_with_risk"),
                    "缺少最终审核结论")
        if n > self.code:
            require(meta["code"] and meta["tests"], "没有已绑定的测试代码")

    def names(self, n):
        return self.definition["artifacts"][str(n)]

    def inspect_legacy(self, state, preview=False, code=None):
        """Compare existing files without initializing, inferring approvals or running tests."""
        folder = inside(self.root, f".claude/{self.policy.DIRECTORY}/{self.feature}")
        require("_tw" not in state and state.get("feature") == self.feature,
                "只读对照只接受同名原格式任务")
        require(state.get("workflow", "8-stage") == self.workflow, "任务类型不匹配")
        stages = state["stages"]
        require(isinstance(stages, dict) and all(isinstance(stages.get(k), dict) for k in self.keys),
                "阶段记录缺失或类型错误")
        issues, names = [], []
        active = [k for k in self.keys if stages[k].get("status") == "in_progress"]
        if len(active) > 1:
            issues.append("多个阶段同时执行")
        for i, key in enumerate(self.keys, 1):
            if stages[key].get("status") == "done":
                names.extend(self.names(i))
                if state.get("mode") == "semi-auto" and stages[key].get("review_needed"):
                    issues.append(f"{key} 待核对历史审查决定")
        if not self.record and stages["5_verify"].get("status") == "failed":
            issues.append("验证失败，停止正常回归")
        if self.record and "stage1_record.md" in names:
            try:
                names.extend(capture_files(folder))
            except (ValueError, OSError) as exc:
                issues.append(str(exc))
        checked = {}
        for name in names:
            try:
                checked.update(fingerprints(folder, [name]))
            except (ValueError, OSError) as exc:
                issues.append(str(exc))
        try:
            single = self.record and "stage2_cases.json" in names and read_json(
                inside(folder, "stage2_cases.json")).get("expansion_mode") == "single"
            shadow = self.initial(state.get("mode", "manual"), single)
            business(folder, shadow, names, stages[self.keys[self.code - 1]].get("status") == "done")
        except (ValueError, OSError) as exc:
            issues.append(str(exc))
        view = dict(directory=str(folder), feature=self.feature, workflow=self.workflow,
                    **self.context.public(), stage=state["current_stage"], issues=issues,
                    read_only=True, verification="unknown", checked_files=len(names))
        if preview:
            from .migration import preview_legacy
            view.update(preview_legacy(self, folder, state, checked, issues, code or {}))
        return view

    def snapshot(self, state, extra=(), check_code=True, implementing=False):
        meta = state["_tw"]
        names = sorted(set(meta["files"]).union(extra))
        docs = business(self.directory, state, names,
                        implemented=implementing or state["current_stage"] > self.code)
        files = fingerprints(self.directory, names, docs)
        changed = [k for k, v in meta["files"].items() if files[k] != v]
        require(not changed, f"已确认的输入改变，停止并重新审核: {changed}")
        if meta.get("evidence_schema"):
            contract(self, names, meta["tests"])
        if check_code and meta["code"]:
            require(fingerprints(self.root, meta["code"]) == meta["code"],
                    "受审代码已改变，需重验")
        if meta.get("suite"):
            require(fingerprints(self.root, meta["suite"]) == meta["suite"], "回归代码已改变")
        for receipt in (meta.get("verification"), meta.get("regression")):
            if receipt and receipt["outcome"] == "passed":
                evidence = receipt.get("evidence")
                require(evidence and fingerprints(self.directory, evidence) == evidence,
                        "已通过的 pytest 报告缺失或已改变")
        return files

    def plan(self, state):
        self.check(state)
        n, meta = state["current_stage"], state["_tw"]
        actions = {"finished": "finished", "blocked": "blocked",
                   "running": "reconcile_run", "awaiting_review": "await_decision"}
        action = actions.get(meta["phase"], "submit")
        result = dict(feature=self.feature, workflow=self.workflow, stage=n,
                      evidence_level="assertions" if meta.get("evidence_schema") else "files",
                      binding=self.context.binding, sources=self.context.sources,
                      versions=meta.get("versions", "unknown"),
                      mode=state["mode"], single=meta["single"], revision=meta["revision"],
                      phase=meta["phase"], attempts=meta["attempts"],
                      directory=str(self.directory), pending_review=meta["pending_review"],
                      reason=meta.get("reason"), verification=meta["verification"],
                      active_run=meta["active_run"], disposition=meta.get("disposition"),
                      reserved=meta.get("reserved", []), migration=meta.get("migration"))
        if n < self.end:
            entry = self.definition["stages"][str(n)]
            result.update(command="/tw:" + entry["command"], files=self.outputs(state),
                          handbook=entry.get("file") or entry.get("pack_path"))
            if meta["phase"] == "ready":
                if n in self.run_stages():
                    action = "run"
                elif n == self.code:
                    action = "implement" if meta["step"] == "implement" else "plan_code"
        result["action"] = action
        return result

    def run_stages(self):
        return (self.run,) if self.record else (self.run, 6)

    def outputs(self, state):
        n = state["current_stage"]
        files = self.names(n)
        extra = supplemental(n, self.record, self.code) if state["_tw"].get("evidence_schema") else []
        if n == self.code:
            return files[:1] + extra if state["_tw"]["step"] == "stage" else files[1:]
        return files + extra

    def advance(self, state):
        n, meta = state["current_stage"], state["_tw"]
        if n == self.code and meta["step"] == "stage":
            meta["step"] = "implement"
            return
        entry = self.stage(state)
        entry.update(status="done", completed_at=now(),
                     human_intervention=bool(entry.get("human_intervention")))
        state["current_stage"] += 1
        meta.update(step="stage", attempts=0)
        if state["current_stage"] == self.end:
            meta["phase"] = "finished"
            meta.pop("reserved", None)
        else:
            self.stage(state).update(status="in_progress", started_at=now())

    def reopen(self, state, target, reason):
        meta = state["_tw"]
        for i in range(target, self.end):
            entry = self.stage(state, i)
            if entry["status"] != "pending":
                meta["history"].append(dict(stage=i, previous=entry, at=now()))
            state["stages"][self.keys[i-1]] = copy.deepcopy(self.template["stages"][self.keys[i-1]])
            for name in self.names(i) + supplemental(i, self.record, self.code):
                meta["files"].pop(name, None)
        state["current_stage"] = target
        self.stage(state).update(status="in_progress", started_at=now())
        meta.update(phase="blocked" if reason else "ready", reason=reason, step="stage",
                    pending_review=None, attempts=0)
        if target <= self.code:
            meta.update(code={}, tests=[])
        if target <= self.run:
            meta.update(verification=None, suite={}, regression={})

    def rework(self, state):
        n, meta = state["current_stage"], state["_tw"]
        count = self.stage(state, self.code).get("rework_round", 0)
        target, reason = self.policy.rework(n, state["mode"], count)
        if target == n:
            meta.update(phase="blocked", reason=reason, pending_review=None)
            return
        self.reopen(state, target, reason)
        if self.record:
            self.stage(state)["rework_round"] = count + 1

    def candidate(self, state, extra, conclusion=None):
        meta = state["_tw"]
        n = state["current_stage"]
        files = self.snapshot(state, extra)
        gate = self.policy.gate(n, state["mode"], meta["single"])
        if n == self.code and meta["step"] == "implement":
            gate = None
        elif not gate and n in self.policy.GATES and state["mode"] == "full-auto":
            self.stage(state)["review_needed"] = True
        if gate:
            pending = dict(gate=gate, files=files, conclusion=conclusion)
            pending["digest"] = digest([pending, meta["code"], meta["revision"]])
            meta.update(phase="awaiting_review", pending_review=pending)
        elif conclusion == "needs_fix":
            self.rework(state)
        else:
            meta["files"] = files
            self.advance(state)

    def reserve(self, state, args):
        meta = state["_tw"]
        require(meta["phase"] == "ready" and meta["step"] == "implement",
                "仅开发计划通过后可预约文件")
        self.snapshot(state)
        self.context.check_tests(self.root, args.test)
        meta["reserved"] = code_paths(self.root, args.test, args.source)

    def release(self, state, args):
        meta = state["_tw"]
        require(meta["phase"] == "blocked" and args.reason.strip() and
                (meta.get("reserved") or meta["code"]) and not meta.get("released"),
                "仅已阻塞的任务可说明原因并释放预约")
        meta.pop("reserved", None)
        meta["released"] = True

    def submit(self, state, args):
        n, meta = state["current_stage"], state["_tw"]
        require(meta["phase"] == "ready" and n not in self.run_stages(),
                "当前动作不可 submit，请查看 plan")
        extra = self.outputs(state)
        if self.record and n == 1:
            extra = extra + capture_files(self.directory)
        if self.record and n == 5:
            require(args.conclusion in ("pass", "needs_fix") and (args.reviewer or "").strip(),
                    "最终审核需要 --conclusion 和 --reviewer")
            meta["reviewer"] = args.reviewer
            meta["review"] = args.conclusion
        else:
            require(not args.conclusion, "当前阶段不接受审核结论")
        if n == self.code and meta["step"] == "implement":
            self.snapshot(state, implementing=True)
            self.context.check_tests(self.root, args.test)
            meta.update(code=code_files(self.root, args.test, args.source), tests=args.test)
            paths = sorted(meta["code"])
            require(meta.get("reserved", paths) == paths, "代码清单与预约不符，请先更新预约")
            meta["reserved"] = paths
        else:
            require(not args.test and not args.source, "仅实现阶段接收代码清单")
        self.candidate(state, extra, args.conclusion)

    def decide(self, state, args):
        meta = state["_tw"]
        pending = meta["pending_review"]
        if not pending or args.digest != pending["digest"]:
            raise Conflict("无匹配的待审版本")
        decision = args.decision
        require(decision, "缺少 --decision")
        if decision == "revise":
            require(pending["gate"] != "verification", "运行结果请使用 fix")
            meta.update(phase="ready", pending_review=None)
            return
        if decision == "fix" and pending["gate"] in ("verification", "final_review"):
            self.rework(state)
            return
        files = self.snapshot(state, pending["files"])
        if files != pending["files"]:
            raise Conflict("候选已改变，旧决定无效")
        needs_fix = pending["conclusion"] == "needs_fix"
        if decision == "accept":
            require(needs_fix and args.reason.strip(), "带风险放行需说明原因")
            self.stage(state).update(human_intervention=True, intervention_note=args.reason)
            meta["disposition"] = "accepted_with_risk"
        else:
            require(decision == "approve" and not needs_fix, "需修不能作为通过，请 fix 或 accept")
        meta.update(phase="ready", pending_review=None, files=files)
        self.advance(state)

    def retry(self, state, args):
        meta = state["_tw"]
        if meta.pop("released", False) and meta["code"]:
            meta["reserved"] = sorted(meta["code"])
        require(meta["phase"] == "blocked" and args.reason.strip(), "重试需处于阻塞状态并说明原因")
        require(meta["reason"] not in ("rework_limit", "manual_diagnosis"),
                "回拨达到限制，请人工诊断")
        if meta["attempts"] >= 8:
            self.rework(state)
            return
        if meta["reason"] in ("verification_failed", "regression_failed"):
            # A script repair may change declared sources, never the frozen business data.
            self.snapshot(state, check_code=False)
            meta["code"] = fingerprints(self.root, meta["code"])
        meta.update(phase="ready", reason=None)

    def begin_run(self, state, args):
        n, meta = state["current_stage"], state["_tw"]
        require(meta["phase"] == "ready" and n in self.run_stages(), "当前阶段不可运行")
        self.snapshot(state)
        require(not args.suite or n != self.run, "--suite 仅用于主线回归")
        require(n == self.run or args.suite, "回归须显式列出 --suite 文件")
        tests = list(dict.fromkeys(meta["tests"] + args.suite))
        self.context.check_tests(self.root, tests)
        inputs = code_files(self.root, tests, list(meta["code"]))
        meta.update(phase="running", active_run=dict(op=args.op_id, started_at=now(),
                                                   python=args.python, tests=tests, inputs=inputs))
        if meta.get("evidence_schema"):
            targets = contract(self, meta["files"], meta["tests"])
            require(targets, "缺少已审批的测试节点")
            meta["active_run"].update(run_id=uuid4().hex, targets=targets)
        meta["attempts"] += 1

    def finish_run(self, state, result):
        n, meta = state["current_stage"], state["_tw"]
        run = meta["active_run"]
        self.snapshot(state)
        require(fingerprints(self.root, run["inputs"]) == run["inputs"], "运行期间代码发生变化")
        meta.update(active_run=None, phase="ready")
        run.update(result=result, completed_at=now())
        meta["history"].append(run)
        if n == self.run:
            meta["verification"] = dict(result, op=run["op"])
        if result["outcome"] == "passed":
            if n != self.run:
                meta.update(regression=result, suite=run["inputs"])
            self.candidate(state, self.outputs(state))
        elif n != self.run:
            target, reason = self.policy.failed(n, state["mode"], 0)
            self.reopen(state, target, reason)
        elif meta["attempts"] >= 8:
            self.rework(state)
        else:
            _, reason = self.policy.failed(n, state["mode"], 0)
            meta.update(phase="blocked", reason=reason)

    def interrupt(self, state, args):
        meta = state["_tw"]
        require(meta["phase"] == "running" and args.reason.strip(),
                "需先人工核对运行已结束，并填写 --reason")
        meta["history"].append(dict(unknown=meta["active_run"], reason=args.reason))
        meta["active_run"] = None
        if state["current_stage"] == self.run:
            meta.update(verification=None, phase="blocked", reason="verification_failed")
        else:
            target, reason = self.policy.failed(state["current_stage"], state["mode"], 0)
            self.reopen(state, target, reason)
