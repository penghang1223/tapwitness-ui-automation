# -*- coding: utf-8 -*-
"""测试代码规范扫描（TW L0 工具，/tw:ui-test-lint 的确定性检查部分）

**它查什么**：PO 边界工具（域包 auxiliary.code-boundary）之外的测试代码规范——
断言归属与失败信息、等待纪律、PO 结构/文档、命名与 fixture、allure/parametrize 卫生。
规则码、判级、修复分级见 `tw/protocols/test-style-protocol.md`（唯一真相源）。

**它不做什么**：不改代码、不写文件、不 git 操作、不 import 域包；不替代 boundary 的
B1/B2（测试层穿透 PO），也不替代人工审查（断言强度、定位符稳定性、组件抽象等）。

跑法：
    python -I tw/tools/check_test_style.py --files <...>
    python -I tw/tools/check_test_style.py --root <test_root> --root <page_objects> \\
        --profile <profile> --format json
退出码：0 无 error；1 有 error 或 --strict 有 warning；2 用法/IO 错误。
"""

import argparse
import ast
import json
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

VERSION = "1.0.0"

TEST_FILE_RE = re.compile(r"(^test_.*\.py$|.*_test\.py$|^conftest\.py$)")
CJK_RE = re.compile(r"[一-鿿]")
EXEMPT_RE = re.compile(r"#\s*tw-style-exempt(?:\[([^\]]*)\])?:\s*(.*)$")

SKIP_DIRS = {"__pycache__", ".git", ".venv", "venv", "env", "node_modules",
             ".pytest_cache", ".mypy_cache", "site-packages", "allure-results",
             "allure-report", ".claude"}

# 返回 Locator 的 Playwright 调用（用于 S040/S042/S050 的“是定位符”判定）
LOCATOR_ATTRS = {
    "locator", "frame_locator", "get_by_role", "get_by_text", "get_by_placeholder",
    "get_by_label", "get_by_alt_text", "get_by_title", "get_by_test_id",
    "query_selector", "query_selector_all",
}
LOCATOR_RETURNING = LOCATOR_ATTRS | {"first", "last", "nth", "filter"}

IMMEDIATE_APIS = {"is_visible", "is_hidden", "is_enabled", "is_checked",
                  "is_disabled", "is_editable"}

BUILTIN_FIXTURES = {
    "self", "cls", "page", "request", "tmp_path", "tmp_path_factory", "pytestconfig",
    "capsys", "capfd", "caplog", "monkeypatch", "browser", "browser_name",
    "browser_type", "context", "browser_context", "record_property",
    "record_xml_attribute", "record_testsuite_property", "event_loop",
}

NAV_PREFIX_RE = re.compile(r"^(goto|open|navigate|enter|switch_to)_")
SEVERITY_MARK = {"error": "✗", "warning": "⚠", "info": "ℹ"}


# ---------------------------------------------------------------- 基础工具

def is_under(path, root):
    if root is None:
        return False
    try:
        Path(path).resolve().relative_to(Path(root).resolve())
        return True
    except (ValueError, OSError):
        return False


def call_name(node):
    """返回调用点的最后一段名字：foo.bar() → bar；bar() → bar。"""
    if not isinstance(node, ast.Call):
        return ""
    f = node.func
    if isinstance(f, ast.Attribute):
        return f.attr
    if isinstance(f, ast.Name):
        return f.id
    return ""


def dotted(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return ".".join(reversed(parts))


def _is_locator_call(node):
    return isinstance(node, ast.Call) and call_name(node) in LOCATOR_ATTRS


def is_locator_expr_outer(node):
    """表达式的**最外层**是否返回 Locator（不含链式后接 .count()/.inner_text() 等）。"""
    if isinstance(node, ast.Call):
        return call_name(node) in LOCATOR_RETURNING
    if isinstance(node, ast.Attribute):
        return node.attr in LOCATOR_RETURNING
    return False


def has_string_constant_arg(call):
    return any(isinstance(a, ast.Constant) and isinstance(a.value, str)
               for a in call.args)


def _parent_map(tree):
    parents = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[child] = node
    return parents


def _enclosing_function(node, parents):
    cur = parents.get(node)
    while cur is not None and not isinstance(
            cur, (ast.FunctionDef, ast.AsyncFunctionDef)):
        cur = parents.get(cur)
    return cur


def _module_level_names(tree):
    names = set()
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign):
            for t in stmt.targets:
                if isinstance(t, ast.Name):
                    names.add(t.id)
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            names.add(stmt.target.id)
    return names


# ---------------------------------------------------------------- profile 解析

def _strip_comment_lines(text):
    return "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))


