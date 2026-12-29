# Web 试点的逐行执行证据

本页适用于 [试点操作手册](runtime-pilot.md)中 `plan.evidence_level=assertions` 的任务。这个字段表示要求的证据层级。质量是否通过另用 `tw_pilot_task validate --require-assertions` 判断。早期试点及从旧任务复制的试点保持 `files`，继续原流程，不补造历史回执。

## 1　先冻结用例和数据计划

主线在阶段 1 写 `stage1_cases.json`，阶段 2 除原有 Markdown 外增加 `stage2_data.json`，阶段 3 写 `stage3_assertions.json`。录制在阶段 2 把数据计划和断言放在 `stage2_cases.json` 的每条用例内。保留原手册的其他字段和证据要求。

- 每条用例填写唯一的 `id`、`title`、`evidence` 和非空字符串数组 `steps`。主线还需 `evidence_level` 为 `confirmed` 或 `inferred`。
- `data_rows` 为对象数组，每行给稳定的字符串 `id`，如 `[{"id":"limit50","size":50},{"id":"over51","size":51}]`。空数组或省略时使用一行 `default`。预期不同的场景按原规范分用例。
- 主线数据文件格式如下面的只读示例，`plans` 的键与用例 ID 严格对应。录制直接把内层对象作为 `cases[].data_plan`。

```json
{
  "plans": {
    "TC01": {"access":"read", "data_source":"本地只读样本", "cleanup":"无写入，无需清理"}
  }
}
```

写入型用例须先验证被测端可见性，再提交计划。准备和清理可用文字或非空步骤数组。以下对象只作字段示例，不能替代实际验证。

```json
{
  "access": "write",
  "data_source": "测试租户的造数接口",
  "precondition_data": "专用测试账号已登录，当前命名空间可写",
  "setup": ["检查归属冲突", "用本轮归属创建测试订单"],
  "isolation_key": "order-{owner}",
  "visibility": "测试租户订单列表可见，已核对返回 ID",
  "verified": true,
  "cleanup": ["以记录 ID 和本轮 owner 为联合条件删除，确认影响行数"]
}
```

`tw_evidence.owner` 由本次运行随机 ID、完整节点、用例和数据行生成。创建时用它替换 `{owner}`，保存到远端可核对的归属字段。清理时读回实际归属，在 `finally` 或 fixture 后置处理中调用 `tw_evidence.cleanup(actual_owner, remove_owned)`。回调接收本轮 owner，必须在服务端或同一事务中同时核对记录 ID 和归属，仅在清理确认成功时返回布尔值 True。每个写入节点汇总一次清理结果。工具拒绝归属不符、未执行或重复清理。若无法隔离，停止写入，保留现场，禁止仅凭业务键删除存量数据。工具无法独立证明回调内部的数据库行为。

## 2　绑定断言和完整 pytest 节点

主线断言有唯一 `id` 和有效 `case_id`。录制按用例内唯一 `id` 关联。每条写 `point` 和 `route`，主线用数组，录制也接受单个字符串。可选 UI、API、DB。缺省覆盖本用例全部数据行，指定 `row_ids` 时须引用已有行，每行至少有一个断言。代码计划提交前完成临时路由核实，关闭 `route_provisional`。更改已确认的预期、断言强度、窗口或路由时停止并重新审核。

主线 4a 或录制 3a 在原计划旁提交 `execution.json`。每个用例数据行恰好对应一个不同的完整 pytest nodeid。使用相对宿主根的路径，参数化测试应显式给定稳定的参数 ID。无数据行可省略 `row_id`。

```json
{
  "nodes": [
    {"case_id":"TC01","row_id":"limit50","nodeid":"tests/test_limit.py::test_limit[limit50]"},
    {"case_id":"TC01","row_id":"over51","nodeid":"tests/test_limit.py::test_limit[over51]"}
  ]
}
```

实现提交时这些文件都须列入 `--test`。使用试点 `run` 启动宿主 pytest，适配器提供 `tw_evidence` fixture。每个目标节点按已批准的规则逐项调用一次。

| 观察方式 | 已批准的断言字段 | 测试层调用 |
|---|---|---|
| 一般检查 | 默认 `observation=check` | `tw_evidence.check("A01", actual == expected)`，结果必须是布尔值 |
| 终态不存在 | `observation=terminal`、`wait_condition` | `tw_evidence.terminal("A02", po.wait_until_loaded, po.has_error)`，完成回调返回 True 后检查存在回调返回 False |
| 整个窗口从未出现 | `observation=never`、正整数 `window_ms` | `tw_evidence.never("A03", po.watch_error, po.submit)`，安装观察器后才触发动作 |

声明 `assertion_type=negative` 时必须选后两种之一。同步 Playwright 的页面对象可在 `watch_error` 中从 `tw_observation` 导入 `watch_test_id` 并返回 `watch_test_id(self._page, "error", "data-testid")`。此观察器检测当前文档中匹配属性的 DOM 节点存在性，保留短暂插入的记录。它不证明 CSS 可见性，不跨导航、iframe 或 Shadow DOM。无法持续观测时不得退化为终点查询。辅助模块随试点适配器加载，普通宿主 pytest 不会自行注册 fixture。

## 3　选配前端源码

开发计划前运行 `tw_pilot_task source-index`。未配置 `frontend` 时继续 DOM 或录制路径。配置时要求真实绝对 `root`。当前静态扫描支持 Vue 的常见懒加载路由及 Vue、HTML 模板。可用 `component_root` 回退，追踪显式 Vue 导入最多两层、总计 20 个文件。自定义 `test_id_attr` 还需在测试根的 `conftest.py` 用字面量设置 `set_test_id_attribute`。静态识别不保证运行时组件透传。

把索引摘要和实际观察的钩子写入 `execution.json` 顶层 `source`，再执行 `tw_pilot_task source-index --compare`。示例使用[仓库样例](验收样例/README.md)，现场记录必须来自真实页面。

```json
{
  "digest": "<source-index 返回的 digest>",
  "version_ref": "<实际部署版本>",
  "comparable": false,
  "dom_hooks": ["waybill.list.keyword", "waybill.list.submit"],
  "used_hooks": ["waybill.list.submit"]
}
```

保留 DOM 中重复的值，`used_hooks` 只列要直接定位的测试属性。动态、多实例、重复或 DOM 未核实的钩子不能直接用。仅在索引完整、部署版本可比且确认页面范围及状态一致后将 `comparable` 置为 true。此时静态唯一且非条件渲染的钩子若在 DOM 缺失，会阻止计划提交。条件缺失、仅 DOM 存在、仅源码存在分列。范围无法对齐时保持 false，交人工核对。

## 4　运行与复查

每次执行在任务 `.runs/<操作号>/` 下保存 `request.json`、`nodes.json`、JUnit 报告和日志。逐节点记录 setup、call、teardown 和回调结果，校验运行 ID 与报告数量。跳过、执行失败、清理失败、缺失节点或断言均无法通过。主线回归仍要跑齐本任务节点。新增的回归文件另受 JUnit 来源和结果检查。

查看 `run_result` 中的 `required_nodes`、`passed_nodes`、`required_assertions`、`passed_assertions`、`missing_nodes`、`missing_assertions`、`missing_cleanup`。节点通过数只描述 pytest 阶段结果，不能替代断言或清理结论。测试实现仍需独立审查，尤其要确认传入的值来自实际业务观察。
