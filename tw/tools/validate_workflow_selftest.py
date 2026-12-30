# -*- coding: utf-8 -*-
"""validate_workflow.py 的 fixture 自测（可执行不变量）

跑法：
    python -I tw/tools/validate_workflow_selftest.py

当前覆盖：**greenfield 约定回填闭环**（profile 标了 `greenfield: true` 却没人回填
「项目约定」→ 阶段 4 只能回落域包默认基线，且同项目多个 feature 各选一种风格会分叉）。
判级为 **WARNING**（不阻断）：新项目约定为空是**正常中间态**，判 error 会让刚接入的
项目当场红；但它必须被看见——所以进 warning 汇总，`--strict` 下升级为失败。

设计：临时目录里生成最小 `.claude/` 结构（profile + workflows/），用 subprocess 跑真
校验器，断言 `[greenfield]` warning 的有无与退出码。不 mock。
"""

import contextlib
import io
import subprocess
import sys
import tempfile
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

VALIDATOR = Path(__file__).resolve().parent / "validate_workflow.py"

TEMPLATES = VALIDATOR.parent.parent / "templates"
REQUIRED_FRONTEND_KEYS = ("root", "framework", "route_file",
                          "component_root", "test_id_attr", "version_ref")

FM_HEAD = """---
project_id: demo
project_name: 演示项目
pack: playwright-python
core_version: 1.4.0
{greenfield}
paths: {{ test_root: test_case, page_objects: pages, utils: utils, screenshot_dir: screenshots }}
run: {{ base_url: "http://demo.local", test_command: "pytest {{test_path}}", device: chrome, viewport: "1880,880" }}
kb: {{ path: none, writeback: manual }}
dashboard: {{ path: .claude/workflows/dashboard.md }}
subsystems: {{}}
---
"""

CONVENTIONS_EMPTY = """
# 项目约定（阶段 4 生成代码时必须遵循）

<!-- TODO: 从代码样本提炼，每条注明提取来源文件：
- 定位符风格：
- 用例结构：
- 命名规范：
- fixture 约定：
- 断言风格：
-->

# 项目坑点表（Exit Gate 自动追加）

| 日期 | 阶段 | 现象 | 根因 | 对策 |
|------|------|------|------|------|
"""

CONVENTIONS_FILLED = """
# 项目约定（阶段 4 生成代码时必须遵循）

- 定位符风格：实例属性集中（`__init__` 绑定），`get_by_role` 优先（依据: pages/security_check_page.py）
- 用例结构：`Test<功能>` + parametrize，数据放文件顶部（依据: test_case/安检/test_状态.py）
- 命名规范：文件 `test_<模块>_<功能>.py`，PO `<页面>_page.py`
- fixture 约定：`<页面>_page`，注册在 test_case/conftest.py
- 断言风格：PO 出 `get_xxx()`，断言在测试层

# 项目坑点表（Exit Gate 自动追加）

| 日期 | 阶段 | 现象 | 根因 | 对策 |
|------|------|------|------|------|
"""

# 多子系统仓库：仓库级 profile 干净，问题在 profiles/<sub>.md
FM_REPO = """---
project_id: demo-repo
project_name: 多子系统演示
pack: playwright-python
core_version: 1.4.0
subsystems:
  loadctl: { pack: playwright-python, profile: profiles/loadctl.md, since: 2026-11-02 }
kb: { path: none, writeback: manual }
dashboard: { path: .claude/workflows/dashboard.md }
---

# 仓库级说明
"""

FM_SUB = """---
subsystem: loadctl
pack: playwright-python
stack: playwright-python
greenfield: true
platforms: [web]
paths: { test_root: test_case, page_objects: pages, utils: utils, screenshot_dir: screenshots }
run: { base_url: "http://demo.local", test_command: "pytest {test_path}", device: chrome, viewport: "1880,880" }
---
"""

FAILURES = []