def _fm_value(fm, key):
    m = re.search(rf"(?m)^\s*{re.escape(key)}:\s*([^\s#]+)\s*$", fm)
    if m:
        return m.group(1).strip("\"'")
    m = re.search(rf"\b{re.escape(key)}\s*:\s*([^\s,}}]+)", fm)
    return m.group(1).strip("\"'") if m else None


def _subsystem_profile_ref(fm, subsystem):
    refs = []
    for m in re.finditer(r"(?m)^\s{2}([A-Za-z0-9_\-]+):\s*(.*)$", fm):
        name, rest = m.group(1), m.group(2)
        pm = re.search(r"profile:\s*([^\s,}]+)", rest)
        if pm:
            refs.append((name, pm.group(1).strip("\"'")))
    if subsystem:
        for name, rel in refs:
            if name == subsystem:
                return rel, False
        return None, False
    if len(refs) == 1:
        return refs[0][1], False
    return None, len(refs) > 1


def _conventions_section(body):
    m = re.search(r"(?m)^#\s*项目约定.*$", body)
    if not m:
        return ""
    rest = body[m.end():]
    nxt = re.search(r"(?m)^#\s+\S", rest)
    return rest[:nxt.start()] if nxt else rest


def _bullets(section):
    out = {}
    for line in section.splitlines():
        bm = re.match(r"^\s*[-*]\s*([^：:]+)[：:]\s*(.*)$", line)
        if bm:
            out[bm.group(1).strip()] = bm.group(2).strip()
    return out


def _find_bullet(bullets, *keys):
    for k, v in bullets.items():
        if any(kk in k for kk in keys):
            return v
    return ""


def _make_ctx():
    return {
        "profile_path": None, "test_root": None, "page_objects": None,
        "naming": "unknown", "assertion_mode": "unknown",
        "assert_prefixes": ["assert_"], "assert_calls": [],
        "po_assert_style": "unknown", "fixture_pattern": re.compile(r"_page$"),
        "title_language": None, "allure_required": False, "ambiguous": False,
    }


def load_profile(path, subsystem=None, ctx=None):
    ctx = ctx or _make_ctx()
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except OSError:
        return ctx
    ctx["profile_path"] = str(p)
    m = re.match(r"^---\s*\n(.*?)\n---\s*(\n|$)", text, re.DOTALL)
    fm = m.group(1) if m else ""
    body = text[m.end():] if m else text
    fm_clean = _strip_comment_lines(fm)

    test_root = _fm_value(fm_clean, "test_root")
    po = _fm_value(fm_clean, "page_objects")
    if not test_root and not po:
        rel, ambiguous = _subsystem_profile_ref(fm_clean, subsystem)
        ctx["ambiguous"] = ambiguous
        if rel:
            sub_path = p.resolve().parent / rel
            return load_profile(sub_path, None, ctx)

    base = p.resolve().parent.parent  # .claude/profiles/x.md → 项目根
    if test_root:
        ctx["test_root"] = (base / test_root).resolve()
    if po:
        ctx["page_objects"] = (base / po).resolve()

    bullets = _bullets(_conventions_section(body))
    naming = _find_bullet(bullets, "命名", "目录")
    if re.search(r"中文|chinese", naming):
        ctx["naming"] = "chinese"
    elif re.search(r"英文|ascii|snake", naming, re.IGNORECASE):
        ctx["naming"] = "ascii"

    assertion = _find_bullet(bullets, "断言")
    if re.search(r"assert_\w+|自定义断言|断言工具", assertion):
        ctx["assertion_mode"] = "custom"
        names = re.findall(r"assert_[A-Za-z0-9_]*", assertion)
        if names:
            ctx["assert_calls"] = sorted(set(names))
    elif re.search(r"原生\s*assert|测试层断言|只操作不断言|断言在测试层", assertion):
        ctx["assertion_mode"] = "raw_assert"
    if re.search(r"只操作不断言|PO.*无断言|不断言", assertion):
        ctx["po_assert_style"] = "no_assert"
    elif ctx["assertion_mode"] == "custom":
        ctx["po_assert_style"] = "allow"

    case_struct = _find_bullet(bullets, "用例结构")
    if "allure.title" in case_struct or "allure" in case_struct:
        ctx["allure_required"] = True
        if re.search(r"中文", case_struct):
            ctx["title_language"] = "zh"
        elif re.search(r"英文", case_struct):
            ctx["title_language"] = "en"
    return ctx


# ---------------------------------------------------------------- 文件分类/收集

def iter_py_files(roots):
    for root in roots:
        for f in sorted(Path(root).rglob("*.py")):
            if any(part in SKIP_DIRS for part in f.parts):
                continue
            yield f


