"""跨宿主适配验收：注册表、入口、清单、技能中立性与反向破坏。"""

import json
import os
import shutil
import tempfile
from pathlib import Path

import yaml

from .common import (
    GENENTRY, GENHOST, INSTALLHOST, ROOT, SKILLS, TOOLS, VALHOSTS,
    expect_fail, expect_ok, py, read, skill_names,
)

BANNED = (
    "AskUserQuestion", "TodoWrite", "WebFetch", "WebSearch",
    "MultiEdit", "NotebookEdit", "EnterPlanMode", "ExitPlanMode",
    "CLAUDE_PLUGIN_ROOT", "~/.claude/plugins", "${CLAUDE_",
)
REQUIRED = {
    "claude", "codex", "cursor", "gemini", "copilot",
    "windsurf", "amp", "jules", "goose", "opencode",
}
MANIFESTS = (
    ".codex-plugin/plugin.json",
    ".cursor-plugin/plugin.json",
    "gemini-extension.json",
)


def _registry():
    data = yaml.safe_load(read(ROOT / "tw" / "hosts" / "registry.yaml"))
    return data if isinstance(data, dict) else {}


def _fixture(tmp):
    """构造最小仓库副本，供 --root 反向测试使用。"""
    root = Path(tmp)
    shutil.copytree(ROOT / "skills", root / "skills")
    shutil.copytree(ROOT / "tw" / "hosts", root / "tw" / "hosts")
    (root / "tw" / "protocols").mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "tw" / "protocols" / "host-protocol.md",
                root / "tw" / "protocols" / "host-protocol.md")
    (root / ".claude-plugin").mkdir()
    shutil.copy(ROOT / ".claude-plugin" / "plugin.json",
                root / ".claude-plugin" / "plugin.json")
    shutil.copytree(ROOT / ".codex-plugin", root / ".codex-plugin")
    shutil.copytree(ROOT / ".cursor-plugin", root / ".cursor-plugin")
    (root / ".github").mkdir()
    shutil.copy(ROOT / ".github" / "copilot-instructions.md",
                root / ".github" / "copilot-instructions.md")
    for name in ("gemini-extension.json", "AGENTS.md", "GEMINI.md"):
        shutil.copy(ROOT / name, root / name)
    (root / "docs").mkdir()
    shutil.copy(ROOT / "docs" / "hosts.md", root / "docs" / "hosts.md")
    return root


def c_host_registry():
    rc, out = py(VALHOSTS, "--strict")
    ok, detail = expect_ok(rc, out, strict=True)
    if not ok:
        return ok, detail
    registry = _registry()
    hosts = [h for h in (registry.get("hosts") or []) if isinstance(h, dict)]
    ids = {str(h.get("id")) for h in hosts}
    missing = sorted(REQUIRED - ids)
    if len(hosts) < 20 or missing:
        return False, "FAIL / 宿主 %d 个，缺 %s" % (len(hosts), missing)
    return True, "PASS / %d 宿主注册表 + 校验器 0 ERROR" % len(hosts)


def c_gen_host_adapters_check():
    rc, out = py(GENHOST, "--check")
    return expect_ok(rc, out, strict=True)


def c_agents_entry():
    agents = read(ROOT / "AGENTS.md")
    errs = []
    if agents.count("<!-- tw:start -->") != 1 or agents.count("<!-- tw:end -->") != 1:
        errs.append("标记不是一对")
    missing = [name for name in skill_names() if "/tw:" + name not in agents]
    if missing:
        errs.append("缺命令 %s" % missing[:3])
    for token in ("tw/protocols/host-protocol.md", "TW_PLUGIN_ROOT",
                  ".claude/workflows", ".claude/record-workflows"):
        if token not in agents:
            errs.append("缺 " + token)
    if "AGENTS.md" not in read(ROOT / "GEMINI.md"):
        errs.append("GEMINI.md 未引用 AGENTS.md")
    return (not errs), "PASS / AGENTS.md 覆盖 32 命令与跨宿主调用约定" if not errs \
        else "FAIL / " + "; ".join(errs)


def c_host_manifests():
    plugin = json.loads(read(ROOT / ".claude-plugin" / "plugin.json"))
    errs = []
    for rel in MANIFESTS:
        data = json.loads(read(ROOT / rel))
        if data.get("name") != plugin.get("name"):
            errs.append(rel + " name")
        if data.get("version") != plugin.get("version"):
            errs.append(rel + " version")
        if rel.startswith((".codex-plugin/", ".cursor-plugin/")) and \
                data.get("skills") != "./skills/":
            errs.append(rel + " skills")
        if rel == "gemini-extension.json" and \
                data.get("contextFileName") != "GEMINI.md":
            errs.append(rel + " contextFileName")
    return (not errs), ("PASS / 3 份宿主清单与 plugin v%s 一致" % plugin.get("version")) \
        if not errs else "FAIL / " + "; ".join(errs)


