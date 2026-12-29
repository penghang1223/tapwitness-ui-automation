"""Web pilot for the eight-stage workflow."""

from runtime.context import validate_references, validate_slots
from runtime.store import require

ID = "8-stage"
DIRECTORY = "workflows"
TEMPLATE = "templates/_template/state.json"
VERSION = "1.0.0"  # tw/protocols/stage-registry.md
CODE = 4
RUN = 5
END = 9
GATES = {1: "cases", 3: "assertions", 4: "plan", 5: "verification"}


def definition(tw, pack):
    validate_slots(pack, END - 1, "file")
    validate_references(tw, pack, pack, "file")
    return pack, VERSION


def gate(stage, mode, single):
    if mode == "full-auto" or (stage == RUN and mode == "manual"):
        return None
    return GATES.get(stage)


def failed(stage, mode, rounds):
    require(stage in (5, 6), "仅验证和回归可报告运行失败")
    if stage == 6:
        return 5, "regression_failed"
    return 5, "verification_failed"


def rework(stage, mode, rounds):
    require(stage == RUN, "仅允许验证失败后重开开发")
    return CODE, "repair_required"
