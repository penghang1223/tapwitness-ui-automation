# -*- coding: utf-8 -*-
"""check_code_boundary.py 的 fixture 自测（可执行不变量）

跑法：
    python -I tw/packs/playwright-python/tools/check_code_boundary_selftest.py

设计：在临时目录里生成一组"已知违规/已知干净"的 Playwright 项目文件，
用 subprocess 跑真实扫描器，断言退出码与逐条 finding（文件:行:规则码）。
不 mock——扫的是真文件，判的是真输出。

规则码约定（与扫描器输出一致）：
    B1 测试层直接持有页面句柄（page / po.page）                —— error
    B2 测试层调用页面 API（.locator( / .evaluate( / .wait_for_timeout( ...）—— error
    W1 PO 内 evaluate（JS）缺就近注释理由                      —— warning（--strict 才失败）
    W2 PO 对外暴露 page（self.page = ... 应为 self._page）      —— warning（--strict 才失败）
    W3 文件无法解析 / 读取失败（该文件未校验）                  —— warning（--strict 才失败）

W2 为什么不是 error：实测某存量项目 `base_page.py` 就是 `self.page = page`，全项目
约 3700 处 `self.page` 调用——判 error 会让工具在存量项目上常红，常红的工具会被无视。
真正的穿透发生在**测试层**，那由 B1/B2 判 error 拦住；W2 只负责把"结构性口子"暴露出来
（新增 PO 自己开这个口子 → 审核清单 1.12 判阻塞，工具给线索、人判级）。

W3 为什么不是 error：实测某项目 2 个文件在本机 Python 3.11 下解析失败，而它们是合法的
Python 3.12 代码（PEP 701：f-string 内嵌同类引号）——**校验器解释器比项目旧**属工具侧
限制，不该阻塞阶段推进；真语法错误 pytest 自己会报（阶段 5 执行就拦住），不需要本工具兜。
"""

import subprocess
import sys
import tempfile
from pathlib import Path

SCANNER = Path(__file__).resolve().parent / "check_code_boundary.py"

# ---- fixture 源码（行数即断言依据，勿随意增删空行）----

VIOLATING_TEST = '''import allure
import pytest


class TestProdMonitorSetting:
    @allure.title("生产监控--设置查询天数")
    def test_set_query_days(self, prod_monitor_page):
        po = prod_monitor_page
        po.open_setting_dialog()
        item = po.page.locator(".el-dialog__wrapper:visible .el-form-item").first
        item.locator(".el-select").first.click()
        po.page.wait_for_timeout(1200)
        options = po.page.locator(".el-select-dropdown__item:visible").all_inner_texts()
        po.page.evaluate("() => { document.querySelectorAll('.el-select')[0].click(); }")
        assert "30" in options

    def test_clean_case(self, prod_monitor_page):
        prod_monitor_page.open_setting_dialog()
        options = prod_monitor_page.get_query_days_options()
        assert "30" in options
'''
# 期望：line 10 B1 / line 11 B2 / line 12 B1 / line 13 B1 / line 14 B1
VIOLATING_TEST_EXPECT = [("test_prod_monitor.py", 10, "B1"),
                         ("test_prod_monitor.py", 11, "B2"),
                         ("test_prod_monitor.py", 12, "B1"),
                         ("test_prod_monitor.py", 13, "B1"),
                         ("test_prod_monitor.py", 14, "B1")]

EXPOSING_PO = '''from base_page import BasePage


class ProdMonitorPage(BasePage):
    def __init__(self, page):
        super().__init__(page)
        self.page = page
        self.setting_trigger = page.get_by_role("button", name="设置")

    def open_setting_dialog(self):
        """打开设置对话框。Returns: None"""
        self.setting_trigger.click()

    def force_close_dropdown(self):
        """强制关闭下拉。Returns: None"""
        # 原生 click 被遮挡层截获，只能 JS 触发（清单 1.13：注明原因）
        self.page.locator("[id^='dropdown-menu-']").first.evaluate("el => el.click()")

    def get_query_days_options(self):
        """取查询天数下拉选项。Returns: list[str]"""
        return self.page.locator(".el-select-dropdown__item:visible").all_inner_texts()

    def highlight_row(self, index):
        """高亮指定行。Returns: None"""
        self.page.locator(".el-table__row").nth(index).evaluate("el => el.scrollIntoView()")
'''
# 期望：line 7 W2（暴露 page，warning）；line 25 W1（evaluate 无就近注释，warning）；
# line 17 的 evaluate 有注释 → 不报。两条都是 warning → 非 strict 不阻断
EXPOSING_PO_EXPECT = [("prod_monitor_page.py", 7, "W2"),
                      ("prod_monitor_page.py", 25, "W1")]

