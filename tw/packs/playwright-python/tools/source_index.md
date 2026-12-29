# 源码索引实现（playwright-python 域）

> 消费方包括主线阶段 4 和录制阶段 3。Web 试点先用 `source-index` 和 `source-index --compare`，参见插件 `docs/runtime-evidence.md`。静态工具只覆盖部分 Vue 与 HTML 写法，其他框架仍需人工核实。
> 采信边界、来源标记、漂移判定见 `tw/protocols/source-evidence-protocol.md`；本文只写做法。

## 0. 前置

- `profile.frontend.root` 存在且为目录；否则停止。
- 钩子属性与项目一致：

```bash
grep -rn "set_test_id_attribute" <profile.paths.test_root>/conftest.py
```

`test_id_attr` 不是 `data-testid` 且未设置 → 停止，提示：
`playwright.selectors.set_test_id_attribute("<attr>")`

## 1. 路由 → 页面组件

| 框架 | 路由写法 | 提取方式 |
|---|---|---|
| Vue2 | `component: () => import('@/views/x.vue')` | 取每个 `path:` 与其后最近的 `component:` |
| Vue3 | `createRouter({ routes: [...] })` | 同上 |
| React | `createBrowserRouter([{ path, element }])` 或 `<Route path element>` | 取 `path:` 与 `element:` / `import` |
| 无路由 | `route_file: none` | 用 `stage1_business.md` 页面流程表的页面名，在 `component_root` 下按文件名相似度匹配；匹配不到标「页面未映射」 |

动态参数（`:id` / `*`）只按路径前缀匹配，不解析参数值。

## 2. 组件追踪

从页面组件按 `import ... from "..."` / `require("...")` 追依赖：深度 ≤ 2，单页文件 ≤ 20。
超出上限：停止追依赖，索引标「依赖未穷尽」。

## 3. 钩子扫描

```bash
rg -n -F -- "$TEST_ID_ATTR" <组件文件>
```

记录钩子值、`相对路径:行号`、所属组件；同时记录上下文中的
`v-if` / `v-show` / `v-for` 与 `:id="'前缀'+变量"`。

判定：

- 同一钩子值出现 ≥2 次 → 标「非唯一」，不得直接 `get_by_test_id`
- 动态拼接 id → 标「动态 id，禁用」
- 钩子在 `v-for` 内 → 标「多实例，需 filter/nth」

## 4. 约束提取

查找 `required`、`maxlength`、`minlength`、`pattern`、`:rules=` / `rules:` 中的枚举与错误提示。
写入索引「备注」列，格式 `约束: required; maxlength=100`（不新增列），供 `4a-0` 的 D 类冲突。

## 5. 写回

在 `stage4_plan.md` 创建或追加：

- 头部：`> 前端根: <root> ｜ 版本: <version_ref 或 未锁定> ｜ 钩子属性: <test_id_attr>`
- `## 源码索引` 表：`页面 | 组件文件 | 钩子/元素 | 条件渲染 | 唯一性 | 备注`

## 6. 停止条件

| 条件 | 动作 |
|---|---|
| `root` 不存在 | 停止 |
| `test_id_attr` 非默认（非 `data-testid`）且 conftest 未设置 `set_test_id_attribute` | 停止 |
| `route_file: none` 且无 `component_root` | 停止 |
| `route_file` 解析失败但 `component_root` 可用 | 只做钩子扫描，索引标「路由未解析」 |
| `framework: other` | 跳过路由解析，只做钩子扫描；索引标「路由未解析」 |
| 单页文件超过 20 | 不停止，标「依赖未穷尽」 |