def classify(path, tree, ctx):
    name = path.name
    if name == "conftest.py":
        return "test"
    if TEST_FILE_RE.match(name) or is_under(path, ctx["test_root"]):
        return "test"
    if name.endswith("_page.py") or is_under(path, ctx["page_objects"]):
        return "po"
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name.endswith("Page"):
            return "po"
    return "other"


def _fixture_defs(tree):
    names = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for dec in node.decorator_list:
            target = dec.func if isinstance(dec, ast.Call) else dec
            if isinstance(target, ast.Attribute) and target.attr == "fixture":
                name = node.name
                if isinstance(dec, ast.Call):
                    for kw in dec.keywords:
                        if kw.arg == "name" and isinstance(kw.value, ast.Constant):
                            name = str(kw.value.value)
                names.add(name)
            elif isinstance(target, ast.Name) and target.id == "fixture":
                names.add(node.name)
    return names


_CONFTEST_CACHE = {}


def _conftests_for(path, ctx):
    """该文件适用的 conftest 路径列表（同目录向上到 test_root 的父级，最多 6 层）。"""
    key = str(path.resolve().parent)
    if key in _CONFTEST_CACHE:
        return _CONFTEST_CACHE[key]
    out, cur = [], path.resolve().parent
    stop = None
    if ctx["test_root"]:
        stop = ctx["test_root"].resolve().parent
    for _ in range(6):
        c = cur / "conftest.py"
        if c.is_file():
            out.append(c)
        if stop and cur == stop:
            break
        if cur.parent == cur:
            break
        cur = cur.parent
    _CONFTEST_CACHE[key] = out
    return out


def _fixture_names(path, ctx):
    names = set()
    seen = 0
    for c in _conftests_for(path, ctx):
        seen += 1
        try:
            names |= _fixture_defs(ast.parse(c.read_text(encoding="utf-8")))
        except (OSError, SyntaxError, UnicodeDecodeError):
            continue
    return names, seen


# ---------------------------------------------------------------- 规则实现

def _emit(findings, code, path, line, severity, msg):
    findings.append({"code": code, "path": str(path), "line": int(line or 1),
                     "severity": severity, "message": msg})


def _test_functions(tree):
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                and node.name.startswith("test_"):
            yield node


def _po_methods(tree):
    for cls in ast.walk(tree):
        if not isinstance(cls, ast.ClassDef):
            continue
        for node in cls.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                yield cls, node


def _assertion_calls(ctx):
    prefixes = list(ctx["assert_prefixes"])
    explicit = set(ctx["assert_calls"])
    return prefixes, explicit


def _has_assertion(fn, ctx):
    prefixes, explicit = _assertion_calls(ctx)
    for node in ast.walk(fn):
        if isinstance(node, ast.Assert):
            return True
        if isinstance(node, ast.Call):
            name = call_name(node)
            if name in explicit:
                return True
            if any(name.startswith(p) for p in prefixes):
                return True
            if dotted(node.func) in ("pytest.raises", "pytest.warns"):
                return True
            if isinstance(node.func, ast.Name) and name in ("raises", "warns"):
                return True
    return False


def _count_assertions(fn, ctx):
    prefixes, explicit = _assertion_calls(ctx)
    n = 0
    for node in ast.walk(fn):
        if isinstance(node, ast.Assert):
            n += 1
        elif isinstance(node, ast.Call):
            name = call_name(node)
            if name in explicit or any(name.startswith(p) for p in prefixes):
                n += 1
            elif dotted(node.func) in ("pytest.raises", "pytest.warns"):
                n += 1
    return n


def _collect_time_aliases(tree):
    time_alias, sleep_alias = {"time"}, set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name == "time":
                    time_alias.add(a.asname or "time")
        elif isinstance(node, ast.ImportFrom) and node.module == "time":
            for a in node.names:
                if a.name == "sleep":
                    sleep_alias.add(a.asname or "sleep")
    return time_alias, sleep_alias


