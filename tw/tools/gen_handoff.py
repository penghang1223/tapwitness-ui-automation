# -*- coding: utf-8 -*-
"""gen_handoff.py — 生成/刷新项目 HANDOFF.md 的「阶段→命令映射」段

用法：
  python gen_handoff.py <handoff_md_path> [pack_yaml_path]

行为：
  重写 <!-- tw:handoff-map:start --> 与 <!-- tw:handoff-map:end --> 之间的表格；
  标记外内容（接手场景、FAQ）保持手写不动。无标记时在文件末尾追加。
  映射本身是常量（命令名跨栈恒定）；pack.yaml 用于标注 stub 槽位与子步骤。
"""

import sys
from pathlib import Path

START = "<!-- tw:handoff-map:start -->"
END = "<!-- tw:handoff-map:end -->"

STAGES = [
    ("1", "业务知识", "/tw:business-context"),
    ("2", "数据准备", "/tw:ui-test-data"),
    ("3", "断言设计", "/tw:ui-test-assertion"),
    ("4", "用例开发", "/tw:ui-test-case"),
    ("5", "本地验证", "/tw:verify"),
    ("6", "端到端", "/tw:ui-test-e2e"),
    ("7", "开发汇报", "/tw:report"),
    ("8", "知识反哺", "/tw:wiki-feedback"),
]


def build_map_section(pack_manifest=None):
    stubs, substeps = set(), {}
    if pack_manifest:
        try:
            import yaml
            m = yaml.safe_load(Path(pack_manifest).read_text(encoding="utf-8"))
            for num, entry in (m.get("stages") or {}).items():
                if entry.get("status") == "stub":
                    stubs.add(num)
                if entry.get("substeps"):
                    substeps[num] = entry["substeps"]
        except Exception as e:
            print(f"[WARN] pack.yaml 读取失败，按常量映射生成: {e}", file=sys.stderr)

    lines = [START, "", "## 阶段 → 命令映射（TW 框架自动生成，勿手改）", "",
             "| 阶段 | 名称 | 命令 | 备注 |", "|---|---|---|---|"]
    for num, name, cmd in STAGES:
        note = ""
        if num in stubs:
            note = "⚠️ 当前域包此槽位为 stub（骨架），需人工补写阶段指令"
        elif num in substeps:
            note = "含子步骤: " + ", ".join(Path(s).name for s in substeps[num])
        lines.append(f"| {num} | {name} | `{cmd}` | {note} |")
    lines += ["",
              "辅助命令：`/tw:new-feature <name>`（入口）、`/tw:workflow-status`、"
              "`/tw:workflow-next`、`/tw:workflow-bypass <stage> <reason>`、"
              "`/tw:ui-test-diagnosis`（失败诊断）、`/tw:dump-page`（抓页面）、"
              "`/tw:live-check`（实时验证）、`/tw:ui-test-lint`（规范补扫）、"
              "`/tw:project-init`（初始化测试工程）、`/tw:project-scan`（重新探索组装）",
              "", END]
    return "\n".join(lines)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    handoff = Path(sys.argv[1])
    pack_manifest = sys.argv[2] if len(sys.argv) > 2 else None
    section = build_map_section(pack_manifest)

    if handoff.exists():
        text = handoff.read_text(encoding="utf-8")
        if START in text and END in text:
            before, rest = text.split(START, 1)
            _, after = rest.split(END, 1)
            text = before + section + after
        else:
            text = text.rstrip() + "\n\n" + section + "\n"
    else:
        text = "# HANDOFF（接手指南）\n\n" + section + "\n"
    handoff.write_text(text, encoding="utf-8")
    print(f"[OK] 映射段已写入 {handoff}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
