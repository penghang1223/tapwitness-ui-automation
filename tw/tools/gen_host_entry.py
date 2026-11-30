#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""宿主项目 TW 入口生成器：同时写 AGENTS.md 与 CLAUDE.md 的标记区间。

AGENTS.md 是 20+ agent 的 canonical 入口；CLAUDE.md 保留给 Claude Code。
标记区间内由本工具重建，标记外手写内容保留。

用法：
  python3 tw/tools/gen_host_entry.py <项目根>
  python3 tw/tools/gen_host_entry.py <项目根> --check
  python3 tw/tools/gen_host_entry.py <项目根> --stdout
  python3 tw/tools/gen_host_entry.py <项目根> --targets agents,claude
  python3 tw/tools/gen_host_entry.py <项目根> --targets agents,claude,copilot,windsurf
"""

import argparse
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

HEADERS = {
    "agents": "# AGENTS.md\n\n本文件供所有编码 agent 读取；TW 工作流入口在标记区间内，标记外可手写。\n",
    "claude": "# CLAUDE.md\n\n本文件供 Claude Code 读取；TW 工作流入口在标记区间内，标记外可手写。\n",
    "copilot": "# GitHub Copilot 指令\n\n本文件由 TW 生成；TW 工作流入口在标记区间内，标记外可手写。\n",
    "windsurf": "# Windsurf 规则\n\n本文件由 TW 生成；TW 工作流入口在标记区间内，标记外可手写。\n",
}
FILES = {
    "agents": "AGENTS.md",
    "claude": "CLAUDE.md",
    "copilot": ".github/copilot-instructions.md",
    "windsurf": ".windsurf/rules/tw.md",
}


def apply_block(path, header, block):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        text = path.read_text(encoding="utf-8")
        path.write_text(host_common.replace_marked(text, block), encoding="utf-8")
    else:
        path.write_text(header.rstrip() + "\n\n" + block + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project_root", help="宿主项目根目录")
    ap.add_argument("--check", action="store_true", help="只比对，不写入")
    ap.add_argument("--stdout", action="store_true", help="只打印标记区间")
    ap.add_argument("--targets", default="agents,claude",
                    help="逗号分隔：agents,claude,copilot,windsurf（默认前两者）")
    args = ap.parse_args()

    targets = [item.strip() for item in args.targets.split(",") if item.strip()]
    bad = [item for item in targets if item not in FILES]
    if bad or not targets:
        print("ERROR：未知 target %s（可选 agents,claude,copilot,windsurf）" % bad)
        return 1

    root = Path(args.project_root).expanduser().resolve()
    if not root.is_dir():
        print("ERROR：项目根不存在或不是目录：%s" % root)
        return 1

    try:
        block = host_common.render_block(TOOL_ROOT, mode="project")
    except Exception as exc:
        print("ERROR：%s" % exc)
        return 1

    if args.stdout:
        print(block)
        return 0

    errors = []
    for target in targets:
        path = root / FILES[target]
        if args.check:
            current = host_common.marker_block(path.read_text(encoding="utf-8")) \
                if path.exists() else None
            if current is None:
                errors.append("%s 缺失或缺少 tw 标记区间" % FILES[target])
            elif current != block:
                errors.append("%s 标记区间漂移" % FILES[target])
        else:
            apply_block(path, HEADERS[target], block)

    if errors:
        print("FAIL：%d 个项目入口问题" % len(errors))
        for error in errors:
            print("  ✗ " + error)
        return 1
    print("PASS：项目入口%s（%s）" %
          ("一致" if args.check else "已生成",
           " / ".join(FILES[t] for t in targets)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
