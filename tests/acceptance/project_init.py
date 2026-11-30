"""新测试工程初始化验收。"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from .common import ROOT, py


def c_project_init():
    tool = ROOT / "tw/tools/init_project.py"
    with tempfile.TemporaryDirectory(prefix="tw-new-project-") as tmp:
        base = Path(tmp)
        target = base / "中文 project"
        target.mkdir()
        (target / ".git").mkdir()
        rc, out = py(tool, "--target", target, "--pack", "playwright-python")
        if rc or not all((target / name).is_file() for name in ("README.md", "requirements.txt", ".gitignore", "CLAUDE.md", "tests/test_smoke.py", "pages/__init__.py")):
            return False, "空仓库初始化失败：%s" % out
        (target / "README.md").write_text("保留内容", encoding="utf-8")
        rc, out = py(tool, "--target", target, "--pack", "playwright-python")
        if rc != 1 or (target / "README.md").read_text(encoding="utf-8") != "保留内容":
            return False, "非空目录被覆盖或未拒绝：%s" % out
        unsupported = base / "unsupported"
        rc, out = py(tool, "--target", unsupported, "--pack", "ios-appium")
        if rc == 0 or unsupported.exists():
            return False, "不支持的域包未拒绝或创建了目录：%s" % out
        fake = base / "fake" / "playwright"
        fake.mkdir(parents=True)
        (fake / "__init__.py").write_text("", encoding="utf-8")
        (fake / "sync_api.py").write_text("expect = None\nsync_playwright = None\n", encoding="utf-8")
        env = os.environ.copy()
        env.pop("TW_BASE_URL", None)
        env["PYTHONPATH"] = str(fake.parent)
        result = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
                                cwd=str(target), env=env, capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=30)
        if result.returncode != 0 or "skipped=1" not in result.stderr:
            return False, "未配置地址时未明确跳过：%s" % (result.stdout + result.stderr)
    return True, "PASS / 空仓库生成、非空保护、不支持栈拒绝、无地址跳过"
