#!/usr/bin/env python3
"""报告域包内容缺口；--strict 将质量警告作为失败。"""
import argparse
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[2]
PACKS = ROOT / "tw" / "packs"
HEADINGS = ("目标", "前置输入", "步骤", "产出要求", "审查门判据", "Exit Gate 输入")
PLACEHOLDER = re.compile(r"\b(?:TODO|TBD)\b|待补|占位", re.I)
SECTION = re.compile(r"(?m)^##\s+(.+?)\s*$")
SUBSTEP = re.compile(r"(?m)^###\s+\d+[-.0-9a-zA-Z]*(?:\s|[.、])")


def read_text(path, errors):
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        errors.append("ERROR：无法读取 %s（%s）" % (path, exc))
        return None


def pack_path(pack_dir, value):
    if not isinstance(value, str) or not value or Path(value).is_absolute():
        return None
    try:
        target = (pack_dir / value).resolve()
        target.relative_to(pack_dir.resolve())
        return target
    except (OSError, RuntimeError, ValueError):
        return None


def scan_stage(path, warnings, errors):
    text = read_text(path, errors)
    if text is None:
        return
    rel = path.relative_to(ROOT).as_posix()
    if PLACEHOLDER.search(text):
        warnings.append("WARNING %s：包含待补内容标记" % rel)
    matches = list(SECTION.finditer(text))
    sections = {m.group(1).strip(): text[m.end():matches[i + 1].start() if i + 1 < len(matches) else len(text)]
                for i, m in enumerate(matches)}
    for heading in HEADINGS:
        if heading not in sections:
            warnings.append("WARNING %s：缺少章节 %s" % (rel, heading))
        elif not sections[heading].strip():
            warnings.append("WARNING %s：章节 %s 为空" % (rel, heading))
        elif heading != "审查门判据" and len(re.sub(r"\s+", "", sections[heading])) < 30:
            warnings.append("WARNING %s：章节 %s 内容少于 30 个非空白字符" % (rel, heading))
    steps = sections.get("步骤", "")
    if len(SUBSTEP.findall(steps)) < 3:
        warnings.append("WARNING %s：步骤少于 3 个编号子步骤" % rel)


def scan_pack(pack_dir, warnings, errors, record_workflow):
    try:
        import yaml
    except ImportError:
        errors.append("ERROR：缺少 PyYAML")
        return
    manifest = read_text(pack_dir / "pack.yaml", errors)
    if manifest is None:
        return
    try:
        cfg = yaml.safe_load(manifest)
    except yaml.YAMLError as exc:
        errors.append("ERROR %s：pack.yaml 无法解析（%s）" % (pack_dir.name, exc))
        return
    if not isinstance(cfg, dict) or not isinstance(cfg.get("stages"), dict):
        errors.append("ERROR %s：pack.yaml 顶层或 stages 不是对象" % pack_dir.name)
        return
    applies = record_workflow.get("applies_to_packs", [])
    record_stages = record_workflow.get("stages", {})
    if pack_dir.name in applies:
        for number, slot in record_stages.items():
            if not isinstance(slot, dict) or slot.get("status") != "implemented":
                continue
            path = pack_path(pack_dir, slot.get("pack_path"))
            if path is None:
                errors.append("ERROR %s：录制阶段 %s 文件路径非法" % (pack_dir.name, number))
            else:
                scan_stage(path, warnings, errors)
    implemented = False
    for number in range(1, 9):
        slot = cfg["stages"].get(str(number))
        if not isinstance(slot, dict) or slot.get("status") not in ("implemented", "stub"):
            errors.append("ERROR %s：阶段 %s 状态缺失或非法" % (pack_dir.name, number))
            continue
        if slot["status"] == "stub":
            continue
        implemented = True
        stage_file = slot.get("file")
        if not isinstance(stage_file, str) or not stage_file:
            errors.append("ERROR %s：阶段 %s 缺少 file" % (pack_dir.name, number))
            continue
        path = pack_path(pack_dir, stage_file)
        if path is None:
            errors.append("ERROR %s：阶段 %s 文件超出域包" % (pack_dir.name, number))
            continue
        scan_stage(path, warnings, errors)
        for field in ("references", "substeps"):
            references = slot.get(field, [])
            if not isinstance(references, list):
                errors.append("ERROR %s：阶段 %s %s 不是数组" % (pack_dir.name, number, field))
                continue
            for ref in references:
                if not isinstance(ref, str) or not ref:
                    errors.append("ERROR %s：阶段 %s 引用路径非法" % (pack_dir.name, number))
                    continue
                target = pack_path(pack_dir, ref)
                if target is None:
                    errors.append("ERROR %s：阶段 %s 引用超出域包" % (pack_dir.name, number))
                    continue
                body = read_text(target, errors)
                if body is not None and (not body.strip() or PLACEHOLDER.search(body)):
                    warnings.append("WARNING %s：参考文件为空或包含待补标记：%s" % (pack_dir.name, ref))
    if implemented:
        pitfalls = cfg.get("pitfalls")
        if not isinstance(pitfalls, str) or not pitfalls:
            errors.append("ERROR %s：缺少 pitfalls 文件" % pack_dir.name)
            return
        target = pack_path(pack_dir, pitfalls)
        if target is None:
            errors.append("ERROR %s：pitfalls 路径超出域包" % pack_dir.name)
            return
        text = read_text(target, errors)
        if text is not None:
            rows = [line for line in text.splitlines()
                    if line.startswith("|") and not re.match(r"^\|\s*(?:日期|[-:])", line)]
            if len(rows) < 5:
                warnings.append("WARNING %s：坑点表只有 %s 条数据行，建议补充可追溯案例"
                                % (pack_dir.name, len(rows)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-content", action="store_true", help="检查内容（默认执行）")
    parser.add_argument("--pack", help="只检查指定域包 ID")
    parser.add_argument("--strict", action="store_true", help="质量警告导致失败")
    args = parser.parse_args()
    errors, warnings = [], []
    if args.pack:
        if not re.fullmatch(r"[a-z][a-z0-9-]*", args.pack):
            errors.append("ERROR：域包 ID 非法")
            packs = []
        else:
            packs = [PACKS / args.pack]
    else:
        packs = sorted(path for path in PACKS.iterdir() if path.is_dir() and (path / "pack.yaml").is_file())
        if not packs:
            errors.append("ERROR：没有找到域包")
    record_workflow = {}
    workflow_file = ROOT / "tw" / "workflows" / "record-driven" / "workflow.yaml"
    workflow_text = read_text(workflow_file, errors)
    if workflow_text is not None:
        try:
            import yaml
        except ImportError:
            errors.append("ERROR：缺少 PyYAML")
            return 1
        try:
            record_workflow = yaml.safe_load(workflow_text)
            if (not isinstance(record_workflow, dict)
                    or not isinstance(record_workflow.get("applies_to_packs"), list)
                    or not isinstance(record_workflow.get("stages"), dict)):
                errors.append("ERROR：录制工作流域包或阶段声明非法")
                record_workflow = {}
        except yaml.YAMLError as exc:
            errors.append("ERROR：无法解析录制工作流（%s）" % exc)
            record_workflow = {}
    for pack in packs:
        scan_pack(pack, warnings, errors, record_workflow)
    for line in errors + warnings:
        print(line)
    failed = bool(errors) or (args.strict and bool(warnings))
    print("%s：%d ERROR / %d WARNING" % ("FAIL" if failed else "PASS", len(errors), len(warnings)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