def _rule_common(tree, path, findings):
    time_alias, sleep_alias = _collect_time_aliases(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Attribute) and f.attr == "sleep" \
                    and isinstance(f.value, ast.Name) and f.value.id in time_alias:
                _emit(findings, "S010", path, node.lineno, "error",
                      "time.sleep 是猜时长——改用显式等待（wait_for/expect）")
            elif isinstance(f, ast.Name) and f.id in sleep_alias:
                _emit(findings, "S010", path, node.lineno, "error",
                      "sleep() 是猜时长——改用显式等待（wait_for/expect）")
            elif isinstance(f, ast.Attribute) and f.attr == "wait_for_timeout":
                _emit(findings, "S011", path, node.lineno, "error",
                      "page.wait_for_timeout 是猜时长——改用对目标状态的显式等待")
            elif isinstance(f, ast.Attribute) and f.attr in IMMEDIATE_APIS \
                    and any(kw.arg == "timeout" for kw in node.keywords):
                _emit(findings, "S020", path, node.lineno, "error",
                      f"{f.attr}(timeout=...) 是即时查询，不是等待——改用 wait_for/expect")

    for node in ast.walk(tree):
        if isinstance(node, ast.While):
            for sub in ast.walk(node.test):
                if isinstance(sub, ast.Call) and call_name(sub) == "count":
                    _emit(findings, "S021", path, node.lineno, "error",
                          "while 条件里用 count() 轮询——改用 expect(locator).to_have_count()")
                    break

    parents = _parent_map(tree)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assert):
            continue
        if not _compare_count_zero(node.test):
            continue
        fn = _enclosing_function(node, parents)
        if fn is None:
            continue
        if _has_wait_before(fn, node.lineno):
            continue
        _emit(findings, "S022", path, node.lineno, "warning",
              "负向 count()==0 断言前没有显式等待——先等元素消失/计数稳定再断言")


def _compare_count_zero(test):
    if not isinstance(test, ast.Compare):
        return False
    operands = [test.left] + list(test.comparators)
    has_count = any(isinstance(o, ast.Call) and call_name(o) == "count" for o in operands)
    has_zero = any(isinstance(o, ast.Constant) and o.value == 0 for o in operands)
    return has_count and has_zero


def _has_wait_before(fn, lineno):
    for node in ast.walk(fn):
        if not isinstance(node, ast.Call) or node.lineno >= lineno:
            continue
        name = call_name(node)
        if name in ("wait_for", "expect") or dotted(node.func).endswith(".expect"):
            return True
    return False


def _rule_test_layer(tree, path, ctx, findings):
    """返回断言风格未知、未硬判的测试方法数（由 main 汇总为一条 INFO）。"""
    module_names = _module_level_names(tree)
    first_test_line = min((fn.lineno for fn in _test_functions(tree)), default=10 ** 9)
    has_allure = any(
        (isinstance(n, ast.Import) and any(a.name == "allure" for a in n.names))
        or (isinstance(n, ast.ImportFrom) and (n.module or "").startswith("allure"))
        for n in ast.walk(tree))

    unknown_s001 = 0
    same_file_fixtures = _fixture_defs(tree)
    fixture_names, conftests_seen = _fixture_names(path, ctx)
    fixture_names |= same_file_fixtures
    can_check_fixtures = conftests_seen > 0 or bool(same_file_fixtures)
    module_assigns = _module_assign_lines(tree)

    for fn in _test_functions(tree):
        if not _has_assertion(fn, ctx):
            calls = [n for n in ast.walk(fn) if isinstance(n, ast.Call)]
            if not calls:
                _emit(findings, "S001", path, fn.lineno, "error",
                      "测试方法无任何断言（空用例/无验证）")
            elif ctx["assertion_mode"] == "raw_assert":
                _emit(findings, "S001", path, fn.lineno, "error",
                      "测试方法无 assert（profile 约定测试层用原生 assert）")
            elif ctx["assertion_mode"] == "custom":
                _emit(findings, "S001", path, fn.lineno, "error",
                      "测试方法未调用配置的断言方法（前缀/白名单）——确认是否漏断言")
            else:
                unknown_s001 += 1

        for node in ast.walk(fn):
            if isinstance(node, ast.Assert):
                if node.msg is None:
                    _emit(findings, "S002", path, node.lineno, "error",
                          "assert 缺失败信息——补期望值与实际值")
                elif isinstance(node.msg, ast.Constant) and str(node.msg.value).strip() == "":
                    _emit(findings, "S002", path, node.lineno, "error",
                          "assert 失败信息为空——补期望值与实际值")

        if _count_assertions(fn, ctx) > MAX_ASSERTS:
            _emit(findings, "S090", path, fn.lineno, "info",
                  f"单用例断言数 {_count_assertions(fn, ctx)} 超过 {MAX_ASSERTS}——考虑拆用例")

        should_require_allure = has_allure or ctx["allure_required"]
        if should_require_allure and not _has_allure_title(fn):
            _emit(findings, "S091", path, fn.lineno, "warning",
                  "测试方法缺 @allure.title——补业务语义标题")
        _check_title_language(fn, path, ctx, findings)

        for arg in _function_args(fn):
            if arg in BUILTIN_FIXTURES:
                continue
            if can_check_fixtures and ctx["fixture_pattern"].search(arg)                     and arg not in fixture_names:
                _emit(findings, "S070", path, fn.lineno, "warning",
                      f"fixture '{arg}' 未在 conftest/同文件注册")

        _check_parametrize(fn, path, module_names, module_assigns,
                           first_test_line, findings)

    if not can_check_fixtures:
        _emit(findings, "S072", path, 1, "info",
              "未找到 conftest/同文件 fixture——fixture 注册规则跳过")

    for cls in ast.walk(tree):
        if not isinstance(cls, ast.ClassDef):
            continue
        if not any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                   and n.name.startswith("test_") for n in cls.body):
            continue
        if not cls.name.startswith("Test"):
            _emit(findings, "S093", path, cls.lineno, "info",
                  f"含测试方法的类 '{cls.name}' 不是 Test* 命名——pytest 可能不收集")

    _check_method_cjk(tree, path, ctx, findings)
    return unknown_s001


