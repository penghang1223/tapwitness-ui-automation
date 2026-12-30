"""Resolve a host binding without running commands or exposing project secrets."""

import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from .contracts import load_yaml
from .store import Conflict, digest, inside, is_relative_to, read_json, require

# Compatibility level implemented by this resolver. Independent of the plugin release.
CORE_VERSION = "1.5.0"
PROFILE_SCHEMA = 1
WEB = "playwright-python"
LOCAL = ("paths", "run", "data_layer", "frontend")
SHARED = ("kb", "external_sync", "feedback_channel")
MODES = ("manual", "semi-auto", "full-auto")


def version(value, field):
    require(isinstance(value, str) and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", value),
            f"{field} 应为三段数字版本")
    return tuple(int(part) for part in value.split("."))


def check_version(manifest, label):
    version(manifest.get("version"), f"{label}.version")
    minimum = manifest.get("min_core_version")
    require(version(CORE_VERSION, "core") >= version(minimum, f"{label}.min_core_version"),
            f"{label} 要求内核至少 {minimum}，当前 {CORE_VERSION}")


def frontmatter(path):
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)", text, re.S)
    require(match, f"{path.name} 缺少 YAML 头")
    try:
        config = load_yaml(match[1])
    except ValueError as exc:
        raise ValueError(f"{path.name}: {exc}") from exc
    schema = config.get("profile_schema", PROFILE_SCHEMA)
    require(type(schema) is int and schema == PROFILE_SCHEMA, f"{path.name}: 不支持的 profile_schema")
    return config, digest(match[1])


def choose(value, candidates, field):
    require(candidates and all(isinstance(v, str) and v.strip() for v in candidates),
            f"{field} 选项无效")
    if value is None and len(candidates) == 1:
        return next(iter(candidates))
    require(value in candidates, f"请明确 --{field}，可选值为 {', '.join(candidates)}")
    return value


def pack_info(tw, name):
    require(isinstance(name, str) and re.fullmatch(r"[\w-]+", name), "非法 pack 标识")
    path = inside(tw, f"packs/{name}/pack.yaml")
    require(path.is_file(), f"找不到域包 {name}")
    pack = load_yaml(path.read_text(encoding="utf-8"))
    require(pack.get("pack_id") == name, f"{name} 的 pack_id 与目录不符")
    version(pack.get("version"), f"{name}.version")
    version(pack.get("min_core_version"), f"{name}.min_core_version")
    tech = pack.get("tech")
    require(isinstance(tech, dict) and isinstance(tech.get("platforms"), list)
            and tech["platforms"], f"{name} 缺 tech.platforms")
    return pack


def select_pack(tw, local, requested):
    default = local.get("pack")
    base = pack_info(tw, default)
    platforms = local.get("platforms", base["tech"]["platforms"])
    mapping = local.get("pack_by_platform", {})
    require(isinstance(platforms, list) and all(isinstance(x, str) for x in platforms)
            and len(platforms) == len(set(platforms)), "platforms 应为不重复的字符串数组")
    require(isinstance(mapping, dict), "pack_by_platform 必须是映射")
    if len(platforms) > 1 or mapping:
        require(set(mapping) == set(platforms) and default in mapping.values(),
                "pack_by_platform 必须覆盖全部平台并包含默认包")
    platform = choose(requested, platforms, "platform")
    selected = None
    for key in platforms:
        name = mapping.get(key, default)
        pack = base if name == default else pack_info(tw, name)
        # Some existing profiles use a driver-qualified name, e.g. android-appium.
        require(key in pack["tech"]["platforms"] or key == name,
                f"平台 {key} 与域包 {name} 不匹配")
        if key == platform:
            selected = pack
    check_version(selected, selected["pack_id"])
    return platform, selected


def validate_slots(definition, count, file_key, allow_stub=False):
    stages = definition.get("stages")
    outputs = definition.get("artifacts")
    keys = {str(i) for i in range(1, count + 1)}
    require(isinstance(stages, dict) and set(stages) == keys, "stages 槽位不完整")
    require(isinstance(outputs, dict) and not set(outputs) - keys, "artifacts 阶段号无效")
    seen = set()
    for n, entry in stages.items():
        require(isinstance(entry, dict), f"stages.{n} 应为对象")
        if allow_stub and entry.get("status") == "stub":
            continue
        require(entry.get("status") == "implemented", f"stages.{n} 尚未实现")
        for field in ("command", file_key):
            value = entry.get(field)
            require(isinstance(value, str) and value.strip(), f"stages.{n}.{field} 缺失")
        for field in ("references", "substeps"):
            values = entry.get(field, [])
            require(isinstance(values, list) and all(isinstance(v, str) and v for v in values),
                    f"stages.{n}.{field} 无效")
        files = outputs.get(n)
        require(isinstance(files, list) and files, f"artifacts.{n} 须为非空清单")
        for name in files:
            require(isinstance(name, str) and name.strip() and Path(name).name == name
                    and name not in seen and not name.startswith(".") and "\\" not in name,
                    f"artifacts.{n} 文件名重复或无效")
            seen.add(name)


def validate_references(tw, pack, definition, file_key):
    folder = tw / "packs" / pack["pack_id"]
    for n, entry in definition["stages"].items():
        for name in [entry[file_key], *entry.get("references", []), *entry.get("substeps", [])]:
            target = (folder / name).resolve()
            require(not Path(name).is_absolute() and is_relative_to(target, tw) and target.is_file(),
                    f"stages.{n} 引用不可用: {name}")