def c_skill_host_neutral():
    roots = [SKILLS, ROOT / "tw" / "packs", ROOT / "tw" / "protocols",
             ROOT / "tw" / "workflows"]
    hits = []
    scanned = 0
    for base in roots:
        if not base.exists():
            continue
        for path in sorted(base.rglob("*.md")):
            if path.name == "host-protocol.md":
                continue
            scanned += 1
            text = read(path)
            found = [token for token in BANNED if token in text]
            if found:
                hits.append("%s: %s" % (path.relative_to(ROOT), found))
    return (not hits), ("PASS / %d 份技能/协议/域包文件无宿主专属工具名" % scanned) \
        if not hits else "FAIL / " + "; ".join(hits[:3])


def c_install_host():
    if os.name == "nt":
        return None, "Windows 符号链接权限不稳定，跳过"
    with tempfile.TemporaryDirectory(prefix="twinstall-") as tmp:
        skills = Path(tmp) / "skills"
        skills.mkdir()
        base = [INSTALLHOST, "--host", "codex", "--skills-dir", str(skills),
                "--source", str(ROOT)]
        rc, out = py(*base)
        if rc != 0:
            return False, "安装失败 " + out[:140]
        rc, out = py(*(base + ["--check"]))
        if rc != 0:
            return False, "检查失败 " + out[:140]
        probe = skills / "verify" / ".." / ".." / "tw" / "protocols" / "gate-protocol.md"
        if not probe.exists():
            return False, "../../tw 无法通过名义路径解析"
        rc, out = py(*(base + ["--uninstall"]))
        if rc != 0:
            return False, "卸载失败 " + out[:140]
        if any(skills.iterdir()) or (skills.parent / "tw").exists():
            return False, "卸载后仍残留链接"
        return True, "PASS / 32 技能 + tw 根链接、检查、../../tw 解析、卸载"


def c_project_entry_idempotent():
    with tempfile.TemporaryDirectory(prefix="twentry-") as tmp:
        root = Path(tmp)
        (root / "CLAUDE.md").write_text("# 手写内容\n\n保留我\n", encoding="utf-8")
        targets = "agents,claude,copilot,windsurf"
        rc, out = py(GENENTRY, str(root), "--targets", targets)
        if rc != 0:
            return False, "生成失败 " + out[:120]
        expected = ("AGENTS.md", "CLAUDE.md", ".github/copilot-instructions.md",
                    ".windsurf/rules/tw.md")
        for name in expected:
            text = read(root / name)
            if text.count("<!-- tw:start -->") != 1:
                return False, "%s 标记缺失" % name
        if "保留我" not in read(root / "CLAUDE.md"):
            return False, "CLAUDE.md 手写内容被覆盖"
        rc, out = py(GENENTRY, str(root), "--targets", targets, "--check")
        if rc != 0:
            return False, "--check 失败 " + out[:120]
        before = read(root / "AGENTS.md")
        py(GENENTRY, str(root), "--targets", targets)
        if read(root / "AGENTS.md") != before:
            return False, "重复写入不幂等"
        if "/tw:new-feature" not in before:
            return False, "命令表缺失"
        return True, "PASS / 4 入口双写、手写保留、幂等、--check"


def c_neg_manifest_drift():
    with tempfile.TemporaryDirectory(prefix="twhostneg-") as tmp:
        root = _fixture(tmp)
        path = root / ".codex-plugin" / "plugin.json"
        data = json.loads(read(path))
        data["version"] = "9.9.9"
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        rc, out = py(VALHOSTS, "--root", str(root), "--strict")
        return expect_fail(rc, out, "version")


def c_neg_entry_missing_command():
    with tempfile.TemporaryDirectory(prefix="twhostneg-") as tmp:
        root = _fixture(tmp)
        path = root / "AGENTS.md"
        text = read(path).replace("/tw:verify", "/tw:removed-command", 1)
        path.write_text(text, encoding="utf-8")
        rc, out = py(VALHOSTS, "--root", str(root), "--strict")
        return expect_fail(rc, out, "命令表缺少")


def c_neg_banned_tool():
    with tempfile.TemporaryDirectory(prefix="twhostneg-") as tmp:
        root = _fixture(tmp)
        path = root / "skills" / "verify" / "SKILL.md"
        path.write_text(read(path) + "\n调用 AskUserQuestion 确认。\n", encoding="utf-8")
        rc, out = py(VALHOSTS, "--root", str(root), "--strict")
        return expect_fail(rc, out, "Claude 专属工具名")