def _function_args(fn):
    args = list(fn.args.args) + list(fn.args.kwonlyargs)
    out = [a.arg for a in args if a.arg not in ("self", "cls")]
    if fn.args.vararg:
        out.append(fn.args.vararg.arg)
    if fn.args.kwarg:
        out.append(fn.args.kwarg.arg)
    return out


def _has_allure_title(fn):
    for dec in fn.decorator_list:
        if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute) \
                and dec.func.attr == "title":
            base = dotted(dec.func.value)
            if base.endswith("allure") or base == "allure":
                return True
    return False


def _check_title_language(fn, path, ctx, findings):
    if not ctx["title_language"]:
        return
    for dec in fn.decorator_list:
        if not (isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute)
                and dec.func.attr == "title" and dec.args
                and isinstance(dec.args[0], ast.Constant)):
            continue
        title = str(dec.args[0].value)
        has_cjk = bool(CJK_RE.search(title))
        if ctx["title_language"] == "zh" and not has_cjk:
            _emit(findings, "S092", path, dec.lineno, "info",
                  "allure.title 按约定应使用中文")
        elif ctx["title_language"] == "en" and has_cjk:
            _emit(findings, "S092", path, dec.lineno, "info",
                  "allure.title 按约定应使用英文")


def _check_parametrize(fn, path, module_names, module_assigns,
                       first_test_line, findings):
    for dec in fn.decorator_list:
        if not (isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute)
                and dec.func.attr == "parametrize" and len(dec.args) >= 2):
            continue
        data = dec.args[1]
        if isinstance(data, (ast.List, ast.Tuple, ast.Dict, ast.Set, ast.Call)):
            continue
        if not isinstance(data, ast.Name):
            _emit(findings, "S094", path, dec.lineno, "info",
                  "parametrize 数据不是模块级常量——提到文件顶部，便于复用与审查")
            continue
        if data.id not in module_names:
            _emit(findings, "S094", path, dec.lineno, "info",
                  f"parametrize 数据 '{data.id}' 不是模块级常量定义")
        else:
            assign_line = module_assigns.get(data.id)
            if assign_line and assign_line > first_test_line:
                _emit(findings, "S095", path, dec.lineno, "info",
                      f"parametrize 数据 '{data.id}' 定义在测试之后——提到文件顶部")


def _module_assign_lines(tree):
    lines = {}
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign):
            for t in stmt.targets:
                if isinstance(t, ast.Name):
                    lines.setdefault(t.id, stmt.lineno)
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            lines.setdefault(stmt.target.id, stmt.lineno)
    return lines


def _check_method_cjk(tree, path, ctx, findings):
    if ctx["naming"] == "chinese":
        return
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                and CJK_RE.search(node.name):
            _emit(findings, "S063", path, node.lineno, "info",
                  f"方法名 '{node.name}' 含中文——按默认基线用英文 snake_case（存量可豁免）")