# 一个最小合法 feature：全阶段 pending → 不触发任何产出物/干预字段校验。
# 造它只为让 fixture **除 greenfield 外零 error / 零 warning**，
# 这样"非 strict 退出码 0 / strict 退出码 1"才是被 greenfield 这一条推动的。
STATE = """{
  "feature": "demo_feature",
  "created": "2026-11-02T09:00:00+08:00",
  "mode": "manual",
  "current_stage": 1,
  "stages": {
    "1_business":    { "status": "pending", "human_intervention": null, "intervention_note": null },
    "2_data":        { "status": "pending", "human_intervention": null, "intervention_note": null },
    "3_assertion":   { "status": "pending", "human_intervention": null, "intervention_note": null },
    "4_case":        { "status": "pending", "human_intervention": null, "intervention_note": null },
    "5_verify":      { "status": "pending", "human_intervention": null, "intervention_note": null },
    "6_e2e":         { "status": "pending", "human_intervention": null, "intervention_note": null },
    "7_report":      { "status": "pending", "human_intervention": null, "intervention_note": null },
    "8_kb_feedback": { "status": "pending", "human_intervention": null, "intervention_note": null }
  },
  "bypasses": []
}
"""

DASHBOARD = """# 工作流看板

**0 / 1 完成** | **0 进行中** | **1 未启动**

| 功能 | 状态 |
|---|---|
| demo_feature | 未启动 |
"""


def check(name, cond, detail=""):
    if cond:
        print(f"  ✓ {name}")
    else:
        print(f"  ✗ {name}  {detail}")
        FAILURES.append(name)


def build(root, profile_text, sub=None):
    """造最小 .claude/ 结构（profile + workflows/ + 一个合法 feature），返回 profile 路径。"""
    claude = root / ".claude"
    wf = claude / "workflows"
    (wf / "demo_feature").mkdir(parents=True, exist_ok=True)
    (wf / "demo_feature" / "state.json").write_text(STATE, encoding="utf-8")
    (wf / "dashboard.md").write_text(DASHBOARD, encoding="utf-8")
    (wf / ".current").write_text("demo_feature", encoding="utf-8")
    p = claude / "project_profile.md"
    p.write_text(profile_text, encoding="utf-8")
    if sub is not None:
        (claude / "profiles").mkdir(exist_ok=True)
        (claude / "profiles" / "loadctl.md").write_text(sub, encoding="utf-8")
    return p


