"""Validate the selected legacy slot without requiring future slots to be implemented."""

from pathlib import Path

from .contracts import load_yaml
from .store import is_relative_to, require


def manifest(path):
    return load_yaml(path.read_text(encoding="utf-8"))


def local_file(root, name):
    if not isinstance(name, str) or not name.strip() or Path(name).is_absolute():
        return False
    target = (root / name).resolve()
    return is_relative_to(target, root.resolve()) and target.is_file()


def check_stage(pack_dir, stage, errors, workflow=None):
    if not pack_dir:
        errors.append("请指定激活域包目录")
        return None
    folder = Path(pack_dir).resolve()
    try:
        pack = manifest(folder / "pack.yaml")
        definition = manifest(workflow) if workflow else pack
        entry = definition["stages"][str(stage)]
        require(entry.get("status") == "implemented", f"阶段 {stage} 未实现")
        if workflow:
            require(pack["pack_id"] in definition["applies_to_packs"], "当前域包未接入录制")
            capability = pack.get("auxiliary", {}).get("record", {})
            require(local_file(folder, capability.get("file")), "缺少 auxiliary.record.file")
        field = "pack_path" if workflow else "file"
        target = entry[field]
        require(local_file(folder, target), f"槽位 {stage} {field} 不是域包内文件")
        require((folder / target).read_text(encoding="utf-8").strip(), f"槽位 {stage} 手册内容为空")
        failures = audit_slots(folder, definition, field, {}, only=str(stage))
        require(not failures, "；".join(failures))
        return definition
    except (ValueError, TypeError, OSError, AttributeError, KeyError, RuntimeError) as exc:
        errors.append(f"槽位 {stage} 不可用 {exc}")
        return None


def audit_slots(folder, definition, file_key, artifacts, only=None):
    """Aggregate independent diagnostics. Extra evidence is allowed."""
    errors = []
    outputs = definition.get("artifacts", {})
    stages = definition.get("stages")
    if not isinstance(stages, dict) or not isinstance(outputs, dict):
        return ["stages 和 artifacts 必须是映射"]
    for number, names in enumerate(artifacts.values(), 1):
        row = stages.get(str(number))
        if isinstance(row, dict) and row.get("status") == "stub":
            continue
        declared = outputs.get(str(number))
        if not isinstance(declared, list) or not all(name in declared for name in names):
            errors.append(f"artifacts.{number} 缺少必要产物 {names}")
    for index, item in stages.items():
        if (only and index != only) or not isinstance(item, dict) or item.get("status") == "stub":
            continue
        prefix = f"{folder.name} 槽位 {index}"
        if not local_file(folder, item.get(file_key)):
            errors.append(f"{prefix} {file_key} 不是域包内文件")
        for key in ("references", "substeps"):
            values = item.get(key, [])
            if not isinstance(values, list):
                errors.append(f"{prefix} {key} 必须是路径数组")
                continue
            for path in values:
                if isinstance(path, str) and path.startswith("../../protocols/"):
                    target = path[len("../../protocols/"):]
                    if not local_file(folder.parent.parent / "protocols", target):
                        errors.append(f"{prefix} {key} 不是有效共用协议 {path}")
                elif not local_file(folder, path):
                    errors.append(f"{prefix} {key} 域包引用无效 {path}")
    return errors


def stage_cli(folder, number, workflow=None):
    errors = []
    check_stage(folder, number, errors, workflow)
    for message in errors:
        print("[ERROR]", message)
    if errors:
        return 1
    print(f"PASS：{Path(folder).name} 阶段 {number} 能力已核对")
    return 0