def _rule_po_layer(tree, path, ctx, findings):
    is_base = path.name.startswith("base_")

    for cls in ast.walk(tree):
        if not isinstance(cls, ast.ClassDef):
            continue
        for stmt in cls.body:
            value = None
            if isinstance(stmt, ast.Assign):
                value = stmt.value
            elif isinstance(stmt, ast.AnnAssign):
                value = stmt.value
            if value is not None and _is_locator_call(value):
                _emit(findings, "S040", path, stmt.lineno, "error",
                      "Locator 不能作类属性——类体求值时 page 还不存在，放到 __init__ 绑到实例")

    locator_attrs = set()
    for cls, fn in _po_methods(tree):
        if fn.name == "__init__":
            for node in ast.walk(fn):
                if isinstance(node, ast.Assign):
                    for t in node.targets:
                        if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) \
                                and t.value.id == "self" and _is_locator_call(node.value):
                            locator_attrs.add(t.attr)
            continue

        for node in ast.walk(fn):
            if isinstance(node, ast.Assert):
                _emit(findings, "S003", path, node.lineno, "error",
                      "PO 方法体内出现 assert——断言应留在测试层")
            elif isinstance(node, ast.Call):
                name = call_name(node)
                if name == "expect":
                    _emit(findings, "S003", path, node.lineno, "error",
                          "PO 方法体内出现 expect——断言应留在测试层")
                elif name.startswith("assert_"):
                    if ctx["po_assert_style"] == "no_assert":
                        _emit(findings, "S003", path, node.lineno, "error",
                              "PO 内调用断言方法；profile 约定 PO 只操作不断言")
                    else:
                        _emit(findings, "S003", path, node.lineno, "info",
                              "PO 内出现 assert_* 调用；项目断言风格未配置，未硬判")

        for node in ast.walk(fn):
            if isinstance(node, ast.Call) and call_name(node) in LOCATOR_ATTRS \
                    and has_string_constant_arg(node):
                sev = "warning" if is_base or cls.name.endswith("Base") else "error"
                _emit(findings, "S041", path, node.lineno, sev,
                      "方法体内散落定位符字面量——集中到 __init__ 实例属性")
            if isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) \
                            and t.value.id == "self" and _is_locator_call(node.value):
                        sev = "warning" if is_base or cls.name.endswith("Base") else "error"
                        _emit(findings, "S042", path, node.lineno, sev,
                              "方法体内绑定定位符——集中到 __init__")
            if isinstance(node, ast.Return) and node.value is not None:
                if is_locator_expr_outer(node.value) \
                        or (isinstance(node.value, ast.Attribute)
                            and isinstance(node.value.value, ast.Name)
                            and node.value.value.id == "self"
                            and node.value.attr in locator_attrs):
                    _emit(findings, "S050", path, node.lineno, "warning",
                          "PO 返回 Locator/元素对象——改为返回可断言的数据")
        if isinstance(fn.returns, ast.Name) and fn.returns.id in (
                "Locator", "WebElement", "MobileElement"):
            _emit(findings, "S050", path, fn.lineno, "warning",
                  f"返回注解为 {fn.returns.id}——改为返回可断言的数据")

        if not fn.name.startswith("_") and fn.name != "__init__":
            doc = ast.get_docstring(fn) or ""
            if not doc:
                _emit(findings, "S030", path, fn.lineno, "warning",
                      f"公开方法 '{fn.name}' 缺 docstring")
            else:
                if _function_args(fn) and not re.search(r"Args|参数", doc):
                    _emit(findings, "S031", path, fn.lineno, "info",
                          "docstring 有参数但缺 Args/参数 说明")
                if _returns_value(fn) and not re.search(r"Returns|返回", doc):
                    _emit(findings, "S032", path, fn.lineno, "info",
                          "docstring 有返回值但缺 Returns/返回 说明")

        if NAV_PREFIX_RE.match(fn.name) and not _returns_value(fn):
            _emit(findings, "S100", path, fn.lineno, "info",
                  f"导航类方法 '{fn.name}' 未返回目标 PO——可返回下一个页面对象")


def _returns_value(fn):
    for node in ast.walk(fn):
        if isinstance(node, ast.Return) and node.value is not None:
            if not (isinstance(node.value, ast.Constant) and node.value.value is None):
                return True
    return False


def _rule_naming(path, tree, ctx, findings):
    name = path.name
    if path.name == "conftest.py":
        return
    in_test_root = is_under(path, ctx["test_root"])
    in_po_root = is_under(path, ctx["page_objects"])
    naming_known = ctx["naming"] in ("ascii", "chinese")
    if in_test_root and not TEST_FILE_RE.match(name) and ctx["naming"] != "chinese":
        _emit(findings, "S060", path, 1,
              "warning" if ctx["naming"] == "ascii" else "info",
              "测试文件应以 test_*.py 命名（info：命名约定未知）")
    if in_po_root and not name.endswith("_page.py") and not name.startswith("base_") \
            and any(isinstance(n, ast.ClassDef) and n.name.endswith("Page")
                    for n in ast.walk(tree)):
        _emit(findings, "S061", path, 1,
              "warning" if ctx["naming"] == "ascii" else "info",
              "PO 文件应以 <页面>_page.py 命名（info：命名约定未知）")
    if not in_test_root and not in_po_root and (ctx["test_root"] or ctx["page_objects"]) \
            and ctx["naming"] != "chinese":
        _emit(findings, "S064", path, 1, "info",
              "文件不在 profile.paths 的测试/PO 目录下——确认归属")


def _rule_po_fixture(path, ctx, findings):
    if not path.name.endswith("_page.py"):
        return
    conftests = _conftests_for(path, ctx)
    if not conftests:
        return
    expected = path.stem
    names = set()
    for c in conftests:
        try:
            names |= _fixture_defs(ast.parse(c.read_text(encoding="utf-8")))
        except (OSError, SyntaxError, UnicodeDecodeError):
            continue
    if expected not in names:
        _emit(findings, "S071", path, 1, "info",
              f"PO '{path.stem}' 在 conftest 中没有对应 fixture '{expected}'")


