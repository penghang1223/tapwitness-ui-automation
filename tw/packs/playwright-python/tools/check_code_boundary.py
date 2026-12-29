# -*- coding: utf-8 -*-
"""PO 边界机械校验（playwright-python 域包工具）

**它拦什么**：用例层穿透 Page Object——测试方法体里出现页面句柄、定位符、内联 JS、
裸等待。这类代码"能跑通"，所以阶段 4/5 的功能性审查抓不到它，但它的代价是
改一处 UI 要改 N 个用例，且 JS 取值绕过 Playwright 的等待与可见性语义（假绿来源）。
原则见 `../references/page_object_guide.md` §4，判级见录制工作流
`../workflows/record-driven/references/code_review_checklist.md` ①（1.11/1.12/1.13）。

跑法：
    # 阶段 4b/3c 收尾自检：只扫本次新增/修改的文件（存量不追责）
    python -I <plugin>/tw/packs/playwright-python/tools/check_code_boundary.py \
        --files <测试文件...> <PO 文件...>

    # 全量体检（存量项目会报历史欠账，逐条治理或显式豁免）
    python -I ... --root <profile.paths.test_root> [--strict]

退出码：0 = 无 error（warning 仅在 --strict 下失败）；1 = 有 error；2 = 用法/IO 错误。

规则码：
    B1 测试层直接持有页面句柄（`page` / `po.page` / `self.page`）        —— error
    B2 测试层调用页面 API（`.locator(` / `.evaluate(` / `.wait_for_timeout(` …）—— error
    W1 PO 内 `evaluate`（JS）缺就近注释理由                                —— warning
    W2 PO 对外暴露 page（`self.page = page`，应为 `self._page`）           —— warning
    W3 文件无法解析 / 读取失败（该文件**未校验**）                         —— warning

只有 B1/B2 是 error（退出码 1）；W1/W2/W3 在 `--strict` 下才失败。

**W2 为什么不是 error**：实测某存量项目的 `base_page.py` 就写着 `self.page = page`，
全项目约 3700 处 `self.page` 调用——判 error 会让本工具在存量项目上**常红**，
而常红的工具会被无视。真正的穿透发生在**测试层**，那由 B1/B2 判 error 拦住；
W2 只负责把"结构性口子"摆到台面上：**新增 PO 自己写 `self.page = page` → 审核清单 1.12
判阻塞**（新开的口子不是继承来的），继承自存量基类的 → 记进 profile 项目约定即可。

**W3 为什么不是 error**：实测某项目 2 个文件在本机 Python 3.11 下解析失败，而它们是
合法的 Python 3.12 代码（PEP 701：f-string 内嵌同类引号）——**校验器解释器比项目旧**
属工具侧限制，不该阻塞阶段推进；真语法错误 pytest 自己会报（阶段 5 执行即拦住）。

**豁免**：确有原生 API 做不到的场景（如 ag-grid 虚拟滚动），在违规行**或其上一行**写
`# tw-boundary-exempt: <原因>`——原因必须非空，否则豁免无效仍计错。豁免项以 `ℹ [INFO]`
留痕输出，审核报告里要能看到它（不是静默放过）。
"""

import argparse
import ast
import re
import sys
from pathlib import Path

# 测试层禁止出现的页面 API（Playwright Locator/Page 的方法名）。
# 刻意不含 type/count/press/focus/blur 这类过于通用、易与业务方法重名的词——
# 有误报就加豁免标记，别把判据放宽到抓不住真问题。
BANNED_CALLS = {
    "locator", "frame_locator", "evaluate", "wait_for_timeout", "wait_for_selector",
    "wait_for_load_state", "query_selector", "query_selector_all",
    "get_by_role", "get_by_text", "get_by_placeholder", "get_by_label",
    "get_by_alt_text", "get_by_title", "get_by_test_id",
    "goto", "click", "dblclick", "fill", "check", "uncheck", "select_option",
    "set_input_files", "hover", "drag_to", "scroll_into_view_if_needed",
    "inner_text", "inner_html", "text_content", "input_value", "get_attribute",
    "all_inner_texts", "all_text_contents", "is_visible", "is_hidden", "is_enabled",
    "is_checked", "screenshot", "dispatch_event", "select_text", "press_sequentially",
}

