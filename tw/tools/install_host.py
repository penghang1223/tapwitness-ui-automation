#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 TW 技能安装到宿主的技能目录（符号链接，保留 ../../tw 解析）。

对每个宿主：
  <skills_dir>/<skill>  ->  <仓库根>/skills/<skill>
  <skills_dir>/../tw     ->  <仓库根>/tw

第二组链接保证 skill 正文里的“上两级 tw/”在任何宿主目录下都能解析：
  名义路径 <skills_dir>/<skill>/SKILL.md 的上两级是 <skills_dir>/..，
  因此 <skills_dir>/../tw 必须存在。

用法：
  python3 tw/tools/install_host.py --list
  python3 tw/tools/install_host.py --host codex
  python3 tw/tools/install_host.py --host codex,gemini --check
  python3 tw/tools/install_host.py --host codex --uninstall
  python3 tw/tools/install_host.py --host codex --skills-dir /tmp/skills  # 测试/自定义
"""

import argparse
import os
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


def load_hosts(root):
    data = host_common.load_yaml_dict(Path(root) / host_common.REGISTRY)
    result = {}
    for host in data.get("hosts") or []:
        if isinstance(host, dict) and host.get("id"):
            result[str(host["id"])] = host
    return result


def skill_dirs(source):
    base = Path(source) / "skills"
    return sorted([p for p in base.iterdir() if p.is_dir() and (p / "SKILL.md").exists()])


def same_target(link, target):
    try:
        return Path(os.path.realpath(str(link))) == Path(os.path.realpath(str(target)))
    except OSError:
        return False


def ensure_link(link, target, force, errors, dry_run):
    link = Path(link)
    target = Path(target)
    if link.is_symlink():
        if same_target(link, target):
            return False
        if not force:
            errors.append("已存在且指向别处：%s" % link)
            return False
        if not dry_run:
            link.unlink()
    elif link.exists():
        errors.append("已存在真实文件/目录，拒绝覆盖：%s" % link)
        return False
    if dry_run:
        print("  将创建链接 %s -> %s" % (link, target))
        return True
    try:
        os.symlink(str(target), str(link), target_is_directory=True)
    except OSError as exc:
        errors.append("无法创建符号链接 %s -> %s（%s）；Windows 请开启开发者模式或手工复制" %
                      (link, target, exc))
        return False
    return True


def remove_link(link, source, errors, dry_run):
    link = Path(link)
    if not link.is_symlink():
        if link.exists():
            errors.append("不是符号链接，拒绝删除：%s" % link)
        return False
    target = Path(os.path.realpath(str(link)))
    source = Path(os.path.realpath(str(source)))
    if source not in target.parents and target != source:
        errors.append("链接不指向本仓库，拒绝删除：%s -> %s" % (link, target))
        return False
    if not dry_run:
        link.unlink()
    return True


def check_host(host_id, skills_dir, source, errors):
    skills = skill_dirs(source)
    ok_skills = 0
    for skill in skills:
        link = skills_dir / skill.name
        if not link.is_symlink() or not same_target(link, skill):
            errors.append("%s：技能链接缺失或漂移 %s" % (host_id, link))
        else:
            ok_skills += 1
    plugin_link = skills_dir.parent / "tw"
    plugin_ok = plugin_link.is_symlink() and same_target(plugin_link, Path(source) / "tw")
    if not plugin_ok:
        errors.append("%s：tw 根链接缺失或漂移 %s" % (host_id, plugin_link))
    return ok_skills, plugin_ok


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host", help="逗号分隔的宿主 id，例如 codex,gemini")
    ap.add_argument("--list", action="store_true", help="列出可安装宿主")
    ap.add_argument("--source", default=str(TOOL_ROOT), help="TW 仓库根（默认本仓库）")
    ap.add_argument("--skills-dir", help="覆盖宿主的技能目录（测试或自定义安装）")
    ap.add_argument("--check", action="store_true", help="只检查链接，不写入")
    ap.add_argument("--uninstall", action="store_true", help="移除本仓库创建的链接")
    ap.add_argument("--dry-run", action="store_true", help="只打印计划")
    ap.add_argument("--force", action="store_true", help="覆盖指向别处的已有链接")
    args = ap.parse_args()

    source = Path(args.source).expanduser().resolve()
    if not (source / "skills").is_dir() or not (source / "tw").is_dir():
        print("ERROR：--source 不是 TW 仓库根：%s" % source)
        return 1
    hosts = load_hosts(source)

    if args.list:
        print("可安装宿主（skills_dir 非空）：")
        for host_id in sorted(hosts):
            host = hosts[host_id]
            if host.get("skills_dir"):
                print("  %-14s %s" % (host_id, host.get("skills_dir")))
        return 0

    if not args.host:
        print("ERROR：需要 --host 或 --list")
        return 1
    requested = [item.strip() for item in args.host.split(",") if item.strip()]
    unknown = [item for item in requested if item not in hosts]
    if unknown:
        print("ERROR：未知宿主 %s（用 --list 查看）" % unknown)
        return 1

    errors = []
    total = 0
    for host_id in requested:
        host = hosts[host_id]
        override = args.skills_dir or host.get("skills_dir")
        if not override:
            print("SKIP：%s 未登记稳定技能目录；使用 AGENTS.md/插件清单，或传 --skills-dir" % host_id)
            continue
        skills_dir = Path(override).expanduser().resolve()
        if not args.check and not args.uninstall and not args.dry_run:
            skills_dir.mkdir(parents=True, exist_ok=True)
        if args.check:
            ok_skills, plugin_ok = check_host(host_id, skills_dir, source, errors)
            total += ok_skills + (1 if plugin_ok else 0)
            print("检查 %s：%d/%d 个技能链接%s" %
                  (host_id, ok_skills, len(skill_dirs(source)),
                   " + tw 根" if plugin_ok else "，tw 根缺失"))
            continue
        if args.uninstall:
            removed = 0
            for skill in skill_dirs(source):
                if remove_link(skills_dir / skill.name, source, errors, args.dry_run):
                    removed += 1
            if remove_link(skills_dir.parent / "tw", source, errors, args.dry_run):
                removed += 1
            total += removed
            print("卸载 %s：%d 个链接" % (host_id, removed))
            continue
        created = 0
        for skill in skill_dirs(source):
            if ensure_link(skills_dir / skill.name, skill, args.force, errors, args.dry_run):
                created += 1
        if ensure_link(skills_dir.parent / "tw", source / "tw",
                       args.force, errors, args.dry_run):
            created += 1
        total += created
        print("安装 %s：%d 个新链接（%s）" % (host_id, created, skills_dir))

    if errors:
        print("FAIL：%d 个问题" % len(errors))
        for error in errors:
            print("  ✗ " + error)
        return 1
    print("PASS：%s完成，共 %d 个链接" %
          ("检查" if args.check else ("卸载" if args.uninstall else "安装"), total))
    print("提示：宿主项目还需运行 gen_host_entry.py 写入 AGENTS.md / CLAUDE.md。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