def _rule_unused_imports(tree, path, findings):
    if path.name == "__init__.py":
        return
    if any(isinstance(n, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "__all__" for t in n.targets)
            for n in tree.body):
        return
    bound = {}  # name -> lineno
    star = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name == "*":
                    star = True
                    continue
                bound[a.asname or a.name.split(".")[0]] = node.lineno
        elif isinstance(node, ast.ImportFrom):
            for a in node.names:
                if a.name == "*":
                    star = True
                    continue
                bound[a.asname or a.name] = node.lineno
    if star:
        return
    used = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            used.add(node.id)
        elif isinstance(node, ast.Attribute):
            base = node
            while isinstance(base, ast.Attribute):
                base = base.value
            if isinstance(base, ast.Name):
                used.add(base.id)
    lines = path.read_text(encoding="utf-8").splitlines()
    for name, lineno in sorted(bound.items()):
        if name in used:
            continue
        src = lines[lineno - 1] if 0 <= lineno - 1 < len(lines) else ""
        if "noqa" in src or "tw-style-exempt" in src:
            continue
        _emit(findings, "S080", path, lineno, "info",
              f"未使用的 import '{name}'——删除（仅本次改动文件）")


# ---------------------------------------------------------------- 主流程

MAX_ASSERTS = 3


def _dedupe(findings):
    seen, out = set(), []
    for f in findings:
        key = (f["code"], f["path"], f["line"])
        if key in seen:
            continue
        seen.add(key)
        out.append(f)
    return out


def scan_file(path, ctx, findings, files_mode, cache):
    cache[str(path)] = []
    try:
        src = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        _emit(findings, "S099", path, 1, "warning",
              f"文件读取失败，未扫描：{e}")
        return 0
    try:
        cache[str(path)] = src.splitlines()
        tree = ast.parse(src, filename=str(path))
    except SyntaxError as e:
        _emit(findings, "S099", path, e.lineno or 1, "warning",
              f"解析失败，未扫描：{e.msg}（项目若用 Python 3.12+ 语法而校验器解释器更旧，"
              f"属工具侧限制；当前 {sys.version_info.major}.{sys.version_info.minor}）")
        return 0

    layer = classify(path, tree, ctx)
    if layer == "other":
        return 0
    _rule_common(tree, path, findings)
    unknown_s001 = 0
    if layer == "test":
        unknown_s001 = _rule_test_layer(tree, path, ctx, findings)
    elif layer == "po":
        _rule_po_layer(tree, path, ctx, findings)
        _rule_po_fixture(path, ctx, findings)
    _rule_naming(path, tree, ctx, findings)
    if files_mode:
        _rule_unused_imports(tree, path, findings)
    return unknown_s001


