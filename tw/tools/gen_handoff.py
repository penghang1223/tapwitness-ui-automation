# -*- coding: utf-8 -*-
"""gen_handoff.py — 生成/刷新项目 HANDOFF.md 的「阶段→命令映射」段

用法：
  python gen_handoff.py <handoff_md_path> [pack_yaml_path]

行为：
  重写 <!-- tw:start --> 与 <!-- tw:end --> 之间的表格；
  标记外内容（接手场景、FAQ）保持手写不动。无标记时在文件末尾追加。
  两套命令从入口注册表读取，pack.yaml 用于标注 stub 槽位与子步骤。
"""

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

START = "<!-- tw:start -->"
END = "<!-- tw:end -->"

TW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TW))
from runtime.entries import RECORD, STANDARD, commands

STAGE_NAMES = ("业务知识", "数据准备", "断言设计", "用例开发", "本地验证", "端到端", "开发汇报", "知识反哺")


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
             "显式 `--pilot <任务名>` 先用插件 `tw/runtime_cli.py route --entry <命令名> --feature <任务名> --project-root <宿主绝对路径>` 查询。"
             "按 docs/runtime-pilot.md 处理返回动作。试点禁止进入旧写入步骤。"
             "独立录制用 record，追加用 ui-test-extend，诊断用 ui-test-diagnosis。"
             "恢复主线用 continue 或 workflow-next，恢复录制用 record-auto。", "",
             "| 阶段 | 名称 | 命令 | 备注 |", "|---|---|---|---|"]
    registry = commands(TW)
    for command, spec in registry.items():
        if spec["workflow"] != STANDARD or spec["intent"] != "stage":
            continue
        num = str(spec["stage"])
        name = STAGE_NAMES[spec["stage"] - 1]
        cmd = "/tw:" + command
        note = ""
        if num in stubs:
            note = "⚠️ 当前域包此槽位为 stub（骨架），需人工补写阶段指令"
        elif num in substeps:
            note = "含子步骤: " + ", ".join(Path(s).name for s in substeps[num])
        lines.append(f"| {num} | {name} | `{cmd}` | {note} |")
    lines += ["", "### 录制工作流", ""]
    for name, spec in registry.items():
        if spec["workflow"] == RECORD and spec["intent"] == "stage":
            lines.append(f"- 阶段 {spec['stage']} · `/tw:{name}`")
    lines += ["",
              "辅助命令：`/tw:new-feature <name>`（入口）、`/tw:workflow-status`、"
              "`/tw:workflow-next`、`/tw:workflow-bypass <stage> <reason>`、"
              "`/tw:ui-test-diagnosis`（失败诊断）、`/tw:dump-page`（抓页面）、"
              "`/tw:live-check`（实时验证）、`/tw:ui-test-lint`（规范补扫）、"
              "`/tw:project-init`（初始化测试工程）、`/tw:project-scan`（重新探索组装）",
              "", END]
    return "\n".join(lines)


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0 if len(sys.argv) == 2 else 1
    target = Path(sys.argv[1])
    handoff = target / "HANDOFF.md" if target.is_dir() else target
    extra = [arg for arg in sys.argv[2:] if arg != "--check"]
    pack_manifest = extra[0] if extra else None
    section = build_map_section(pack_manifest)

    if handoff.exists():
        text = handoff.read_text(encoding="utf-8")
        text = text.replace("<!-- tw:handoff-map:start -->", START).replace("<!-- tw:handoff-map:end -->", END)
        if START in text or END in text:
            if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
                print("映射段标记损坏，请核对后重试")
                return 1
            before, rest = text.split(START, 1)
            _, after = rest.split(END, 1)
            text = before + section + after
        else:
            text = text.rstrip() + "\n\n" + section + "\n"
    else:
        text = "# HANDOFF（接手指南）\n\n" + section + "\n"
    if "--check" in sys.argv:
        if not handoff.is_file() or handoff.read_text(encoding="utf-8") != text:
            print("接手映射缺失或已漂移")
            return 1
        return 0
    from runtime.store import replace_bytes
    replace_bytes(handoff, text.encode("utf-8"))
    print(f"[OK] 映射段已写入 {handoff}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
