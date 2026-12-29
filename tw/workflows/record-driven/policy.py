"""Recording-specific gates, retry budget and final review."""

from runtime.context import check_version, validate_references, validate_slots
from runtime.contracts import load_yaml
from runtime.store import inside, require

ID = "record-driven"
DIRECTORY = "record-workflows"
TEMPLATE = "workflows/record-driven/templates/record_state.json"
DEFINITION = "workflows/record-driven/workflow.yaml"
CODE = 3
RUN = 4
END = 6
GATES = {1: "capture", 2: "cases", 3: "plan", 5: "final_review"}


def check_definition(wf):
    check_version(wf, ID)
    require(wf.get("workflow_id") == ID, "录制 workflow_id 不匹配")
    validate_slots(wf, END - 1, "pack_path")
    require(isinstance(wf.get("state"), dict) and wf["state"].get("max_stage") == END,
            "录制 state.max_stage 应为 6")
    require(wf.get("rollback") == {"4": 3, "5": 3}, "录制 rollback 规则与执行策略不同")
    require(wf.get("failed_allowed") == ["4_run", "5_review"], "录制 failed_allowed 不匹配")
    require(wf.get("pause_points") == [2, 5], "录制 pause_points 不匹配")
    keys = [wf["stages"][str(n)].get("key") for n in range(1, END)]
    require(keys == ["1_capture", "2_casegen", "3_case", "4_run", "5_review"],
            "录制阶段 key 与状态模型不一致")
    for n, expected in enumerate(("none", "mandatory", "substep", "none", "mandatory"), 1):
        require(wf["stages"][str(n)].get("review_gate") == expected,
                f"stages.{n}.review_gate 应为 {expected}")
    packs = wf.get("applies_to_packs")
    require(isinstance(packs, list) and packs and all(isinstance(p, str) and p for p in packs),
            "applies_to_packs 须为非空列表")


def definition(tw, pack):
    wf = load_yaml((tw / DEFINITION).read_text(encoding="utf-8"))
    check_definition(wf)
    name = pack["pack_id"]
    require(name in wf["applies_to_packs"], f"{name} 不支持录制工作流")
    capability = pack.get("auxiliary", {}).get("record", {})
    require(isinstance(capability, dict) and isinstance(capability.get("file"), str)
            and inside(tw / "packs" / name, capability["file"]).is_file(),
            f"{name} 缺少可用的 auxiliary.record")
    validate_references(tw, pack, wf, "pack_path")
    return wf, wf["version"]


def gate(stage, mode, single):
    if mode == "full-auto" and not (stage == 1 and single):
        return None
    return GATES.get(stage)


def failed(stage, mode, rounds):
    require(stage == RUN, "仅录制执行阶段可报告运行失败")
    return RUN, "verification_failed"


def rework(stage, mode, rounds):
    require(stage in (4, 5), "仅执行或审核失败可回拨")
    if stage == 4 and mode == "full-auto":
        return stage, "manual_diagnosis"
    if rounds >= 2:
        return stage, "rework_limit"
    return CODE, None