CLEAN_PO = '''from base_page import BasePage


class CleanPage(BasePage):
    def __init__(self, page):
        super().__init__(page)
        self._page = page
        self.submit_btn = page.get_by_role("button", name="提交运单")

    def submit(self):
        """提交运单。Returns: None"""
        self.submit_btn.click()

    def get_result_text(self):
        """取提交结果提示。Returns: str"""
        return self._page.locator(".el-message").inner_text()
'''

CLEAN_TEST = '''import allure


class TestClean:
    @allure.title("运单--提交")
    def test_ok(self, clean_page):
        clean_page.submit()
        assert clean_page.get_result_text() == "已提交"
'''

EXEMPT_TEST = '''import pytest


class TestGrid:
    def test_scroll_virtual_grid(self, cargo_page):
        # tw-boundary-exempt: ag-grid 虚拟滚动无原生 API，见坑点 2026-10-12
        cargo_page.page.evaluate("() => window.scrollTo(0, 99999)")

    def test_bad_exempt(self, cargo_page):
        # tw-boundary-exempt:
        cargo_page.page.evaluate("() => window.scrollTo(0, 0)")
'''
# 期望：line 7 有效豁免 → INFO 不计错；line 11 豁免缺原因 → B1 计错
EXEMPT_EXPECT = [("test_exempt.py", 11, "B1")]

JS_ONLY_PO = '''class JsOnlyPage:
    def __init__(self, page):
        self._page = page

    def scroll_to_row(self, index):
        """滚动到指定行。Returns: None"""
        self._page.locator(".el-table__row").nth(index).evaluate("el => el.scrollIntoView()")
'''

CONFTEST = '''import pytest

from pages.prod_monitor_page import ProdMonitorPage


@pytest.fixture
def prod_monitor_page(page):
    return ProdMonitorPage(page)
'''

BROKEN = '''def test_broken(:
    pass
'''