@dataclass
class Context:
    binding: dict
    versions: dict
    sources: dict
    fingerprint: str
    previous_digest: str
    pack: dict
    definition: dict
    local: dict
    allowed_modes: list

    def public(self):
        return dict(binding=self.binding, versions=self.versions, sources=self.sources,
                    execution="pytest" if self.binding["pack"] == WEB else "contract_only",
                    device_verified=False, recording=self.binding["pack"] == WEB and
                    "record" in self.pack.get("auxiliary", {}),
                    pilot_modes=self.allowed_modes, capabilities=sorted(self.pack.get("auxiliary", {})))

    def allow_init(self, mode, record):
        require(mode in self.allowed_modes, f"未开放该试点组合: {self.binding['pack']} / {mode}")
        if record:
            url = self.local.get("run", {}).get("base_url")
            require(isinstance(url, str) and urlsplit(url).scheme in ("http", "https")
                    and urlsplit(url).hostname and "<" not in url, "录制新任务须配置有效的 run.base_url")

    def check_tests(self, root, tests):
        """A test path is project-relative even when the profile lives in profiles/."""
        configured = self.local.get("paths", {}).get("test_root")
        if configured is None:
            require(not self.binding["subsystem"], "多子系统试点需声明 paths.test_root")
            return
        require(isinstance(configured, str) and configured.strip() and "<" not in configured,
                "paths.test_root 须为有效测试目录")
        test_root = (root / configured).resolve()
        require(is_relative_to(test_root, root), "paths.test_root 超出项目目录")
        for name in tests:
            require(is_relative_to(inside(root, name), test_root),
                    f"{name} 不属于已绑定的 paths.test_root")


def resolve(tw, profile_path, policy, state=None, subsystem=None, platform=None):
    state = state or {}
    meta = state.get("_tw", {})
    require(isinstance(meta, dict), "任务扩展字段无效")
    saved = meta.get("binding", state)
    require(isinstance(saved, dict), "任务绑定无效")
    for field, value in (("subsystem", subsystem), ("platform", platform)):
        if value is not None and field in saved and saved[field] != value:
            raise Conflict(f"{field} 与已保存绑定不符，禁止切换")
    subsystem = saved.get("subsystem", subsystem)
    platform = saved.get("platform", platform)
    root, previous_digest = frontmatter(profile_path)
    registry = root.get("subsystems", {})
    require(isinstance(registry, dict), "subsystems 应为映射")
    local, source = root, profile_path.name
    if registry:
        if "pack" in root:
            pack_info(tw, root["pack"])
        subsystem = choose(subsystem, registry, "subsystem")
        info = registry[subsystem]
        require(isinstance(info, dict) and isinstance(info.get("profile"), str),
                f"subsystems.{subsystem}.profile 缺失")
        source = info["profile"]
        path = inside(profile_path.parent, source)
        require(path.suffix == ".md" and is_relative_to(path, profile_path.parent / "profiles"),
                "子配置必须位于 profiles/ 下")
        local, _ = frontmatter(path)
        require(local.get("subsystem") == subsystem and local.get("pack") == info.get("pack"),
                f"{source} 与根注册表的 subsystem 或 pack 冲突")
    else:
        require(subsystem is None, "单栈项目不能指定子系统")
    for field in LOCAL:
        require(isinstance(local.get(field, {}), dict), f"{source}: {field} 须为映射")
    platform, pack = select_pack(tw, local, platform)
    name = pack["pack_id"]
    binding = dict(subsystem=subsystem, platform=platform, pack=name)
    if "pack" in saved and saved["pack"] != name:
        raise Conflict("任务绑定的域包与当前配置不符，请确认归属后再继续")
    if "binding" in meta and binding != saved:
        raise Conflict("配置已重新指向其他域包或平台，拒绝自动切换")
    definition, workflow_version = policy.definition(tw, pack)
    plugin = read_json(tw.parent / ".claude-plugin/plugin.json")["version"]
    version(plugin, "plugin_version")
    versions = dict(plugin_version=plugin, core_version=CORE_VERSION, workflow_version=workflow_version,
                    pack_version=pack["version"], profile_schema=PROFILE_SCHEMA,
                    contract_digest=digest([pack, definition]))
    legacy = root.get("core_version")
    if legacy is not None:
        version(legacy, "profile.core_version")
        versions["legacy_core_declaration"] = legacy
    sources = {field: source for field in ("pack", *LOCAL) if field in local}
    sources.update({field: profile_path.name for field in SHARED if field in root})
    # Bind effective inputs only. Changes to another subsystem or the rollout switch
    # must not reconfigure an in-flight task. Do not serialize credential values.
    config = {field: local[field] for field in LOCAL if field in local}
    config.update({field: root[field] for field in SHARED if field in root})
    fingerprint = digest([binding, sources, config])
    switch = root.get("pilot_modes", {})
    require(isinstance(switch, dict), "pilot_modes 应为映射")
    for key, modes in switch.items():
        require(key in ("8-stage", "record-driven") and isinstance(modes, list)
                and all(mode in MODES for mode in modes), "pilot_modes 工作流或模式无效")
    allowed = list(switch.get(policy.ID, MODES)) if name == WEB else []
    return Context(binding, versions, sources, fingerprint, previous_digest, pack, definition, local, allowed)
