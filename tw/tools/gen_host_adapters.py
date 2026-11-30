#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""宿主适配文件生成器（单一注册表 + 生成入口/清单）。

生成：
  AGENTS.md                        跨宿主 canonical 入口（标记区间）
  GEMINI.md                        Gemini CLI 入口，引用 AGENTS.md
  .github/copilot-instructions.md  GitHub Copilot 入口
  .codex-plugin/plugin.json        Codex 插件清单
  .cursor-plugin/plugin.json       Cursor 插件清单
  gemini-extension.json            Gemini CLI 扩展清单
  docs/hosts.md                    宿主支持矩阵

用法：
  python3 tw/tools/gen_host_adapters.py           # 生成/更新
  python3 tw/tools/gen_host_adapters.py --check   # 只 diff，漂移/缺失退出码 1
"""

import argparse
import json
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, OSError):
    pass

sys.path.insert(0, str(Path(__file__).resolve().parent))

import host_common  # noqa: E402

TOOL_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REPO = "https://github.com/penghang1223/tapwitness-ui-automation"
KEYWORDS = [
    "ui-automation", "e2e-testing", "test-automation", "playwright",
    "appium", "airtest", "agent-skills", "claude-code", "codex", "cursor",
    "gemini-cli", "copilot", "qa",
]

AGENTS_HEADER = """# AGENTS.md

本文件面向所有编码 agent。TW 跨宿主入口在标记区间内；标记外内容可手写。
"""

GEMINI = """# Gemini CLI

TW 工作流入口复用跨宿主入口文件：

@./AGENTS.md
"""

COPILOT = """# GitHub Copilot 指令

本项目使用 TapWitness（TW）工作流框架。完整入口与命令表见仓库根目录的 `AGENTS.md`。

- 有斜杠命令时执行 `/tw:<name>`。
- 无斜杠命令时，读取 `skills/<name>/SKILL.md` 并严格按步骤执行。
- 跨宿主规则见 `tw/protocols/host-protocol.md`。
"""


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def codex_manifest(meta):
    repo = meta.get("repository") or DEFAULT_REPO
    return {
        "name": meta.get("name", "tw"),
        "version": meta["version"],
        "description": meta.get("description", ""),
        "author": meta.get("author") or {"name": "TapWitness Maintainers"},
        "homepage": meta.get("homepage") or repo,
        "repository": repo,
        "license": meta.get("license", "AGPL-3.0"),
        "keywords": KEYWORDS,
        "skills": "./skills/",
        "interface": {
            "displayName": "TapWitness",
            "shortDescription": "UI 自动化测试工作流：8 阶段 + 录制驱动 + Exit Gate",
            "longDescription": "TapWitness（见信）把 UI 自动化测试用例开发做成可核验的流水线："
                               "8 阶段工作流、录制驱动工作流、阶段门禁、状态机校验，"
                               "支持 Playwright / Appium / Airtest 域包，并可在 20+ 编码 agent 中运行。",
            "developerName": "TapWitness Maintainers",
            "category": "Developer Tools",
            "capabilities": ["Interactive", "Read", "Write"],
            "defaultPrompt": [
                "接入这个项目并使用 TW 工作流开发 UI 自动化用例。",
                "按 /tw:new-feature 推进当前 UI 测试需求。",
            ],
            "websiteURL": repo,
            "privacyPolicyURL": "https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement",
            "termsOfServiceURL": "https://docs.github.com/en/site-policy/github-terms/github-terms-of-service",
            "brandColor": "#0F766E",
        },
    }


def cursor_manifest(meta):
    repo = meta.get("repository") or DEFAULT_REPO
    return {
        "name": meta.get("name", "tw"),
        "displayName": "TapWitness",
        "description": meta.get("description", ""),
        "version": meta["version"],
        "author": meta.get("author") or {"name": "TapWitness Maintainers"},
        "homepage": meta.get("homepage") or repo,
        "repository": repo,
        "license": meta.get("license", "AGPL-3.0"),
        "keywords": KEYWORDS,
        "skills": "./skills/",
    }


def gemini_manifest(meta):
    return {
        "name": meta.get("name", "tw"),
        "description": meta.get("description", ""),
        "version": meta["version"],
        "contextFileName": "GEMINI.md",
    }


def dump_json(data):
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def build(root):
    root = Path(root)
    plugin_path = root / ".claude-plugin" / "plugin.json"
    meta = read_json(plugin_path)
    block = host_common.render_block(root, mode="repo")
    rows = host_common.command_rows(root)
    if not rows:
        raise ValueError("skills/ 下没有可生成的命令")

    files = {
        "GEMINI.md": GEMINI,
        ".github/copilot-instructions.md": COPILOT,
        ".codex-plugin/plugin.json": dump_json(codex_manifest(meta)),
        ".cursor-plugin/plugin.json": dump_json(cursor_manifest(meta)),
        "gemini-extension.json": dump_json(gemini_manifest(meta)),
        "docs/hosts.md": host_common.render_host_matrix(root),
    }
    return block, files, len(rows)


def existing_block(path):
    if not Path(path).exists():
        return None
    return host_common.marker_block(Path(path).read_text(encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="只比对，不写入")
    ap.add_argument("--root", default=str(TOOL_ROOT), help="仓库根目录（测试用）")
    args = ap.parse_args()
    root = Path(args.root).resolve()

    try:
        block, files, command_count = build(root)
    except Exception as exc:
        print("ERROR：%s" % exc)
        return 1

    errors = []
    agents_path = root / "AGENTS.md"
    current_agents = existing_block(agents_path)
    if args.check:
        if current_agents is None:
            errors.append("AGENTS.md 缺失或缺少 tw 标记区间")
        elif current_agents != block:
            errors.append("AGENTS.md 标记区间漂移")
        for rel, content in files.items():
            path = root / rel
            if not path.exists():
                errors.append("缺失：%s" % rel)
            elif path.read_text(encoding="utf-8") != content:
                errors.append("漂移：%s" % rel)
    else:
        if current_agents is None:
            if agents_path.exists():
                new_agents = host_common.replace_marked(
                    agents_path.read_text(encoding="utf-8"), block)
            else:
                new_agents = AGENTS_HEADER.rstrip() + "\n\n" + block + "\n"
            agents_path.write_text(new_agents, encoding="utf-8")
        elif current_agents != block:
            text = agents_path.read_text(encoding="utf-8")
            agents_path.write_text(host_common.replace_marked(text, block),
                                   encoding="utf-8")
        for rel, content in files.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")

    if errors:
        print("FAIL：%d 个宿主适配文件问题" % len(errors))
        for error in errors:
            print("  ✗ " + error)
        return 1
    print("PASS：宿主适配文件%s（%d 个命令 / %d 个宿主）" %
          ("一致" if args.check else "已生成", command_count,
           len(host_common.load_yaml_dict(root / host_common.REGISTRY).get("hosts") or [])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
