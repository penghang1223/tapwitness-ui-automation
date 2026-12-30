"""Read-only Web hook candidates. Static source is never runtime proof."""

import ast
import re
from collections import Counter, deque
from html.parser import HTMLParser
from pathlib import Path

from .context import WEB
from .store import digest, inside, is_relative_to, require


class Hooks(HTMLParser):
    VOID = set("area base br col embed hr img input link meta param source track wbr".split())

    def __init__(self, name, attribute):
        super().__init__()
        self.name = name
        self.attribute = attribute
        self.parents = []
        self.hooks = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        parent = self.parents[-1] if self.parents else (None, False, False)
        conditional = parent[1] or any(k in attrs for k in ("v-if", "v-else-if", "v-else", "v-show"))
        repeated = parent[2] or "v-for" in attrs
        if tag not in self.VOID:
            self.parents.append((tag, conditional, repeated))
        for key, value in attrs.items():
            bound = key.startswith((":", "v-bind:"))
            attr = key.split(":", 1)[-1]
            if not value or not (attr == self.attribute or (attr == "id" and bound)):
                continue
            dynamic = bound or "{{" in value
            if dynamic:
                prefix = re.match(r"""['"\x60]([\w.-]*)""", value)
                value = (prefix[1] if prefix else "") + "<id>"
            tag_text = self.get_starttag_text()
            match = re.search(r"\s(" + re.escape(key) + r")\s*=", tag_text, re.I)
            line = self.getpos()[0] + (tag_text.count("\n", 0, match.start(1)) if match else 0)
            self.hooks.append(dict(value=value, file=self.name, line=line,
                                   conditional=conditional, repeated=repeated, dynamic=dynamic,
                                   constraints={k: attrs[k] for k in ("required", "maxlength", "minlength",
                                                                     "pattern") if k in attrs}))

    def handle_endtag(self, tag):
        for i in reversed(range(len(self.parents))):
            if self.parents[i][0] == tag:
                del self.parents[i:]
                return


def custom_attribute(engine, attr):
    base = engine.context.local.get("paths", {}).get("test_root", ".")
    config = inside(engine.root, Path(base) / "conftest.py")
    require(config.is_file(), f"{attr} 需在测试目录 conftest.py 配置 set_test_id_attribute")
    try:
        tree = ast.parse(config.read_text(encoding="utf-8"))
    except SyntaxError as exc:
        raise ValueError("conftest.py 语法错误") from exc
    values = [call.args[0].value for call in ast.walk(tree)
              if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
              and call.func.attr == "set_test_id_attribute" and call.args
              and isinstance(call.args[0], ast.Constant)]
    require(values and all(value == attr for value in values),
            f"conftest.py 未正确设置 set_test_id_attribute({attr})")


def source_index(engine):
    require(engine.context.binding["pack"] == WEB and "source-index" in engine.context.pack["auxiliary"],
            "当前域包不支持源码钩子索引")
    config = engine.context.local.get("frontend")
    if not config:
        return dict(enabled=False, read_only=True, hooks=[])
    attr = config.get("test_id_attr", "data-testid")
    require(isinstance(attr, str) and re.fullmatch("[a-z][a-z0-9_-]*", attr), "test_id_attr 无效")
    if attr != "data-testid":
        custom_attribute(engine, attr)
    root = Path(config["root"])
    require(root.is_absolute() and root.is_dir() and root.resolve() == root, "frontend.root 需要真实绝对目录")
    route = config.get("route_file", "none")
    routes = {}
    if route and route != "none":
        path = inside(root, route)
        if path.is_file():
            routes = dict(re.findall(
                r"""path\s*:\s*['"]([^'"]+)['"][^{}]*?import\(\s*['"]@/([^'"]+\.vue)['"]""",
                path.read_text(encoding="utf-8")))
    if routes:
        entries = [inside(root, "src/" + name) for name in sorted(set(routes.values()))]
    else:
        require(config.get("component_root"), "路由未解析且缺少 component_root")
        folder = inside(root, config["component_root"])
        entries = sorted(p for p in folder.rglob("*") if p.suffix in (".vue", ".html"))
    require(entries, "未找到可索引的 Vue 或 HTML 页面")
    queue = deque((p, 0) for p in entries)
    files, hooks, incomplete = {}, [], False
    while queue:
        path, depth = queue.popleft()
        name = str(path.relative_to(root))
        if name in files:
            continue
        if depth > 2 or len(files) >= 20:
            incomplete = True
            continue
        text = inside(root, name).read_text(encoding="utf-8")
        files[name] = digest(text)
        parser = Hooks(name, attr)
        parser.feed(text)
        parser.close()
        hooks.extend(parser.hooks)
        for dep in re.findall(r"""(?:from\s+|require\(\s*)['"]([^'"]+\.vue)['"]""", text):
            child = root / "src" / dep[2:] if dep.startswith("@/") else path.parent / dep
            child = child.resolve()
            require(is_relative_to(child, root), "前端依赖超出 frontend.root")
            queue.append((child, depth + 1))
    counts = Counter(hook["value"] for hook in hooks)
    for hook in hooks:
        hook["direct"] = not hook["dynamic"] and not hook["repeated"] and counts[hook["value"]] == 1
    version = config.get("version_ref") or None
    return dict(read_only=True, enabled=True, attribute=attr, version_ref=version, routes=routes,
                incomplete=incomplete, hooks=hooks, digest=digest([attr, version, routes, files, hooks]))


def compare(index, source):
    require(isinstance(source, dict) and source.get("digest") == index["digest"],
            "源码证据摘要不符，重新运行 source-index 并核对计划")
    for key in ("dom_hooks", "used_hooks"):
        require(isinstance(source.get(key), list) and all(isinstance(s, str) and s for s in source[key]),
                f"source.{key} 需要钩子数组")
    dom = Counter(source["dom_hooks"])
    static = {h["value"] for h in index["hooks"] if not h["dynamic"]}
    direct = {h["value"] for h in index["hooks"] if h["direct"]}
    conditional = {h["value"] for h in index["hooks"] if h["conditional"] and not h["dynamic"]}
    for value in source["used_hooks"]:
        require(value in direct and dom[value] == 1, f"{value} 动态、重复或缺少 DOM 核实，不可直接使用")
    comparable = bool(index["version_ref"] and source.get("version_ref") == index["version_ref"]
                      and source.get("comparable") is True and not index["incomplete"])
    return dict(source_only=sorted(static - set(dom)), dom_only=sorted(set(dom) - static),
                conditional_missing=sorted(conditional - set(dom)),
                suspected_drift=sorted(direct - conditional - set(dom)) if comparable else [])


def check_source(engine, source):
    result = compare(source_index(engine), source)
    require(not result["suspected_drift"], f"疑似版本漂移 {result['suspected_drift']}")