def run(args, cwd=None):
    """跑扫描器，返回 (exit_code, stdout, findings)。

    findings = [(文件名, 行号, 规则码)]，从输出行 `✗/⚠/ℹ [CODE] path:line ...` 解析。
    """
    proc = subprocess.run([sys.executable, "-I", str(SCANNER)] + args,
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", cwd=cwd)
    out = (proc.stdout or "") + (proc.stderr or "")
    found = []
    for line in out.splitlines():
        for mark in ("✗", "⚠", "ℹ"):
            if mark in line and "[" in line:
                try:
                    code = line.split("[", 1)[1].split("]", 1)[0]
                    loc = line.split("]", 1)[1].strip().split(" ", 1)[0]
                    path, _, lineno = loc.rpartition(":")
                    found.append((Path(path).name or path, int(lineno), code))
                except (IndexError, ValueError):
                    pass
                break
    return proc.returncode, out, found


FAILURES = []


def check(name, cond, detail=""):
    if cond:
        print(f"  ✓ {name}")
    else:
        print(f"  ✗ {name}  {detail}")
        FAILURES.append(name)


def expect_findings(name, got, expected):
    """逐条对账（顺序无关），并确认没有多余 finding。"""
    missing = [e for e in expected if e not in got]
    extra = [g for g in got if g not in expected and g[2] != "INFO"]
    check(name, not missing and not extra,
          f"missing={missing} extra={extra} got={got}")


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    if not SCANNER.exists():
        print(f"✗ 扫描器不存在: {SCANNER}")
        return 1

    root = Path(tempfile.mkdtemp(prefix="tw_boundary_selftest_"))
    (root / "test_case").mkdir()
    (root / "pages").mkdir()
    files = {
        "test_case/test_prod_monitor.py": VIOLATING_TEST,
        "test_case/test_exempt.py": EXEMPT_TEST,
        "test_case/test_clean.py": CLEAN_TEST,
        "test_case/conftest.py": CONFTEST,
        "test_case/test_broken.py": BROKEN,
        "pages/prod_monitor_page.py": EXPOSING_PO,
        "pages/clean_page.py": CLEAN_PO,
        "pages/js_only_page.py": JS_ONLY_PO,
    }
    for rel, text in files.items():
        (root / rel).write_text(text, encoding="utf-8")

    print("S1 用例层穿透（crmp 生产监控形态）")
    code, out, got = run(["--files", str(root / "test_case/test_prod_monitor.py")])
    check("S1 退出码 1", code == 1, f"got {code}\n{out}")
    expect_findings("S1 逐条命中 B1×4 + B2×1", got, VIOLATING_TEST_EXPECT)

    print("S2 PO 暴露 page + JS 缺注释（均 warning 级）")
    code, out, got = run(["--files", str(root / "pages/prod_monitor_page.py")])
    check("S2 非 strict 退出码 0（warning 不阻断存量项目）", code == 0, f"got {code}\n{out}")
    expect_findings("S2 命中 W2 + W1（有注释的 evaluate 不报）", got, EXPOSING_PO_EXPECT)
    code_strict2, _, _ = run(["--files", str(root / "pages/prod_monitor_page.py"), "--strict"])
    check("S2 strict 退出码 1", code_strict2 == 1, f"got {code_strict2}")

    print("S3 干净代码零违规")
    code, out, got = run(["--files", str(root / "pages/clean_page.py"),
                          str(root / "test_case/test_clean.py")])
    check("S3 退出码 0", code == 0, f"got {code}\n{out}")
    check("S3 无 finding",
          not [g for g in got if g[2] in ("B1", "B2", "W1", "W2", "W3")],
          f"got {got}")

    print("S4 豁免标记（有效 / 缺原因）")
    code, out, got = run(["--files", str(root / "test_case/test_exempt.py")])
    errs = [g for g in got if g[2].startswith("B")]
    check("S4 退出码 1（缺原因的豁免仍计错）", code == 1, f"got {code}\n{out}")
    expect_findings("S4 只有 line 11 计错，line 7 被豁免", errs, EXEMPT_EXPECT)
    check("S4 输出含豁免留痕", "tw-boundary-exempt" in out or "豁免" in out, out[-300:])

    print("S5 --strict 把 W1 升级为失败")
    code_plain, _, _ = run(["--files", str(root / "pages/js_only_page.py")])
    code_strict, _, _ = run(["--files", str(root / "pages/js_only_page.py"), "--strict"])
    check("S5 非 strict 退出码 0", code_plain == 0, f"got {code_plain}")
    check("S5 strict 退出码 1", code_strict == 1, f"got {code_strict}")

    print("S6 --root 全量扫描 + conftest 不误报")
    code, out, got = run(["--root", str(root / "test_case")])
    check("S6 退出码 1", code == 1, f"got {code}")
    check("S6 conftest.py 零 finding",
          not [g for g in got if g[0] == "conftest.py"], f"got {got}")
    check("S6 解析失败文件报 W3（warning，不是 error）",
          ("test_broken.py", 1, "W3") in got, f"got {got}")

    print("S7 缺参数 / 文件不存在 → 用法错误 2")
    code, _, _ = run([])
    check("S7 无参数退出码 2", code == 2, f"got {code}")
    code, _, _ = run(["--files", str(root / "nope.py")])
    check("S7 文件不存在退出码 2", code == 2, f"got {code}")

    print("S8 解析失败不阻断（工具侧限制 ≠ 代码缺陷）")
    code, out, got = run(["--files", str(root / "test_case/test_broken.py")])
    check("S8 非 strict 退出码 0", code == 0, f"got {code}\n{out}")
    check("S8 报 W3 且提示解释器版本差异",
          ("test_broken.py", 1, "W3") in got and ("3.12" in out or "解释器" in out),
          f"got {got}\n{out[-400:]}")
    code_strict8, _, _ = run(["--files", str(root / "test_case/test_broken.py"), "--strict"])
    check("S8 strict 退出码 1", code_strict8 == 1, f"got {code_strict8}")

    print()
    if FAILURES:
        print(f"结果：FAIL（{len(FAILURES)} 项）: {FAILURES}")
        return 1
    print("结果：PASS（S1-S8 全部通过）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
