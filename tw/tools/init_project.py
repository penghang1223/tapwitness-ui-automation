#!/usr/bin/env python3
"""为新建 Playwright + Python 自动化测试工程生成最小脚手架。"""
import argparse
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, OSError):
    pass

ROOT = Path(__file__).resolve().parents[2]

FILES = {
    "README.md": '''# UI 自动化测试工程

本工程使用 Python 标准库 unittest 和 Playwright。先在此目录创建虚拟环境并安装依赖：

```bash
python3 -m venv .venv
# macOS / Linux: source .venv/bin/activate
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
python -m pip install -r requirements.txt
python -m playwright install chromium
```

设置 `TW_BASE_URL` 为有权访问的被测系统地址后运行：

```bash
# macOS / Linux: export TW_BASE_URL=https://example.test
# Windows PowerShell: $env:TW_BASE_URL="https://example.test"
python -m unittest discover -s tests -v
```

未设置地址时冒烟用例会跳过，不代表被测系统已验证。不要把真实账号或密钥写入仓库。
如使用本机兼容浏览器，可设置 `TW_BROWSER_EXECUTABLE` 指向浏览器可执行文件；默认使用 Playwright 安装的 Chromium。
在 Claude Code 中运行 `/tw:project-scan` 接入 TW，再按需执行 `/tw:env-setup` 和 `/tw:new-feature <功能名>`。
''',
    "requirements.txt": "playwright\npytest\n",
    ".tw-scaffold": "playwright-python/v1\n",
    ".gitignore": ".venv/\n__pycache__/\n.pytest_cache/\n*.pyc\npage_cache/\nscreenshots/\nstorage_state.json\n.current\n",
    "CLAUDE.md": "# 项目说明\n\n本项目是 UI 自动化测试工程；请先阅读 README 并使用环境变量配置被测地址。\n",
    "pages/__init__.py": '"""页面对象包；按被测项目实际页面逐步增加。"""\n',
    "pages/home_page.py": '''"""页面加载与浏览器生命周期。"""
import os


class HomePage:
    def load(self, address):
        from playwright.sync_api import sync_playwright

        with sync_playwright() as playwright:
            executable = os.environ.get("TW_BROWSER_EXECUTABLE")
            options = {"executable_path": executable} if executable else {}
            browser = playwright.chromium.launch(**options)
            try:
                page = browser.new_page()
                response = page.goto(address, wait_until="domcontentloaded")
                page.locator("body").wait_for(state="visible")
                return response.status if response is not None else None
            finally:
                browser.close()
''',
    "tests/test_smoke.py": '''"""验证首页加载，未配置地址时明确跳过。"""
import os
import unittest

from pages.home_page import HomePage


@unittest.skipUnless(os.environ.get("TW_BASE_URL"), "未设置 TW_BASE_URL")
class SmokeTest(unittest.TestCase):
    def test_homepage_loads(self):
        status = HomePage().load(os.environ["TW_BASE_URL"])
        self.assertIsNotNone(status, "未收到页面主文档响应")
        self.assertLess(status, 400, "页面主文档请求失败")
''',
}


def create_project(target):
    if target.is_symlink():
        raise ValueError("目标目录不能是符号链接")
    created_target = not target.exists()
    if target.exists() and not target.is_dir():
        raise ValueError("目标路径不是目录")
    if target.exists() and any(item.name != ".git" for item in target.iterdir()):
        raise ValueError("目标目录不是空目录，拒绝覆盖已有项目")
    created_files, created_dirs = [], []
    try:
        target.mkdir(parents=True, exist_ok=True)
        for name, content in FILES.items():
            path = target / name
            if not path.parent.exists():
                path.parent.mkdir()
                created_dirs.append(path.parent)
            with path.open("x", encoding="utf-8", newline="\n") as stream:
                created_files.append(path)
                stream.write(content)
    except Exception:
        for path in reversed(created_files):
            try:
                path.unlink()
            except OSError:
                pass
        for path in reversed(created_dirs):
            try:
                path.rmdir()
            except OSError:
                pass
        if created_target:
            try:
                target.rmdir()
            except OSError:
                pass
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, required=True, help="新建或空的项目目录")
    parser.add_argument("--pack", choices=("playwright-python",), required=True)
    args = parser.parse_args()
    target = args.target.expanduser().absolute()
    try:
        create_project(target)
    except (OSError, ValueError) as exc:
        print("ERROR：初始化失败：%s" % exc, file=sys.stderr)
        return 1
    print("已创建测试工程：%s" % target)
    print("下一步：阅读 README，安装依赖并运行 /tw:project-scan。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