TEST_FILE_RE = re.compile(r"(^test_.*\.py$|.*_test\.py$|^conftest\.py$)")
EXEMPT_RE = re.compile(r"#\s*tw-boundary-exempt:\s*(.*)$")
COMMENT_RE = re.compile(r"#\s*(.*)$")
SKIP_DIRS = {"__pycache__", ".git", ".venv", "venv", "env", "node_modules",
             ".pytest_cache", ".mypy_cache", "site-packages", "allure-results",
             "allure-report", ".claude"}

# 只有测试层穿透（B1/B2）才是 error：常红的工具会被无视，所以 W1/W2/W3 一律 warning，
# 需要全量治理时用 --strict 升级（见文件头 docstring 的两条判级理由）。
ERROR_CODES = ("B1", "B2")


def is_test_file(path):
    return bool(TEST_FILE_RE.match(path.name))


def iter_py_files(roots):
    for root in roots:
        for f in sorted(root.rglob("*.py")):
            if any(part in SKIP_DIRS for part in f.parts):
                continue
            yield f


def exemption(lines, lineno):
    """返回 (是否豁免, 原因文本, 标记是否无效)。查本行与上一行。"""
    for idx in (lineno - 1, lineno - 2):
        if 0 <= idx < len(lines):
            m = EXEMPT_RE.search(lines[idx])
            if m:
                reason = m.group(1).strip()
                if len(reason) >= 2:
                    return True, reason, False
                return False, "", True
    return False, "", False


def has_nearby_comment(lines, lineno):
    """本行或上一行有实质注释（>= 4 字符）→ 视为已注明理由。"""
    for idx in (lineno - 1, lineno - 2):
        if 0 <= idx < len(lines):
            m = COMMENT_RE.search(lines[idx])
            if m and len(m.group(1).strip()) >= 4:
                return True
    return False


def expr_text(node, source):
    seg = ast.get_source_segment(source, node)
    return (seg or "<expr>").strip().splitlines()[0][:80]


def scan_test_function(fn, path, lines, source, findings):
    """B1/B2：测试方法体内不得出现页面句柄与页面 API。"""
    b1_lines, b2_lines = {}, {}
    for node in ast.walk(fn):
        if isinstance(node, ast.Attribute) and node.attr == "page":
            b1_lines.setdefault(node.lineno, expr_text(node, source))
        elif isinstance(node, ast.Name) and node.id == "page":
            b1_lines.setdefault(node.lineno, "page（fixture 直接用例层）")
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
              and node.func.attr in BANNED_CALLS):
            b2_lines.setdefault(node.lineno, []).append(node.func.attr)
    for lineno, expr in sorted(b1_lines.items()):
        findings.append(("B1", path, lineno,
                         f"测试层直接持有页面句柄：{expr}——页面操作/取值应封装为 PO 方法"))
    for lineno, attrs in sorted(b2_lines.items()):
        if lineno in b1_lines:
            continue  # 同一行已报 B1（句柄本身就是根因），不重复计错
        names = " / ".join(f".{a}()" for a in dict.fromkeys(attrs))
        findings.append(("B2", path, lineno,
                         f"测试层调用页面 API：{names}——应封装为 PO 方法"))


def scan_po_file(tree, path, lines, source, findings):
    """W2：PO 把页面句柄作为公开属性（结构性口子）；W1：PO 内 JS 必须就近注明理由。"""
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if (isinstance(target, ast.Attribute) and target.attr == "page"
                        and isinstance(target.value, ast.Name) and target.value.id == "self"):
                    findings.append(("W2", path, node.lineno,
                                     "PO 对外暴露 page（self.page = ...）——新写 PO 请用 self._page；"
                                     "继承自存量基类的记进 profile 项目约定（清单 1.12）"))
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
              and node.func.attr == "evaluate"):
            if not has_nearby_comment(lines, node.lineno):
                findings.append(("W1", path, node.lineno,
                                 "PO 内使用 evaluate（JS）但缺就近注释——注明「为什么原生 API 不够」"
                                 "（清单 1.13）"))


