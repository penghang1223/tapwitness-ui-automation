# -*- coding: utf-8 -*-
"""check_test_style.py 的 fixture 自测（可执行不变量）

跑法：
    python -I tw/tools/check_test_style_selftest.py

设计：在临时目录生成"已知违规/已知干净"的 pytest 测试层与 Page Object 文件，
用 subprocess 跑真脚本（--format json），断言退出码与逐条 (规则码, 文件名, 行号, 级别)。
不 mock——扫的是真文件，判的是真输出。

规则码与判级见 tw/protocols/test-style-protocol.md。
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

SCRIPT = Path(__file__).resolve().parent / "check_test_style.py"

FAILURES = []


def check(name, cond, detail=""):
    if cond:
        print(f"  ✓ {name}")
    else:
        print(f"  ✗ {name}  {detail}")
        FAILURES.append(name)


def run(args, cwd=None):
    proc = subprocess.run([sys.executable, "-I", str(SCRIPT)] + args,
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", cwd=cwd)
    out = (proc.stdout or "") + (proc.stderr or "")
    data = None
    if "--format" in args and "json" in args:
        try:
            data = json.loads(proc.stdout)
        except (json.JSONDecodeError, TypeError):
            data = None
    return proc.returncode, out, data


def findings(data, code=None, severity=None):
    if not data:
        return []
    out = []
    for f in data.get("findings", []):
        if f.get("exempted"):
            continue
        if code and f.get("code") != code:
            continue
        if severity and f.get("severity") != severity:
            continue
        out.append(f)
    return out


def loc(f):
    return (Path(f["path"]).name, f["line"], f["severity"])


def write(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def profile(root, naming=None, assertion=None, test_root="test_case", po="pages"):
    lines = ["---", "project_id: demo", "pack: playwright-python",
             "paths:",
             f"  test_root: {test_root}",
             f"  page_objects: {po}",
             "run:",
             '  base_url: "http://demo.local"',
             '  test_command: "pytest {test_path}"',
             "---", "", "# 项目约定", ""]
    if naming:
        lines.append(f"- 命名规范：{naming}")
    if assertion:
        lines.append(f"- 断言风格：{assertion}")
    lines.append("")
    return write(root, ".claude/project_profile.md", "\n".join(lines))


CLEAN_TEST = '''import allure


class TestSecurity:
    @allure.title("安检--状态查询")
    def test_query_status(self, security_check_page):
        result = security_check_page.get_status_options()
        assert "已安检" in result, f"期望含 已安检，实际 {result}"
'''

CLEAN_PO = '''class SecurityCheckPage:
    def __init__(self, page):
        self._page = page
        self.status_option = page.locator(".el-select-dropdown__item")

    def get_status_options(self):
        """取安检状态下拉选项。Returns: list[str]"""
        return self.status_option.all_inner_texts()
'''

NO_ASSERT_TEST = '''class TestEmpty:
    def test_nothing(self, security_check_page):
        security_check_page.open_dialog()
'''

ASSERT_NO_MSG = '''class TestMsg:
    def test_a(self, po):
        assert po.value() == 1

    def test_b(self, po):
        assert po.value() == 2, ""

    def test_c(self, po):
        assert po.value() == 3, f"expected 3, got {po.value()}"
'''

PO_WITH_ASSERT = '''class FooPage:
    def __init__(self, page):
        self._page = page

    def check_status(self):
        """校验状态。Returns: None"""
        assert self._page.locator(".status").inner_text() == "ok"
'''


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    if not SCRIPT.exists():
        print(f"✗ 扫描器不存在: {SCRIPT}")
        return 1

    tmp = Path(tempfile.mkdtemp(prefix="tw_style_selftest_"))

    # ---- T1 干净基线 ----
    print("T1 干净基线零违规")
    r = tmp / "t1"
    write(r, "test_case/test_security.py", CLEAN_TEST)
    write(r, "test_case/conftest.py", '''import pytest


@pytest.fixture
def security_check_page():
    return object()
''')
    write(r, "pages/security_check_page.py", CLEAN_PO)
    profile(r)
    code, out, data = run(["--root", str(r / "test_case"), "--root", str(r / "pages"),
                           "--format", "json"])
    check("T1 退出码 0", code == 0, f"got {code}\n{out[-500:]}")
    check("T1 无 finding", not findings(data), f"got {findings(data)}")

    # ---- T2/T3/T4 S001 ----
    print("T2 无断言（profile 明确原生 assert）判 error")
    r = tmp / "t2"
    write(r, "test_case/test_empty.py", NO_ASSERT_TEST)
    profile(r, assertion="原生 assert，断言在测试层，不用 assert_xxx")
    code, out, data = run(["--files", str(r / "test_case/test_empty.py"),
                           "--profile", str(r / ".claude/project_profile.md"),
                           "--format", "json"])
    check("T2 S001 error", loc(findings(data, "S001")[0]) == ("test_empty.py", 2, "error")
          if findings(data, "S001") else False, f"got {findings(data)}")

    print("T3 无断言但断言风格未知 → info，不阻断")
    r = tmp / "t3"
    write(r, "test_case/test_empty.py", NO_ASSERT_TEST)
    profile(r)
    code, out, data = run(["--files", str(r / "test_case/test_empty.py"),
                           "--profile", str(r / ".claude/project_profile.md"),
                           "--format", "json"])
    got = findings(data, "S001")
    check("T3 S001 info", got and got[0]["severity"] == "info", f"got {got}")
    check("T3 退出码 0", code == 0, f"got {code}")

    print("T4 无断言但调用了项目断言方法 → 不报")
    r = tmp / "t4"
    write(r, "test_case/test_custom.py", '''class TestCustom:\n    def test_ok(self, po):\n        po.assert_status_is("已安检")\n''')
    profile(r, assertion="项目用 assert_xxx() 业务方法封装断言")
    code, out, data = run(["--files", str(r / "test_case/test_custom.py"),
                           "--profile", str(r / ".claude/project_profile.md"),
                           "--format", "json"])
    check("T4 无误报 S001", not findings(data, "S001"), f"got {findings(data)}")

    # ---- T5 S002 ----
    print("T5 assert 缺失败信息判 error")
    r = tmp / "t5"
    write(r, "test_case/test_msg.py", ASSERT_NO_MSG)
    code, out, data = run(["--files", str(r / "test_case/test_msg.py"), "--format", "json"])
    got = sorted(f["line"] for f in findings(data, "S002"))
    check("T5 S002 命中第 3、6 行", got == [3, 6], f"got {got}")
    check("T5 第三条（有消息）不报", all(f["severity"] == "error" for f in findings(data, "S002")),
          f"got {findings(data)}")

    # ---- T6 S003 ----
    print("T6 PO 内 assert 判 error")
    r = tmp / "t6"
    write(r, "pages/foo_page.py", PO_WITH_ASSERT)
    code, out, data = run(["--files", str(r / "pages/foo_page.py"), "--format", "json"])
    check("T6 S003 error", findings(data, "S003"), f"got {findings(data)}")

    # ---- T7 等待类 ----
    print("T7 sleep / wait_for_timeout 判 error")
    r = tmp / "t7"
    write(r, "test_case/test_wait.py", '''import time as t
from time import sleep


class TestWait:
    def test_a(self, page, po):
        t.sleep(1)
        sleep(2)
        page.wait_for_timeout(300)
        assert po.value() == 1, "x"
''')
    code, out, data = run(["--files", str(r / "test_case/test_wait.py"), "--format", "json"])
    s010 = sorted(f["line"] for f in findings(data, "S010"))
    s011 = sorted(f["line"] for f in findings(data, "S011"))
    check("T7 S010 命中 7、8 行", s010 == [7, 8], f"got {s010}")
    check("T7 S011 命中 9 行", s011 == [9], f"got {s011}")

    # ---- T8 S020/S021/S022 ----
    print("T8 即时查询当等待 / count 轮询 / 负向 count")
    r = tmp / "t8"
    write(r, "test_case/test_poll.py", '''class TestPoll:
    def test_visible(self, loc):
        assert loc.is_visible(timeout=1000), "x"

    def test_while(self, loc):
        while loc.count() == 0:
            pass
        assert loc.count() > 0, "x"

    def test_negative(self, loc):
        assert loc.count() == 0, "x"
''')
    code, out, data = run(["--files", str(r / "test_case/test_poll.py"), "--format", "json"])
    check("T8 S020 error", findings(data, "S020"), f"got {findings(data)}")
    check("T8 S021 error", findings(data, "S021"), f"got {findings(data)}")
    check("T8 S022 warning", findings(data, "S022")
          and findings(data, "S022")[0]["severity"] == "warning", f"got {findings(data)}")

    # ---- T9 docstring ----
    print("T9 PO docstring 规则")
    r = tmp / "t9"
    write(r, "pages/doc_page.py", '''class DocPage:
    def __init__(self, page):
        self._page = page

    def no_doc(self):
        return 1

    def with_args(self, x):
        """做点事。Returns: int"""
        return x

    def with_return(self):
        """做点事。Args: 无"""
        return 1

    def _private(self):
        return 1
''')
    code, out, data = run(["--files", str(r / "pages/doc_page.py"), "--format", "json"])
    check("T9 S030 warning", findings(data, "S030"), f"got {findings(data)}")
    check("T9 S031 info", findings(data, "S031"), f"got {findings(data)}")
    check("T9 S032 info", findings(data, "S032"), f"got {findings(data)}")
    check("T9 私有方法不报", all(f["line"] != 16 for f in findings(data)),
          f"got {findings(data)}")

    # ---- T10 S040 ----
    print("T10 类属性 Locator 判 error；字符串风格与常量不报")
    r = tmp / "t10"
    write(r, "pages/class_loc.py", '''class ClassLocPage:
    menu = page.get_by_text("菜单")
    label = 'get_by_text("菜单")'
    TIMEOUT = 3000

    def __init__(self, page):
        self._page = page
''')
    code, out, data = run(["--files", str(r / "pages/class_loc.py"), "--format", "json"])
    got = sorted(f["line"] for f in findings(data, "S040"))
    check("T10 S040 只命中第 2 行", got == [2], f"got {got}")

    # ---- T11 S041/S042 ----
    print("T11 方法体内定位符字面量判 error；变量与 __init__ 不报")
    r = tmp / "t11"
    write(r, "pages/inline_loc.py", '''ROW = ".el-table__row"


class InlineLocPage:
    def __init__(self, page):
        self._page = page
        self.row = page.locator(ROW)

    def by_literal(self):
        """取行。Returns: int"""
        return self._page.locator(".el-table__row").count()

    def by_name(self):
        """取行。Returns: int"""
        return self._page.locator(ROW).count()

    def rebind(self):
        """重绑。Returns: None"""
        self.x = self._page.locator(".x")
''')
    code, out, data = run(["--files", str(r / "pages/inline_loc.py"), "--format", "json"])
    check("T11 S041 命中字面量方法", findings(data, "S041"), f"got {findings(data)}")
    check("T11 S042 命中 rebind", findings(data, "S042"), f"got {findings(data)}")

    # ---- T12 S050 ----
    print("T12 PO 返回 Locator 判 warning；返回字符串不报")
    r = tmp / "t12"
    write(r, "pages/ret_loc.py", '''class RetLocPage:
    def __init__(self, page):
        self._page = page
        self.row = page.locator(".row")

    def bad(self):
        """取行。Returns: Locator"""
        return self._page.locator(".row")

    def good(self):
        """取文本。Returns: str"""
        return self._page.locator(".row").inner_text()
''')
    code, out, data = run(["--files", str(r / "pages/ret_loc.py"), "--format", "json"])
    check("T12 S050 warning", findings(data, "S050"), f"got {findings(data)}")
    check("T12 good 不报", all(f["line"] != 12 for f in findings(data, "S050")),
          f"got {findings(data)}")

    # ---- T13 S060/S061 ----
    print("T13 命名规则跟随 profile")
    r = tmp / "t13"
    write(r, "test_case/foo.py", "def helper():\n    pass\n")
    write(r, "pages/bad_name.py", "class FooPage:\n    pass\n")
    profile(r, naming="英文 snake_case（test_*.py / *_page.py）")
    code, out, data = run(["--root", str(r / "test_case"), "--root", str(r / "pages"),
                           "--profile", str(r / ".claude/project_profile.md"),
                           "--format", "json"])
    check("T13 S060 warning", any(f["severity"] == "warning" for f in findings(data, "S060")),
          f"got {findings(data, 'S060')}")
    check("T13 S061 warning", any(f["severity"] == "warning" for f in findings(data, "S061")),
          f"got {findings(data, 'S061')}")

    r = tmp / "t13b"
    write(r, "test_case/foo.py", "def helper():\n    pass\n")
    profile(r, naming="中文文件名沿用存量")
    code, out, data = run(["--root", str(r / "test_case"),
                           "--profile", str(r / ".claude/project_profile.md"),
                           "--format", "json"])
    check("T13 中文约定 → S060 降 info 或跳过",
          all(f["severity"] == "info" for f in findings(data, "S060")),
          f"got {findings(data, 'S060')}")

    # ---- T14 fixture ----
    print("T14 fixture 未注册判 warning")
    r = tmp / "t14"
    write(r, "test_case/conftest.py", '''import pytest

@pytest.fixture
def login_page():
    return object()
''')
    write(r, "test_case/test_fix.py", '''class TestFix:
    def test_ok(self, login_page):
        assert login_page is not None, "x"

    def test_missing(self, missing_page):
        assert missing_page is not None, "x"
''')
    code, out, data = run(["--files", str(r / "test_case/test_fix.py"), "--format", "json"])
    got = findings(data, "S070")
    check("T14 S070 只命中 missing_page", got and "missing_page" in got[0]["message"]
          and "login_page" not in got[0]["message"], f"got {got}")

    # ---- T15 S080 ----
    print("T15 未使用 import 仅 --files 模式报 info")
    r = tmp / "t15"
    write(r, "test_case/test_imp.py", '''import os
from math import floor


class TestImp:
    def test_ok(self, po):
        assert floor(1.2) == 1, "x"
''')
    code, out, data = run(["--files", str(r / "test_case/test_imp.py"), "--format", "json"])
    check("T15 S080 info（os）", findings(data, "S080"), f"got {findings(data)}")
    code, out, data = run(["--root", str(r / "test_case"), "--format", "json"])
    check("T15 --root 模式不报 S080", not findings(data, "S080"), f"got {findings(data)}")

    # ---- T16 allure / parametrize ----
    print("T16 allure.title / parametrize 数据位置")
    r = tmp / "t16"
    write(r, "test_case/test_allure.py", '''import allure


class TestAllure:
    def test_no_title(self, po):
        assert po.v() == 1, "x"
''')
    code, out, data = run(["--files", str(r / "test_case/test_allure.py"), "--format", "json"])
    check("T16 S091 warning", findings(data, "S091"), f"got {findings(data)}")

    r = tmp / "t16b"
    write(r, "test_case/test_param.py", '''import pytest


class TestParam:
    @pytest.mark.parametrize("a,b", [(s, 1) for s in "x"])
    def test_x(self, a, b):
        assert a == "x", "x"
''')
    code, out, data = run(["--files", str(r / "test_case/test_param.py"), "--format", "json"])
    check("T16 S094 info（非模块级常量）", findings(data, "S094"), f"got {findings(data)}")

    # ---- T17 S099 ----
    print("T17 解析失败报 warning，非 strict 不阻断")
    r = tmp / "t17"
    write(r, "test_case/test_broken.py", "def test_broken(:\n    pass\n")
    code, out, data = run(["--files", str(r / "test_case/test_broken.py"), "--format", "json"])
    check("T17 S099 warning", findings(data, "S099"), f"got {findings(data)}")
    check("T17 非 strict 退出码 0", code == 0, f"got {code}")
    code, out, data = run(["--files", str(r / "test_case/test_broken.py"), "--strict",
                           "--format", "json"])
    check("T17 strict 退出码 1", code == 1, f"got {code}")

    # ---- T18 豁免 ----
    print("T18 豁免标记（有效 / 指定码 / 缺原因）")
    r = tmp / "t18"
    write(r, "test_case/test_exempt.py", '''class TestExempt:
    def test_a(self, po):
        # tw-style-exempt[S002]: 该断言在断言工具类内，消息由工具补
        assert po.v() == 1

    def test_b(self, po):
        # tw-style-exempt:
        assert po.v() == 2
''')
    code, out, data = run(["--files", str(r / "test_case/test_exempt.py"), "--format", "json"])
    live = [f for f in data["findings"] if not f["exempted"]]
    check("T18 有效豁免不计 finding", all(f["line"] != 4 for f in live), f"got {live}")
    check("T18 缺原因仍报", any(f["line"] == 8 for f in live), f"got {live}")
    check("T18 计无效标记", data["summary"]["invalid_exemptions"] >= 1,
          str(data["summary"]))
    check("T18 豁免留痕", any("[INFO]" in ln and "豁免" in ln for ln in out.splitlines())
          or data["summary"]["exempted"] >= 1, out[-400:])

    # ---- T19 CLI ----
    print("T19 用法错误")
    code, _, _ = run([])
    check("T19 无参数退出码 2", code == 2, f"got {code}")
    code, _, _ = run(["--files", str(tmp / "nope.py"), "--format", "json"])
    check("T19 文件不存在退出码 2", code == 2, f"got {code}")

    print()
    if FAILURES:
        print(f"结果：FAIL（{len(FAILURES)} 项）: {FAILURES}")
        return 1
    print("结果：PASS（T1-T19 全部通过）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