def run(profile, extra=()):
    root = profile.parent.parent
    proc = subprocess.run(
        [sys.executable, "-I", str(VALIDATOR),
         "--workflows-dir", str(root / ".claude" / "workflows"),
         "--profile", str(profile), *extra],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def has_greenfield_warning(out, needle="项目约定"):
    return any("[greenfield]" in ln and needle in ln for ln in out.splitlines())


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    if not VALIDATOR.exists():
        print(f"✗ 校验器不存在: {VALIDATOR}")
        return 1

    tmp = Path(tempfile.mkdtemp(prefix="tw_validate_selftest_"))

    print("G1 单栈 greenfield + 约定为空 → 必须报 warning")
    a = tmp / "g1"
    p = build(a, FM_HEAD.format(greenfield="greenfield: true") + CONVENTIONS_EMPTY)
    code, out = run(p)
    check("G1 出现 [greenfield] warning", has_greenfield_warning(out), out[-600:])
    check("G1 warning 指明回填责任在阶段 8", "阶段 8" in out, out[-600:])
    check("G1 warning 指明兜底是域包默认基线", "默认基线" in out or "§0" in out, out[-600:])
    check("G1 非 strict 不阻断（退出码 0）", code == 0, f"got {code}\n{out[-400:]}")

    print("G2 约定已回填 → 不报")
    b = tmp / "g2"
    p = build(b, FM_HEAD.format(greenfield="greenfield: true") + CONVENTIONS_FILLED)
    code, out = run(p)
    check("G2 无 [greenfield] warning", not has_greenfield_warning(out), out[-600:])

    print("G3 无 greenfield 标记（存量项目约定为空）→ 不追责")
    c = tmp / "g3"
    p = build(c, FM_HEAD.format(greenfield="") + CONVENTIONS_EMPTY)
    code, out = run(p)
    check("G3 无 [greenfield] warning", not has_greenfield_warning(out), out[-600:])

    print("G4 多子系统：子系统 profile 是 greenfield 且约定空 → 指名该子系统")
    d = tmp / "g4"
    p = build(d, FM_REPO, sub=FM_SUB + CONVENTIONS_EMPTY)
    code, out = run(p)
    check("G4 出现 [greenfield] warning", has_greenfield_warning(out), out[-600:])
    check("G4 warning 指名 loadctl", any("[greenfield]" in ln and "loadctl" in ln
                                      for ln in out.splitlines()), out[-600:])

    print("G5 --strict 下升级为失败")
    code_s, out_s = run(build(tmp / "g5", FM_HEAD.format(greenfield="greenfield: true")
                              + CONVENTIONS_EMPTY), extra=("--strict",))
    check("G5 strict 退出码 1", code_s == 1, f"got {code_s}\n{out_s[-400:]}")
    check("G5 strict 失败原因含 greenfield", has_greenfield_warning(out_s), out_s[-600:])

    print("G6 profile 模板定义 frontend 块（源码证据通道）")
    for name in ("project_profile.template.md", "subsystem_profile.template.md"):
        text = (TEMPLATES / name).read_text(encoding="utf-8")
        check(f"G6 {name} 含 frontend 块", "frontend:" in text, "")
    sub = (TEMPLATES / "subsystem_profile.template.md").read_text(encoding="utf-8")
    for key in REQUIRED_FRONTEND_KEYS:
        check(f"G6 子系统模板含 {key}", f"  {key}:" in sub, "")

    print("G7 契约在模板缺 frontend 时报错（负向）")
    ok_bad, out_bad = contract_check(build_plugin(tmp / "g7bad", with_frontend=False))
    check("G7 缺定义 → 契约失败", ok_bad is False, out_bad[-400:])
    check("G7 诊断含 frontend.root", "frontend.root" in out_bad, out_bad[-400:])
    ok_good, out_good = contract_check(build_plugin(tmp / "g7good", with_frontend=True))
    check("G7 定义完整 → 契约通过", ok_good is True, out_good[-400:])

    print()
    if FAILURES:
        print(f"结果：FAIL（{len(FAILURES)} 项）: {FAILURES}")
        return 1
    print("结果：PASS（G1-G7 全部通过）")
    return 0


def contract_check(plugin_root):
    sys.path.insert(0, str(VALIDATOR.parent))
    import validate_workflow as vw
    old = vw.PLUGIN_ROOT
    vw.PLUGIN_ROOT = Path(plugin_root)
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            ok = vw.check_profile_contract()
    finally:
        vw.PLUGIN_ROOT = old
    return ok, buf.getvalue()


def build_plugin(root, with_frontend):
    tpl = root / "tw" / "templates"
    tpl.mkdir(parents=True)
    block = ("frontend:\n"
             "  root: ../web\n"
             "  framework: vue2\n"
             "  route_file: src/router/index.js\n"
             "  component_root: src/views\n"
             "  test_id_attr: data-testid\n"
             "  version_ref: \"\"\n")
    for name in ("project_profile.template.md", "subsystem_profile.template.md"):
        text = "---\nproject_id: demo\n" + (block if with_frontend else "") + "---\n"
        (tpl / name).write_text(text, encoding="utf-8")
    (root / "skills" / "sample").mkdir(parents=True)
    (root / "skills" / "sample" / "SKILL.md").write_text("frontend.root\n", encoding="utf-8")
    return root


if __name__ == "__main__":
    sys.exit(main())