def apply_exemptions(findings, file_cache):
    reportable, exempted, invalid = [], [], 0
    for f in findings:
        path = f["path"]
        lines = file_cache.get(str(path), [])
        hit = None
        for idx in (f["line"] - 1, f["line"] - 2):
            if 0 <= idx < len(lines):
                m = EXEMPT_RE.search(lines[idx])
                if m:
                    codes = [c.strip() for c in m.group(1).split(",")] if m.group(1) else None
                    reason = m.group(2).strip()
                    if codes and f["code"] not in codes:
                        continue
                    hit = (reason, idx)
                    break
        if hit is None:
            reportable.append(f)
            continue
        reason, _ = hit
        if len(reason) < 2:
            invalid += 1
            f["message"] += "（豁免标记缺原因，无效）"
            reportable.append(f)
        else:
            f["exempted"] = True
            f["exempt_reason"] = reason
            exempted.append(f)
    return reportable, exempted, invalid


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="测试代码规范扫描（TW L0）")
    parser.add_argument("--files", nargs="+", help="显式文件列表")
    parser.add_argument("--root", action="append", default=[], help="递归扫描目录（可多次）")
    parser.add_argument("--profile", help="project_profile.md 或 profiles/<sub>.md")
    parser.add_argument("--subsystem", help="多子系统仓库的子系统名")
    parser.add_argument("--strict", action="store_true", help="warning 也视为失败")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    parser.add_argument("--assert-prefix", action="append", default=None,
                        help="自定义断言方法前缀（默认 assert_）")
    parser.add_argument("--assert-call", action="append", default=None,
                        help="自定义断言方法名（精确匹配）")
    parser.add_argument("--max-asserts", type=int, default=3, help="单用例断言数提示阈值")
    args = parser.parse_args()

    global MAX_ASSERTS
    MAX_ASSERTS = args.max_asserts

    ctx = _make_ctx()
    if args.assert_prefix:
        ctx["assert_prefixes"] = args.assert_prefix
    if args.assert_call:
        ctx["assert_calls"] = args.assert_call
    if args.profile:
        p = Path(args.profile)
        if not p.is_file():
            print(f"[ERROR] profile 不存在: {args.profile}", file=sys.stderr)
            return 2
        ctx = load_profile(p, args.subsystem, ctx)
        if args.assert_prefix:
            ctx["assert_prefixes"] = args.assert_prefix
        if args.assert_call:
            ctx["assert_calls"] = args.assert_call

    targets, files_mode = [], bool(args.files)
    if args.files:
        for f in args.files:
            p = Path(f)
            if not p.is_file():
                print(f"[ERROR] 文件不存在: {f}", file=sys.stderr)
                return 2
            if p.suffix != ".py":
                print(f"[ERROR] 仅支持 Python .py 文件，未扫描 {f}", file=sys.stderr)
                return 2
            targets.append(p)
    for r in args.root:
        p = Path(r)
        if not p.is_dir():
            print(f"[ERROR] 目录不存在: {r}", file=sys.stderr)
            return 2
        targets.extend(iter_py_files([p]))
    if not targets and args.root:
        print("[ERROR] 指定目录中没有可扫描的 Python 文件", file=sys.stderr)
        return 2
    if not targets:
        print("[ERROR] 需要 --files 或 --root 至少其一", file=sys.stderr)
        return 2

    seen, files = set(), []
    for p in targets:
        rp = p.resolve()
        if rp not in seen:
            seen.add(rp)
            files.append(p)

    findings, unknown_total, cache = [], 0, {}
    for path in files:
        unknown_total += scan_file(path, ctx, findings, files_mode, cache)
    if unknown_total:
        _emit(findings, "S001", files[0], 1, "info",
              f"共 {unknown_total} 个测试方法未发现 assert；项目断言风格未配置，"
              "无法确认是否使用自定义断言（补 profile「断言风格」或 --assert-call 后硬判）")
    findings = _dedupe(findings)

    reportable, exempted, invalid = apply_exemptions(findings, cache)

    def sev_count(sev):
        return sum(1 for f in reportable if f["severity"] == sev)

    errors, warnings, infos = sev_count("error"), sev_count("warning"), sev_count("info")
    exit_code = 1 if errors or (args.strict and warnings) else 0

    if args.format == "json":
        payload = {
            "tool": "check_test_style", "version": VERSION,
            "scanned": {"total": len(files)},
            "profile": {
                "path": ctx["profile_path"],
                "conventions": {
                    "naming": ctx["naming"],
                    "assertion_mode": ctx["assertion_mode"],
                    "assert_prefixes": ctx["assert_prefixes"],
                    "assert_calls": ctx["assert_calls"],
                },
                "ambiguous": ctx["ambiguous"],
            },
            "findings": [],
            "summary": {"error": errors, "warning": warnings, "info": infos,
                        "exempted": len(exempted),
                        "invalid_exemptions": invalid},
            "exit": exit_code,
        }
        normalized = [dict(f, exempted=bool(f.get("exempted")),
                           exempt_reason=f.get("exempt_reason"))
                      for f in findings]
        payload["findings"] = sorted(
            normalized, key=lambda f: (f["path"], f["line"], f["code"]))
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return exit_code

    print("===== 测试代码规范扫描（check_test_style）=====")
    print(f"扫描：{len(files)} 个文件"
          + (f"（profile：{Path(ctx['profile_path']).name}；命名={ctx['naming']} / "
             f"断言={ctx['assertion_mode']}）" if ctx["profile_path"] else "（未提供 profile）"))
    for f in sorted(reportable, key=lambda x: (x["path"], x["line"], x["code"])):
        print(f"{SEVERITY_MARK[f['severity']]} [{f['code']}] {f['path']}:{f['line']} {f['message']}")
    for f in sorted(exempted, key=lambda x: (x["path"], x["line"], x["code"])):
        print(f"ℹ [INFO] {f['path']}:{f['line']} 已豁免 {f['code']}"
              f"（# tw-style-exempt: {f['exempt_reason']}）——报告须留痕")
    print("----- 汇总 -----")
    print(f"error {errors} / warning {warnings} / info {infos} / 已豁免 {len(exempted)}"
          + (f"（其中 {invalid} 处豁免标记无效）" if invalid else ""))
    if errors:
        print(f"结果：FAIL（{errors} error）")
    elif args.strict and warnings:
        print(f"结果：FAIL --strict（{warnings} warning）")
    else:
        print("结果：PASS")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