def scan_file(path, findings, cache):
    cache[path] = []
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        findings.append(("W3", path, 1,
                         f"文件读取失败，该文件未校验边界：{e}"
                         "（编码/IO 问题，非代码缺陷；请人工确认文件可读）"))
        return
    lines = cache[path] = source.splitlines()
    try:
        tree = ast.parse(source, filename=str(path))
    except SyntaxError as e:
        findings.append(("W3", path, e.lineno or 1,
                         f"解析失败，该文件未校验边界：{e.msg}——常见原因是项目用 Python 3.12+ "
                         "语法（PEP 701：f-string 内嵌同类引号）而校验器跑在更旧解释器上"
                         f"（当前 {sys.version_info.major}.{sys.version_info.minor}）；"
                         "真语法错误由阶段 5 执行 pytest 拦，不由本工具兜"))
        return
    test_side = is_test_file(path)
    for node in ast.walk(tree):
        if (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name.startswith("test_")):
            scan_test_function(node, path, lines, source, findings)
    if not test_side:
        scan_po_file(tree, path, lines, source, findings)


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(
        description="PO 边界机械校验：用例层不得穿透 Page Object")
    parser.add_argument("--files", nargs="+", help="显式文件列表（阶段收尾自检用）")
    parser.add_argument("--root", action="append", default=[],
                        help="递归扫描目录（可多次；全量体检用）")
    parser.add_argument("--strict", action="store_true", help="warning 也视为失败")
    args = parser.parse_args()

    targets = []
    if args.files:
        for f in args.files:
            p = Path(f)
            if not p.is_file():
                print(f"[ERROR] 文件不存在: {f}")
                return 2
            if p.suffix != ".py":
                print(f"[ERROR] 仅支持 Python .py 文件，未扫描 {f}")
                return 2
            targets.append(p)
    for r in args.root:
        p = Path(r)
        if not p.is_dir():
            print(f"[ERROR] 目录不存在: {r}")
            return 2
        targets.extend(iter_py_files([p]))
    if not targets and args.root:
        print("[ERROR] 指定目录中没有可扫描的 Python 文件")
        return 2
    if not targets:
        print("[ERROR] 需要 --files 或 --root 至少其一")
        return 2

    # 去重（--files 与 --root 可能重叠），保持顺序
    seen, files = set(), []
    for p in targets:
        rp = p.resolve()
        if rp not in seen:
            seen.add(rp)
            files.append(p)

    findings, cache = [], {}
    for path in files:
        scan_file(path, findings, cache)

    # 豁免处理：违规行或其上一行有 `# tw-boundary-exempt: <原因>`
    reportable, exempted, invalid = [], [], []
    for code, path, lineno, detail in findings:
        ok, reason, bad_marker = exemption(cache[path], lineno)
        if ok:
            exempted.append((path, lineno, code, reason))
        else:
            if bad_marker:
                detail += "（豁免标记缺原因，无效）"
                invalid.append((path, lineno))
            reportable.append((code, path, lineno, detail))

    n_test = sum(1 for p in files if is_test_file(p))
    print("===== PO 边界校验（check_code_boundary）=====")
    print(f"扫描：{len(files)} 个文件（测试层 {n_test} / PO 层 {len(files) - n_test}）")

    marks = {"B1": "✗", "B2": "✗", "W1": "⚠", "W2": "⚠", "W3": "⚠"}
    order = {c: i for i, c in enumerate(("B1", "B2", "W1", "W2", "W3"))}
    for code, path, lineno, detail in sorted(
            reportable, key=lambda x: (str(x[1]), x[2], order.get(x[0], 9))):
        print(f"{marks[code]} [{code}] {path}:{lineno} {detail}")
    for path, lineno, code, reason in sorted(exempted, key=lambda x: (str(x[0]), x[1])):
        print(f"ℹ [INFO] {path}:{lineno} 已豁免 {code}（# tw-boundary-exempt: {reason}）"
              "——审核报告须留痕")

    errors = [f for f in reportable if f[0] in ERROR_CODES]
    warns = [f for f in reportable if f[0] not in ERROR_CODES]
    print("----- 汇总 -----")
    print(f"error {len(errors)} / warning {len(warns)} / 已豁免 {len(exempted)}"
          + (f"（其中 {len(invalid)} 处豁免标记无效）" if invalid else ""))
    if errors:
        print(f"结果：FAIL（{len(errors)} error）——测试层穿透 PO，修完再进下一阶段")
        return 1
    if warns and args.strict:
        print(f"结果：FAIL --strict（{len(warns)} warning）")
        return 1
    print("结果：PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
