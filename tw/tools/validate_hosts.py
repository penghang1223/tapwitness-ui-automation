#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""宿主适配校验器：注册表、入口文件、插件清单、技能宿主中立性。

用法：
  python3 tw/tools/validate_hosts.py
  python3 tw/tools/validate_hosts.py --strict
  python3 tw/tools/validate_hosts.py --root <仓库根>   # 测试用

退出码：有 ERROR，或无 ERROR 但 --strict 且有 WARNING → 1；否则 0。
"""

import argparse
import json
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, OSError):
    pass

sys.path.insert(0, str(Path(__file__).resolve().parent))

import host_common  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
REQUIRED_HOSTS = {
    "claude", "codex", "cursor", "gemini", "copilot",
    "windsurf", "amp", "jules", "goose", "opencode",
}
SUPPORT_LEVELS = {"native-plugin", "skills", "agents-md", "experimental"}
INVOCATIONS = {"slash", "skill", "file"}
HOST_MANIFESTS = (
    ".codex-plugin/plugin.json",
    ".cursor-plugin/plugin.json",
    "gemini-extension.json",
)
ENTRY_FILES = ("AGENTS.md", "GEMINI.md", ".github/copilot-instructions.md")
BANNED_SKILL_TOKENS = (
    "AskUserQuestion", "TodoWrite", "WebFetch", "WebSearch",
    "MultiEdit", "NotebookEdit", "EnterPlanMode", "ExitPlanMode",
    "CLAUDE_PLUGIN_ROOT", "~/.claude/plugins", "${CLAUDE_",
)
SCAN_ROOTS = ("skills", "tw/packs", "tw/protocols", "tw/workflows")


def read(path):
    return Path(path).read_text(encoding="utf-8")


def count_markers(text, marker):
    return text.count(marker)


def check_registry(root, errors):
    path = root / host_common.REGISTRY
    if not path.exists():
        errors.append("ERROR 缺少宿主注册表 %s" % host_common.REGISTRY)
        return []
    try:
        registry = host_common.load_yaml_dict(path)
    except Exception as exc:
        errors.append("ERROR 宿主注册表无法解析：%s" % exc)
        return []
    hosts = registry.get("hosts")
    if not isinstance(hosts, list):
        errors.append("ERROR 宿主注册表 hosts 不是列表")
        return []
    if len(hosts) < 20:
        errors.append("ERROR 宿主数量 %d < 20" % len(hosts))
    ids = []
    for index, host in enumerate(hosts):
        if not isinstance(host, dict):
            errors.append("ERROR hosts[%d] 不是 mapping" % index)
            continue
        host_id = str(host.get("id") or "")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", host_id):
            errors.append("ERROR hosts[%d] id 非法：%r" % (index, host_id))
        ids.append(host_id)
        if not host.get("display_name"):
            errors.append("ERROR %s 缺 display_name" % host_id)
        if host.get("support") not in SUPPORT_LEVELS:
            errors.append("ERROR %s support 非法：%r" % (host_id, host.get("support")))
        if host.get("invocation") not in INVOCATIONS:
            errors.append("ERROR %s invocation 非法：%r" % (host_id, host.get("invocation")))
        entry = str(host.get("entry") or "")
        if not entry:
            errors.append("ERROR %s 缺 entry" % host_id)
        elif not (root / entry).exists():
            errors.append("ERROR %s entry 文件不存在：%s" % (host_id, entry))
    duplicates = sorted({item for item in ids if ids.count(item) > 1})
    if duplicates:
        errors.append("ERROR 宿主 id 重复：%s" % duplicates)
    missing = sorted(REQUIRED_HOSTS - set(ids))
    if missing:
        errors.append("ERROR 缺少必需宿主：%s" % missing)
    if registry.get("canonical_entry") != "AGENTS.md":
        errors.append("ERROR canonical_entry 必须是 AGENTS.md")
    return ids


def check_manifests(root, errors):
    plugin_path = root / ".claude-plugin" / "plugin.json"
    try:
        plugin = json.loads(read(plugin_path))
    except Exception as exc:
        errors.append("ERROR 无法读取 plugin.json：%s" % exc)
        return
    version = plugin.get("version")
    name = plugin.get("name")
    for rel in HOST_MANIFESTS:
        path = root / rel
        if not path.exists():
            errors.append("ERROR 缺少宿主清单 %s" % rel)
            continue
        try:
            data = json.loads(read(path))
        except Exception as exc:
            errors.append("ERROR %s 无法解析：%s" % (rel, exc))
            continue
        if data.get("name") != name:
            errors.append("ERROR %s name=%r 与 plugin.%r 不一致" %
                          (rel, data.get("name"), name))
        if data.get("version") != version:
            errors.append("ERROR %s version=%r 与 plugin.%r 不一致" %
                          (rel, data.get("version"), version))
        if rel.startswith((".codex-plugin/", ".cursor-plugin/")):
            if data.get("skills") != "./skills/":
                errors.append("ERROR %s skills 必须指向 ./skills/" % rel)
        if rel == "gemini-extension.json":
            if data.get("contextFileName") != "GEMINI.md":
                errors.append("ERROR gemini-extension.json contextFileName 必须是 GEMINI.md")


def check_entries(root, errors):
    for rel in ENTRY_FILES:
        if not (root / rel).exists():
            errors.append("ERROR 缺少宿主入口 %s" % rel)
    agents_path = root / "AGENTS.md"
    if not agents_path.exists():
        return
    agents = read(agents_path)
    if count_markers(agents, host_common.START) != 1 or \
            count_markers(agents, host_common.END) != 1:
        errors.append("ERROR AGENTS.md 必须恰好包含一对 tw 标记")
    rows = host_common.command_rows(root)
    if not rows:
        errors.append("ERROR skills/ 下没有命令")
    if root == ROOT:
        sys.path.insert(0, str(root / "tw"))
        from runtime.entries import commands
        try:
            registry = commands(root / "tw")
            if set(registry) != {row[2] for row in rows}:
                errors.append("ERROR Skill 命令与试点入口表不一致")
            for name in registry:
                skill = read(root / "skills" / name / "SKILL.md")
                if "route --entry " + name + " " not in skill:
                    errors.append("ERROR 入口缺少具名路由 %s" % name)
        except (ValueError, KeyError, OSError, TypeError) as exc:
            errors.append("ERROR 无法读取试点入口定义 %s" % exc)
        finally:
            sys.path.pop(0)
    missing = ["/tw:%s" % row[2] for row in rows if "/tw:%s" % row[2] not in agents]
    if missing:
        errors.append("ERROR AGENTS.md 命令表缺少：%s" % missing[:6])
    for token in ("TW_PLUGIN_ROOT", "tw/protocols/host-protocol.md",
                  ".claude/workflows", ".claude/record-workflows", "§4"):
        if token not in agents:
            errors.append("ERROR AGENTS.md 缺少调用约定：%s" % token)
    gemini_path = root / "GEMINI.md"
    if gemini_path.exists() and "AGENTS.md" not in read(gemini_path):
        errors.append("ERROR GEMINI.md 未引用 AGENTS.md")
    copilot_path = root / ".github" / "copilot-instructions.md"
    if copilot_path.exists() and "AGENTS.md" not in read(copilot_path):
        errors.append("ERROR copilot-instructions.md 未指向 AGENTS.md")


def check_matrix(root, host_ids, errors):
    path = root / "docs" / "hosts.md"
    if not path.exists():
        errors.append("ERROR 缺少 docs/hosts.md")
        return
    text = read(path)
    missing = [host_id for host_id in host_ids if "`%s`" % host_id not in text]
    if missing:
        errors.append("ERROR docs/hosts.md 缺少宿主：%s" % missing[:6])


def check_skill_hygiene(root, errors):
    scanned = 0
    for rel_root in SCAN_ROOTS:
        base = root / rel_root
        if not base.exists():
            continue
        for path in sorted(base.rglob("*.md")):
            if path.name == "host-protocol.md":
                continue
            scanned += 1
            text = read(path)
            hits = [token for token in BANNED_SKILL_TOKENS if token in text]
            if hits:
                errors.append("ERROR %s 含 Claude 专属工具名：%s" %
                              (path.relative_to(root), hits))
    if scanned == 0:
        errors.append("ERROR 没有扫描到任何技能或协议文件")


def check_protocol(root, errors):
    path = root / host_common.HOST_PROTOCOL
    if not path.exists():
        errors.append("ERROR 缺少跨宿主协议 %s" % host_common.HOST_PROTOCOL)
        return
    text = read(path)
    for token in ("TW_PLUGIN_ROOT", "AGENTS.md", "skills/<name>/SKILL.md",
                  ".claude/workflows", ".claude/record-workflows", "20+"):
        if token not in text:
            errors.append("ERROR 跨宿主协议缺少：%s" % token)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(ROOT), help="仓库根目录（测试用）")
    ap.add_argument("--strict", action="store_true", help="WARNING 也视为失败")
    args = ap.parse_args()
    root = Path(args.root).resolve()

    errors = []
    warnings = []
    host_ids = check_registry(root, errors)
    check_manifests(root, errors)
    check_entries(root, errors)
    check_matrix(root, host_ids, errors)
    check_skill_hygiene(root, errors)
    check_protocol(root, errors)

    for error in errors:
        print(error)
    for warning in warnings:
        print(warning)
    if errors or (args.strict and warnings):
        print("FAIL：%d ERROR / %d WARNING" % (len(errors), len(warnings)))
        return 1
    print("PASS：0 ERROR / %d WARNING" % len(warnings))
    return 0


if __name__ == "__main__":
    sys.exit(main())
