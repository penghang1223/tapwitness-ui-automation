"""Minimum Web pilot contracts. Never treat existence as a passing test."""

import ast
import hashlib
from pathlib import Path
from xml.etree import ElementTree

from .store import digest, inside, read_json, require


def load_yaml(text):
    try:
        import yaml
    except ImportError as exc:
        raise ValueError("缺少 PyYAML，请在工具环境安装 tw/runtime/requirements.txt") from exc

    class Loader(yaml.SafeLoader):
        def construct_mapping(self, node, deep=False):
            result = super().construct_mapping(node, deep=deep)
            require(len(result) == len(node.value), "YAML 有重复字段")
            return result

    try:
        data = yaml.load(text, Loader=Loader)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        raise ValueError(f"YAML 无效，行 {mark.line + 1 if mark else '?'}") from exc
    require(isinstance(data, dict), "YAML 顶层必须是映射")
    return data


def items(rows, field):
    require(isinstance(rows, list) and rows, f"{field} 需要非空数组")
    entries = {}
    for i, row in enumerate(rows):
        require(isinstance(row, dict), f"{field}[{i}] 不是对象")
        key = row.get("id")
        require(isinstance(key, str) and key.strip() == key and key and key not in entries,
                f"{field}[{i}].id 缺失或重复")
        entries[key] = row
    return entries


def assertions(rows, field, cases=None, implemented=False):
    covered = set()
    for key, row in items(rows, field).items():
        require(isinstance(row.get("point"), str) and row["point"].strip(),
                f"{field}.{key}.point 不能为空")
        if cases is not None:
            case = row.get("case_id")
            require(isinstance(case, str) and case in cases, f"{key}.case_id 引用不存在")
            covered.add(case)
            if implemented:
                require(row.get("stage4_implemented") is True, f"{key} 断言尚未实现")
        # The legacy schema stores progress and locator provenance alongside intent.
        for name in ("stage4_implemented", "implemented", "selector_source", "route_provisional"):
            row.pop(name, None)
    if cases is not None:
        require(covered == set(cases), f"以下用例没有断言: {sorted(set(cases) - covered)}")


def business(directory, state, files, implemented=False):
    """Return normalized business documents. Preserve expected values, routes and severity."""
    record = state["_tw"]["workflow_id"] == "record-driven"
    name = "stage2_cases.json" if record else "stage1_cases.json"
    if name not in files:
        return {}
    data = read_json(inside(directory, name))
    require(data.get("feature") == state["feature"] and
            data.get("workflow") == state["_tw"]["workflow_id"], f"{name} 任务标识错误")
    cases = items(data.get("cases"), "cases")
    if record:
        evidence = data.get("evidence")
        require(isinstance(evidence, dict) and isinstance(evidence.get("degraded"), bool),
                "缺少 evidence.degraded")
        require(not (state["mode"] == "full-auto" and evidence["degraded"]),
                "证据降级，全自动停止")
        single = state["_tw"]["single"]
        require(data.get("expansion_mode") == ("single" if single else "full")
                and (not single or len(cases) == 1), "录制派生范围不一致")
        require(data.get("source_record") in files and
                str(data.get("source_record")).startswith("recorded/"), "未关联本次录制脚本")
    for key, row in cases.items():
        if implemented:
            require(row.get("implemented") is True, f"{key} 用例尚未实现")
        row.pop("implemented", None)
        if record:
            plan = row.get("data_plan")
            require(isinstance(plan, dict) and plan.get("data_source") and plan.get("cleanup"),
                    f"{key}.data_plan 缺来源或清理")
            assertions(row.get("assertions"), f"{key}.assertions")
        else:
            row.pop("assertions", None)  # Stage 3 fills the reverse index.
    documents = {name: data}
    if "stage3_assertions.json" in files:
        doc = read_json(inside(directory, "stage3_assertions.json"))
        assertions(doc.get("assertions"), "assertions", cases, implemented)
        documents["stage3_assertions.json"] = doc
    return documents


def capture_files(directory):
    folder = inside(directory, "recorded")
    paths = sorted(folder.glob("*.py"))
    require(paths, "缺少 recorded/*.py")
    for path in paths:
        script = inside(folder, path.name)
        try:
            tree = ast.parse(script.read_text(encoding="utf-8"))
        except SyntaxError as exc:
            raise ValueError(f"{script.name} 录制脚本语法错误") from exc
        require(any(isinstance(n, ast.Call) for n in ast.walk(tree)), "录制脚本缺少调用")
    return [str(p.relative_to(directory)) for p in paths]


def fingerprints(root, files, documents=None):
    result = {}
    for name in files:
        path = inside(root, name)
        require(path.is_file(), f"缺少文件 {name}")
        data = path.read_bytes()
        require(data.strip(), f"空产物 {name}")
        if documents and name in documents:
            result[name] = digest(documents[name])
        else:
            require(data.decode("utf-8").strip(), f"空产物 {name}")
            result[name] = hashlib.sha256(data).hexdigest()
    return result


def code_paths(root, tests, sources):
    require(tests, "提交代码时须用 --test 指定测试文件")
    for name in tests + sources:
        require(Path(name).suffix == ".py" and not name.startswith("-") and str(Path(name)) == name,
                f"试点仅接收项目内 Python 文件: {name}")
        path = inside(root, name)
        require(not path.exists() or (path.is_file() and path.stat().st_nlink == 1),
                f"代码路径不是单一普通文件: {name}")
    return sorted(set(tests + sources))


def code_files(root, tests, sources):
    return fingerprints(root, code_paths(root, tests, sources))


def junit(path, returncode, expected=()):
    """Count testcase nodes, not self-reported totals or a green exit code alone."""
    try:
        tree = ElementTree.parse(path)
    except (OSError, ElementTree.ParseError) as exc:
        raise ValueError("缺少本次有效的 pytest JUnit 报告") from exc
    rows = list(tree.iter("testcase"))
    skipped = sum(row.find("skipped") is not None for row in rows)
    failed = sum(row.find("failure") is not None or row.find("error") is not None for row in rows)
    counts = dict(total=len(rows), skipped=skipped, failed=failed, returncode=returncode)
    if expected:
        seen = {str(Path(row.get("file"))) for row in rows if row.get("file")}
        counts["missing_files"] = sorted({str(Path(name)) for name in expected} - seen)
    if failed or returncode not in (0, 5):
        return dict(counts, outcome="failed")
    if not rows or skipped or returncode != 0 or counts.get("missing_files"):
        return dict(counts, outcome="unverified")
    return dict(counts, outcome="passed")
