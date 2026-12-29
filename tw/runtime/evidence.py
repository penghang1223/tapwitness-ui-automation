"""Join approved business rows to exact pytest node IDs without inventing coverage."""

from pathlib import Path

from .contracts import items
from .store import inside, read_json, require

PLAN = "execution.json"
DATA = "stage2_data.json"


def supplemental(stage, record, code):
    if stage == code:
        return [PLAN]
    if not record and stage == 2:
        return [DATA]
    return []


def declared(value):
    return isinstance(value, str) and bool(value.strip()) and value.strip().lower() not in (
        "待确认", "未知", "unknown", "todo", "tbd", "待验证")


def steps(value):
    return isinstance(value, list) and bool(value) and all(declared(item) for item in value)


def data_plan(plan, case):
    require(isinstance(plan, dict) and plan.get("access") in ("read", "write"),
            f"{case}.data_plan.access 需明确 read 或 write")
    require(declared(plan.get("data_source")) and
            (declared(plan.get("cleanup")) or steps(plan.get("cleanup"))),
            f"{case} 数据来源或清理方式未确认")
    if plan["access"] == "write":
        for key in ("setup", "cleanup", "isolation_key", "visibility", "precondition_data"):
            value = plan.get(key)
            values = value if key in ("setup", "cleanup") and isinstance(value, list) else [value]
            require(steps(values) and all(v.strip().lower() not in ("none", "无", "不适用", "n/a")
                                          for v in values),
                    f"{case}.data_plan.{key} 未确认")
        require(plan.get("verified") is True, f"{case} 写入数据可见性未验证")
        require("{owner}" in plan["isolation_key"], f"{case} 隔离键缺少运行归属 {{owner}}")


def assertion_rule(row, planning, record):
    key = row["id"]
    routes = row.get("route")
    if record and isinstance(routes, str):
        routes = [routes]
    require(steps(routes) and len(set(routes)) == len(routes) and set(routes) <= {"UI", "DB", "API"},
            f"{key} 断言路由无效")
    if planning:
        require(row.get("route_provisional", False) is False, f"{key} 路由仍待核实")
        require(row.get("selector_source") not in ("source", "unverified"), f"{key} 断言定位未核实")
    mode = row.get("observation", "check")
    require(mode in ("check", "terminal", "never"), f"{key} 观察语义未知")
    if row.get("assertion_type") == "negative":
        require(mode in ("terminal", "never"), f"{key} 负面断言需指定 terminal 或 never")
    if mode == "never":
        ms = row.get("window_ms")
        require(type(ms) is int and ms > 0, f"{key} 需要正整数 window_ms")
        return dict(mode=mode, window_ms=ms)
    if mode == "terminal":
        require(declared(row.get("wait_condition")), f"{key} 终态断言缺少完成条件")
    return dict(mode=mode)


