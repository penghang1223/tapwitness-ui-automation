# 阶段 4 源码证据通道 验收样例

示例前端：`frontend-demo/`，含 3 类钩子：

| 钩子 | 位置 | 特性 |
|---|---|---|
| `waybill.list.keyword` | `src/views/WaybillList.vue` | 普通钩子 |
| `waybill.list.submit` | `src/views/WaybillList.vue` | 普通钩子 |
| `waybill.list.empty` | `src/views/WaybillList.vue` | `v-if="total===0"` 条件渲染 |
| `row-<id>` | `src/components/Table.vue` | `v-for` 动态 id，应标「禁用」 |

## 验收步骤

1. 在临时宿主项目写入 profile：

```yaml
frontend:
  root: "<绝对路径>/docs/验收样例/frontend-demo"
  framework: vue2
  route_file: "src/router/index.js"
  component_root: "src/views"
  test_id_attr: "data-testid"
  version_ref: ""
```

2. 执行 `/tw:ui-test-case`，检查 `stage4_plan.md`：
   - 出现「源码索引」节，4 条钩子齐全
   - 动态 `row-<id>` 标「动态 id，禁用」
   - `waybill.list.empty` 标出条件渲染
3. 定位符来源检查：
   - 断言元素必须是 `source+dom`；只写 `source` 应被审查门打回
4. 版本漂移检查：给源码和现场设置一致的非空版本，确认页面范围和渲染状态可比。
   源码仍有 `waybill.list.submit` 而现场 DOM 缺少时应报「疑似版本漂移」并停止。
   若反方向仅在 DOM 中出现，单列未对应项。未锁定版本和条件渲染缺失不能直接推断漂移。
5. 移除 profile 的 `frontend` 块重跑：plan 中不应出现「源码索引」节

新建 Web 试点使用[源码索引比对](../runtime-evidence.md)。主线 4a 和录制 3a 共用此样例，修改配置后应在新任务中验收。
