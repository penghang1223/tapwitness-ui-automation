# 源码证据协议（Source Evidence Protocol v1.0）

> 定位：L0 共用规则，回答「前端/App 源码何时可以当证据、怎么标、怎么判漂移」。
> 栈无关；具体提取方法在域包 `tools/source_index.md`。
> 产物位置仍以 `tw/protocols/dump-artifact-protocol.md` 为准。

## §1 适用范围

阶段 4 的 `4-source` / `4-pre` / `4a-0` 引用本协议；域包声明 `auxiliary.source-index`
后，录制驱动阶段 3 的 `3-pre` 同样适用。未配置 `profile.frontend` 时不启用。

## §2 证据优先级（按维度，不是单一线性序）

| 维度 | 优先级 |
|---|---|
| 业务规则（什么算对） | 用户确认 > KB > 源码实现 > DOM 推断 |
| 字段约束（必填/长度/枚举/格式） | 源码 > DOM |
| 页面结构与定位符 | DOM > 源码 |
| 断言比对文案 | DOM 实际渲染值（源码 i18n 只用于定位） |
| 数据是否落库 | DB > 源码 |

## §3 来源标记

| 标记 | 含义 | 允许范围 |
|---|---|---|
| `source+dom` | 源码候选 + DOM 核实 | 任意 |
| `dom` | 仅 DOM 证据 | 任意 |
| `po-existing` | 存量 PO 复用 | 任意 |
| `source` | 源码候选，未运行时核实 | 仅非断言元素；C 类例外见规则 2 |
| `unverified` | 未核实 | 仅非断言元素 |

规则：

1. 每条定位符必须带一个标记。
2. 断言元素只允许 `source+dom` / `dom` / `po-existing`。**C 类例外**：环境不可达或被预算卡住的 C 类断言，经用户在审查门显式裁决并在 plan 记录「用户裁决放行，阶段 5 运行时核实」后，允许以 `source` 进入实现；无记录或使用 `unverified` 一律打回。
3. `source` 必须写明 `相对路径:行号` 与「阶段 5 重点验证」。

## §4 版本漂移

判据（三条同时成立）：

1. 源码中存在该钩子；
2. DOM 中不存在；
3. 该钩子不在任何 `v-if` / `v-show` 分支内。

处置：停止并报告用户，要求确认部署版本或补充 `profile.frontend.version_ref`；
禁止自动改用语义定位符继续。

`version_ref` 为空：允许继续，但 `4a-0` 的覆盖度冲突裁决前必须先排除漂移。

## §5 降级口径

| 情形 | 行为 |
|---|---|
| 无 `profile.frontend` | 跳过 `4-source`，按 DOM 模式运行 |
| 域包未声明 `auxiliary.source-index` | 同上 |
| 路由解析失败或 `framework: other` | 只做钩子扫描，索引标「路由未解析」 |
| `frontend.root` 不存在 | 停止 |
| conftest 未设置 `testIdAttribute` | 停止并提示修复 |

## §6 安全边界

1. 只读 `frontend.root`，任何阶段不得写入。
2. 索引只允许记录：相对路径、行号、钩子名、组件名、属性值。
3. plan 中来自前端仓库的单段代码块超过 5 行 → 视为搬运，审查门打回。
