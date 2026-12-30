#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""宿主适配的共享渲染与文件工具。

被 gen_host_adapters.py、gen_host_entry.py 与 validate_hosts.py 复用。
"""

import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, OSError):
    pass

ROOT = Path(__file__).resolve().parents[2]
START = "<!-- tw:start -->"
END = "<!-- tw:end -->"
HOST_PROTOCOL = "tw/protocols/host-protocol.md"
REGISTRY = "tw/hosts/registry.yaml"

PREFERRED_HOSTS = [
    "claude", "codex", "cursor", "gemini", "copilot",
    "windsurf", "amp", "jules", "goose", "opencode",
]


def read_text(path):
    return Path(path).read_text(encoding="utf-8")


def load_yaml_dict(path):
    import yaml

    text = read_text(path)
    data = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise ValueError("%s 顶层不是 mapping（实际 %s）" %
                         (path, type(data).__name__))
    return data


def parse_frontmatter(text):
    """解析 SKILL.md 的 YAML frontmatter；只取标量与块标量，不引入依赖。"""
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    result = {}
    lines = parts[1].splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        match = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(.*)$", line)
        if not match:
            i += 1
            continue
        key, value = match.group(1), match.group(2).strip()
        if value in (">", "|", ">-", "|-"):
            buf = []
            i += 1
            while i < len(lines) and (not lines[i].strip() or
                                      lines[i].startswith((" ", "\t"))):
                buf.append(lines[i].strip())
                i += 1
            value = " ".join(item for item in buf if item)
        else:
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            i += 1
        result[key] = value
    return result


def first_sentence(text):
    text = " ".join(str(text or "").split())
    if not text:
        return ""
    if "。" in text:
        return text.split("。", 1)[0] + "。"
    return text[:120]


def command_rows(root):
    """从 skills/*/SKILL.md 派生命令表，避免维护第二份命令清单。"""
    skills_dir = Path(root) / "skills"
    rows = []
    if not skills_dir.exists():
        return rows
    for folder in sorted(skills_dir.iterdir()):
        skill_md = folder / "SKILL.md"
        if not folder.is_dir() or not skill_md.exists():
            continue
        text = read_text(skill_md)
        meta = parse_frontmatter(text)
        name = meta.get("name") or folder.name
        desc = first_sentence(meta.get("description", ""))
        match = re.match(r"^\[TW (录制)?阶段(\d+)\]\s*(.*)$", desc)
        if match:
            group = "record" if match.group(1) else "eight"
            stage = int(match.group(2))
            title = first_sentence(match.group(3)).rstrip("。")
            display = "阶段 %d · %s" % (stage, title)
            rows.append((group, stage, name, display))
        else:
            rows.append(("other", 0, name, desc))
    return rows


def _escape_cell(value):
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def render_table(rows):
    lines = ["| 命令 | 说明 |", "|---|---|"]
    for _group, _stage, name, desc in rows:
        lines.append("| `/tw:%s` | %s |" % (_escape_cell(name), _escape_cell(desc)))
    return "\n".join(lines)


def host_summary(registry):
    hosts = registry.get("hosts") or []
    by_id = {str(h.get("id")): h for h in hosts
             if isinstance(h, dict) and h.get("id")}
    names = []
    for host_id in PREFERRED_HOSTS:
        host = by_id.get(host_id)
        if host:
            names.append(str(host.get("display_name") or host_id))
    return names, len(hosts)


def render_block(root, mode="repo"):
    """渲染标记区间内容。mode=repo 用于框架仓库，project 用于宿主项目。"""
    registry = load_yaml_dict(Path(root) / REGISTRY)
    rows = command_rows(root)
    eight = sorted([r for r in rows if r[0] == "eight"], key=lambda r: r[1])
    record = sorted([r for r in rows if r[0] == "record"], key=lambda r: r[1])
    other = sorted([r for r in rows if r[0] == "other"], key=lambda r: r[2])
    names, count = host_summary(registry)
    if mode == "project":
        intro = "本项目已接入 TapWitness（TW）UI 自动化测试工作流。"
    else:
        intro = "本仓库是 TapWitness（TW）UI 自动化测试工作流框架。"

    parts = [
        START,
        "## TapWitness（见信）· 跨宿主入口",
        "",
        intro,
        "",
        "支持宿主：%s 等 %d 个；完整矩阵见 `docs/hosts.md`。" %
        ("、".join(names), count),
        "",
        "### 命令调用约定",
        "",
        "- 有 `/tw:*` 斜杠命令的宿主（Claude Code）：直接执行命令。",
        "- 无斜杠命令的宿主：把 `/tw:<name>` 解析为「读取 `<插件根>/skills/<name>/SKILL.md` 并严格按步骤执行」。",
        "- 插件根解析：`TW_PLUGIN_ROOT` 环境变量 → `skills/<name>/SKILL.md` 的上两级 → 从宿主项目根搜索 `tw/protocols/host-protocol.md`。",
        "- 常规目录为 `.claude/workflows/` 与 `.claude/record-workflows/`。显式 `--pilot` 先按 "
        "`docs/runtime-pilot.md` 执行 `tw/runtime_cli.py route`，具名访问 `.claude/tw-pilot/`。遇到 `_tw` 停止旧写入。",
        "- 工具名差异按 `tw/protocols/host-protocol.md §4` 映射；能力缺失时按同节降级。",
        "",
        "### 8 阶段工作流",
        "",
        render_table(eight),
        "",
        "### 录制驱动工作流",
        "",
        render_table(record),
        "",
        "### 其他命令",
        "",
        render_table(other),
        "",
        "### 协议入口",
        "",
        "跨宿主规则 `tw/protocols/host-protocol.md`；门禁 `tw/protocols/gate-protocol.md`；"
        "状态 `tw/protocols/state-protocol.md`；断言与用例方法见 `tw/protocols/`。",
        END,
    ]
    return "\n".join(parts)


def marker_block(text):
    if START not in text or END not in text:
        return None
    start = text.index(START)
    end = text.index(END, start) + len(END)
    return text[start:end]


def replace_marked(text, block):
    """替换标记区间；无标记时追加，保留标记外的手写内容。"""
    if START in text and END in text:
        start = text.index(START)
        end = text.index(END, start) + len(END)
        return text[:start] + block + text[end:]
    return text.rstrip() + "\n\n" + block + "\n"


def render_host_matrix(root):
    registry = load_yaml_dict(Path(root) / REGISTRY)
    hosts = [h for h in (registry.get("hosts") or []) if isinstance(h, dict)]
    lines = [
        "# 宿主支持矩阵",
        "",
        "> 由 `python3 tw/tools/gen_host_adapters.py` 生成，请勿手改。",
        "> 支持级别与调用方式见 [host-protocol](../tw/protocols/host-protocol.md)。",
        "",
        "| id | 宿主 | 支持级别 | 命令调用 | 入口 | 技能目录 | 插件清单 | 备注 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for host in sorted(hosts, key=lambda h: str(h.get("id"))):
        lines.append("| `%s` | %s | `%s` | `%s` | `%s` | `%s` | `%s` | %s |" % (
            _escape_cell(host.get("id")),
            _escape_cell(host.get("display_name") or host.get("id")),
            _escape_cell(host.get("support") or ""),
            _escape_cell(host.get("invocation") or ""),
            _escape_cell(host.get("entry") or ""),
            _escape_cell(host.get("skills_dir") or "—"),
            _escape_cell(host.get("manifest") or "—"),
            _escape_cell(host.get("notes") or ""),
        ))
    lines.append("")
    return "\n".join(lines)