def contract(engine, files, tests=()):
    """Validate incrementally. Only a reviewed plan can supply execution targets."""
    directory = engine.directory

    def load(name):
        return read_json(inside(directory, name))

    case_file = "stage2_cases.json" if engine.record else "stage1_cases.json"
    if case_file not in files:
        return {}
    cases = items(load(case_file)["cases"], "cases")
    rows = {}
    for key, case in cases.items():
        require(declared(case.get("title")) and declared(case.get("evidence")) and steps(case.get("steps")),
                f"{key} 缺少标题、依据或执行步骤")
        if not engine.record:
            require(case.get("evidence_level") in ("confirmed", "inferred"), f"{key} 依据等级无效")
        values = case.get("data_rows", [])
        require(isinstance(values, list), f"{key}.data_rows 必须是数组")
        rows[key] = set(items(values, f"{key}.data_rows")) if values else {"default"}
    if engine.record:
        plans = {key: case["data_plan"] for key, case in cases.items()}
    elif DATA in files:
        plans = load(DATA)["plans"]
        require(isinstance(plans, dict) and set(plans) == set(cases), "数据计划与用例 ID 不一致")
    else:
        return {}
    for key, plan in plans.items():
        data_plan(plan, key)

    if not engine.record and "stage3_assertions.json" not in files:
        return {}
    assertions = {key: [] for key in cases}
    if engine.record:
        assertions = {key: case["assertions"] for key, case in cases.items()}
    else:
        for row in load("stage3_assertions.json")["assertions"]:
            assertions[row["case_id"]].append(row)

    required = {(key, rid): {} for key in cases for rid in rows[key]}
    for key, group in assertions.items():
        for row in group:
            require(row.get("case_id", key) == key, f"{key} 嵌套断言归属冲突")
            selected = row.get("row_ids", sorted(rows[key]))
            require(isinstance(selected, list) and selected and len(set(selected)) == len(selected)
                    and set(selected) <= rows[key], f"{key}.{row['id']} 数据行引用无效")
            # Provisional routes are allowed until plan review.
            rule = assertion_rule(row, PLAN in files, engine.record)
            for rid in selected:
                required[key, rid][row["id"]] = rule
    for pair, rules in required.items():
        require(rules, f"数据行 {pair} 没有断言")
    if PLAN not in files:
        return {}

    execution = load(PLAN)
    nodes = execution["nodes"]
    require(isinstance(nodes, list), "execution.json.nodes 应为数组")
    targets = {}
    for i, node in enumerate(nodes):
        pair = node["case_id"], node.get("row_id", "default")
        name = node["nodeid"]
        require(pair in required, f"nodes[{i}] 用例或数据行不存在或被重复映射")
        require(isinstance(name, str) and "::" in name and name not in targets and name.split("::", 1)[1],
                f"nodes[{i}] pytest nodeid 缺失或重复")
        filename = name.split("::", 1)[0]
        require(Path(filename).suffix == ".py" and str(Path(filename)) == filename,
                f"{name} 测试路径无效")
        inside(engine.root, filename)
        engine.context.check_tests(engine.root, [filename])
        require(not tests or filename in tests, f"{filename} 未列入 --test")
        targets[name] = dict(case_id=pair[0], row_id=pair[1], assertions=required.pop(pair),
                             write=plans[pair[0]]["access"] == "write")
    require(not required, f"以下用例数据行没有执行节点 {sorted(required)}")
    if "source" in execution or engine.context.local.get("frontend"):
        require(engine.context.local.get("frontend"), "未配置 frontend，不能直接采信源码索引")
        from .source_index import check_source
        check_source(engine, execution.get("source"))
    return targets


def coverage(report, run, result):
    require(report.get("run_id") == run["run_id"], "运行回执不属于本次执行")
    nodes = report["nodes"]
    require(isinstance(nodes, dict), "运行节点回执类型错误")
    missing_nodes, missing_assertions, missing_cleanup = [], {}, []
    seen = 0
    required = 0
    for name, target in run["targets"].items():
        node = nodes.get(name, {})
        if node.get("phases") != [["setup", "passed"], ["call", "passed"], ["teardown", "passed"]]:
            missing_nodes.append(name)
        expected = set(target["assertions"])
        checks = node.get("checks", {})
        missing = sorted(key for key in expected if checks.get(key) != [True])
        require(not (set(checks) - expected), f"{name} 存在未声明的断言")
        required += len(expected)
        seen += len(expected) - len(missing)
        if missing:
            missing_assertions[name] = missing
        if target["write"] and node.get("cleanup") != [True]:
            missing_cleanup.append(name)
    result.update(run_id=run["run_id"], required_nodes=len(run["targets"]),
                  passed_nodes=len(run["targets"]) - len(missing_nodes), missing_nodes=missing_nodes,
                  required_assertions=required, passed_assertions=seen,
                  missing_assertions=missing_assertions, missing_cleanup=missing_cleanup)
    if result["outcome"] == "passed" and (missing_nodes or missing_assertions or missing_cleanup
                                          or len(nodes) != result["total"]):
        result.update(outcome="unverified", reason="节点、断言、清理或报告数量不完整")
