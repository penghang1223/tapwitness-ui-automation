# 阶段 3：断言设计（Playwright 域）【强制审查门】

> **L0 协议引用**：本指令实现 `tw/protocols/assertion-protocol.md` 的 Playwright 域版本。
> 栈无关方法论（三维分类、路由规则、两层覆盖模型、等待分离、失败契约、负面断言约束、
> DB 五条纪律、业务封装、排除项、一用例一主断言）**已在 L0 协议中定义**，
> 本文件只写 Playwright 域实现要点与具体语法。执行前先 Read L0 协议。

## 目标
回答"这个功能拿什么证明它对了"：为每个业务验证点指定断言方式与路由（UI/DB/API）。
**先设计后编码——跳过本阶段直接写用例 = 漏断言 + 返工。**

## 前置输入
- **`tw/protocols/assertion-protocol.md`（L0 断言协议，栈无关方法论基准）**
- stage1_business.md（业务规则 → 断言映射的输入）
- **stage1_cases.json（逐用例设计断言**：每条断言挂到 `case_id` 对应的用例下；每条用例至少一条断言）
- stage2_data.md（用什么数据验证）
- `profile.data_layer.db_assert_channel`（DB 断言通道）

---

## 步骤
按以下维度逐条选择证据通道、判定时点和失败处理。

## 1. 断言三维分类（L0 协议 §1）

按 L0 协议 §1 的三个维度为每条断言标注：**验证层次 × 严重级别 × 执行强度**。
详细定义与对照表见 L0 协议 §1.1-§1.4。

Playwright 域实现要点：

| 维度 | Playwright 实现 |
|---|---|
| 页面级 | `expect(page).to_have_url(...)` / `expect(page).to_have_title(...)` |
| 元素级 | `expect(locator).to_be_visible()` / `to_have_text()` / `to_have_attribute()` |
| 数据级 | 走 profile 的 `db_assert_channel`（项目封装类/MCP）；SQL 断言具体字段值 |
| 业务级 | 组合断言封装为 `assert_task_book_submitted()` 式业务方法 |
| 时序级 | toast/loading 断言：短超时（≤5s），失败不阻塞 |

## 2. 两层覆盖模型（L0 协议 §3）

### 第一层：操作类型

| 操作类型 | 必验项 |
|---|---|
| 创建 | 提交成功提示（UI）+ 列表可查（UI）+ DB 落库字段正确（DB） |
| 读取/查询 | 条件命中（UI）+ 空结果提示（UI）+ 分页/总数（UI） |
| 更新 | 修改后回显（UI）+ DB 字段变更（DB）+ 修改时间/人（DB） |
| 删除 | 列表消失（UI）+ DB 软删标记/物理删除（DB）+ 关联数据处理（DB） |
| 状态流转 | 状态字段变更（UI+DB）+ 非法流转被拦截（UI 报错提示） |

### 第二层：交互形态

按 feature 实际涉及的形态勾选，不涉及的不写：

| 交互形态 | 典型 Playwright 断言 |
|---|---|
| 导航/路由 | `expect(page).to_have_url(re.compile(...))`、面包屑文本、菜单 class 含 active |
| 表单/输入 | 必填校验提示、格式校验报错、字段联动、`expect(loc).to_be_disabled()` |
| 列表/表格 | 排序（比较首行值）、筛选组合、分页 `to_contain_text("共 N 条")`、空态文案、加载态 skeleton |
| 纯前端交互 | 折叠 `to_be_hidden()`、tab 切换 `to_have_attribute("aria-selected")`、弹窗层级 |
| 权限/角色 | 不同角色可见性 `to_be_visible()` / `to_be_hidden()`、越权访问被拦跳转 |
| 异常/容错 | 网络失败提示、会话过期跳转登录页、重复提交幂等、超时 |

## 3. 路由规则（L0 协议 §2）

**核心原则：验证目标决定路由，关键业务结果多路由并举。**
UI / DB / API 验证的是不同事实，不可互相替代。详见 L0 协议 §2.1-§2.3。

Playwright 域路由实现：

| 路由 | 适用 | Playwright 实现 |
|---|---|---|
| **UI** | 用户可见的呈现/交互反馈 | `expect(locator).to_have_text(...)`；`to_be_visible()`；提示文案断言 |
| **DB** | 落库正确性（UI 看不全/看不准） | profile 的 `db_assert_channel`（项目封装类/MCP）；SQL 断言具体字段值 |
| **API** | 后端状态但 UI 无呈现 | `requests` / `httpx` 调接口断言响应；或项目 API 封装 |

**UI + DB 双断言**（关键业务结果强制）：任务书提交/安保检查单提交/状态流转等关键操作
必须同时走 UI 和 DB 路由——单 UI 断言会漏掉"前端提示成功但后端没落库"。

多路由断言在 `stage3_assertions.json` 的 `route` 字段写数组 `["UI", "DB"]`。
**`route_provisional` 默认 `true`**：阶段 3 还没核实 DOM，路由选择是基于业务逻辑的判断；
阶段 4 DOM 冲突对照时允许修订路由（不只是修订 selector）。

## 4. 业务规则 → 断言映射 4 步法
1. 从 stage1 列出全部业务规则（字段约束/状态规则/权限规则）
2. 每条规则问：违反时系统应有什么表现？（UI 报错？拒绝提交？数据不变？）
3. 为每个表现指定路由与断言语句草稿，标注三维分类
4. 补负面/边界断言：非法输入被拦、边界值、重复提交幂等

## 5. 等待与断言分离（L0 协议 §4，硬约束）

每条断言必须声明 `wait_condition` + `timeout_ms`。断言函数自身不得包含等待。`sleep` 全框架禁止。

```
# ✅ 等待与断言分离
page.wait_for_selector(".toast", state="visible", timeout=5000)
expect(page.locator(".toast")).to_have_text("保存成功")

# ✅ 或用 expect 内置等待（Playwright 原生能力，算一步）
expect(page.locator(".toast")).to_be_visible(timeout=5000)
expect(page.locator(".toast")).to_have_text("保存成功")
```

不分离的后果：失败时分不清是超时（环境/定位问题）还是值不对（产品缺陷）——
这是两类完全不同的缺陷，阶段 5 探查-修复需要这个二分。

## 6. Playwright 断言语法要点 + 失败契约（L0 协议 §5）

- 遵循 **profile 项目约定的断言风格**（原生 Playwright expect / 项目自定义断言类 / allure.step）
- 断言失败信息必须符合 L0 协议 §5 的统一契约（`[ASSERT-FAIL]` 格式）
- 异步页面：断言前先显式等待（`expect(...).to_be_visible()`），禁 `time.sleep` 硬等
- 表格截断场景：改断言详情/DB（见 pitfalls.md）

每条断言失败必须输出：

```
[ASSERT-FAIL] <id> <point>
  用例: <case_id>（<用例名>）
  路由: <route>
  期望: <expected>
  实际: <actual>
  等待: 已等待 <timeout_ms>ms，<wait_condition_result>
  页面: <page.url>
  现场: screenshot://<path>  dom://<path>
  归因预设: <PRODUCT | SCRIPT | ENV | DATA | FLAKY>
```

Playwright 项目实现：在 Page Object 的断言方法或 conftest 的 `pytest_runtest_makereport`
hook 中统一输出此格式。

## 7. DB 断言纪律（L0 协议 §7 + Playwright 域三步走）

**三步走，缺一步都可能写成"对着别的表断言"的假绿**：

- ⚠️ **第 1 步·先定位表（表名从哪来）**：「项目数据层封装（如 `XxxRepo`）里没有该模块的表」
  **≠「库里没有」**——封装只覆盖存量用例用过的表，新模块的表必然不在其中。
  **禁止以此为由放弃 DB 断言**（退回 `pytest.skip` + TODO）。三路检索（MySQL）：
  1. **按表名**：`SELECT TABLE_NAME, TABLE_COMMENT FROM information_schema.TABLES WHERE TABLE_SCHEMA='<库>' AND TABLE_NAME LIKE '%关键词%'`
  2. **按列名**：`... FROM information_schema.COLUMNS WHERE TABLE_SCHEMA='<库>' AND COLUMN_NAME LIKE '%关键词%'`
  3. **按列注释**：`... WHERE COLUMN_COMMENT REGEXP '告警|阈值|报文|收报人|发报'`
     —— **中文列注释往往是最快的一路**（实测靠它一次命中目标表）
  三路都查不到时，**第一假设是"库选错了"**（微前端项目主应用/微应用各有自己的库，
  见 element_ui_patterns.md §4 P9d「数据层变体」），而不是"表不存在"。
- ⚠️ **第 2 步·再 DESCRIBE 确认字段名**：新模块的表结构可能与旧模块不同，勿按旧模块猜测字段
- ⚠️ **第 3 步·最后做闭环验证**：**表名/列注释/数据分布吻合 ≠ 同一份数据**——同名同结构的
  另一张表可能存在于另一个库（实测 `demosit` 与 `demouat` 各一张同名表）。静态吻合只算**候选**：
  新增一条记录后，用刚写入的业务键（如航班号）在候选表里**查得到**，才可写进 `impl`；
  闭环不通过 → 回第 1 步换库找；仍找不到则如实标注「库不可达/未定位」，
  **禁止按候选表硬写断言**
- ⚠️ **不假设状态枚举值**：业务可能用不同字段（如 `active_flag` vs `status`）或不同值
  （如 0 表示停用而非 2）标记状态
- ✅ 正确做法：先查一次实际落库值（`SELECT status, active_flag FROM xxx LIMIT 1`），
  再设计断言；UI 断言状态显示文本 + DB 断言实际字段值

L0 协议 §7 的**数据依赖声明**（`depends_on`）、**软删/硬删判定**（查 `deleted_at` 而非
`count=0`）、**时间字段区间断言**（`[t0, t1]` 而非等值）同样强制。

## 8. 断言封装为业务语义方法（L0 协议 §8，硬约束）

用例中禁止裸写 locator 断言：

```python
# ❌ 不允许
assert page.locator("#balance").inner_text() == "..."

# ✅ 允许（断言封装成业务语义，定位符变更只改一处）
post_flight_book.assert_status_is("已提交")
security_check.assert_edit_hidden_for_fo()
```

方法名与 `stage3_assertions.json` 的 `impl` 语义对应——方便阶段 4 逐条对账。

## 9. impl 粒度纪律（防猜测）

`stage3_assertions.json` 的 `impl` 只写**验证语义 + 路由**（如"断言新记录出现在结果表格"）。
具体 selector / 提示文案 class 名（如 `.el-message:has-text(...)`）**不在本阶段定稿**——
本阶段通常还没有真实 DOM，写了就是猜测；统一标注「待 stage4 DOM 核实」——阶段 4 分级采集/复用
真实 DOM 后逐条对照修订（见 stage4_case_dev.md「DOM 冲突修订表」），阶段 4 未采集的页面
由阶段 5 修复循环按需采集单页后定稿（见 stage5_verify.md 探查-修复循环）。

**route 字段同理**：`route_provisional: true`（默认）——阶段 3 路由选择是基于业务逻辑的判断，
阶段 4 DOM 核实后若路由不可行，在「DOM 冲突修订表」中同步修订 route 字段（不只是修订 impl）。

例外：Playwright MCP 或 page_cache 已可用时，可当场核实断言对象（提示文案、状态文本、DOM 结构
实际值）后写实并标注来源——与 DB 断言"先 DESCRIBE"是同一条纪律。

## 10. 负面断言约束（L0 协议 §6）

```python
def test_submit_disabled(form_page):
    assert form_page.submit_disabled(), "未填必填项时提交按钮应禁用"
```

对“不出现”先确认时间语义。完成后不存在用 `observation=terminal` 并填写 `wait_condition`。整个窗口从未出现用 `observation=never` 和正整数 `window_ms`，先装观察器再触发，保留闪现记录。无法采集时停止。负向预期不自动降低失败强度。试点示例见 `tw/protocols/assertion-protocol.md` §6。

## 11. 排除项（L0 协议 §9）

以下内容**明确不纳入本阶段断言设计**：

- ❌ 颜色/字号/对齐/间距/布局 → 走独立视觉回归套件
- ❌ 动画时长/绝对像素坐标
- ❌ 第三方系统的展示细节
- ✅ 业务规则依赖视觉时（如"超时后按钮变灰"）→ 用
  `expect(loc).to_have_attribute("disabled", "true")`，不用截图对比

## 产出要求

### stage3_assertions.md（人读）

```markdown
# <feature> 断言设计

## 覆盖分析
### 第一层：操作类型（逐项列出本 feature 涉及的操作）
### 第二层：交互形态（按实际涉及的形态勾选）

## 断言分类一览（三维交叉表）
| 用例 | # | 验证点 | 路由 | 层次 | 级别 | 强度 | 超时(ms) | 等待条件 |

## 断言清单（按用例分组）
| 用例 | # | 验证点 | 路由 | 断言方式 | 数据来源 |
## 业务规则映射（规则 → 断言 #）
## 负面/边界断言
```

### stage3_assertions.json（机器读，阶段 4 逐条实现）

```json
{
  "feature": "<feature>",
  "protocol_version": "1.0",
  "assertions": [
    {
      "id": "A-001",
      "case_id": "TC01",
      "point": "提交后列表可查",
      "route": ["UI"],
      "route_provisional": true,
      "severity": "A",
      "assertion_type": "hard",
      "timeout_ms": 5000,
      "wait_condition": "toast_visible",
      "depends_on": ["data.default_account"],
      "evidence": "KB:post-flight §5",
      "impl": "断言新记录出现在结果表格（待 stage4 DOM 核实）",
      "selector_source": null,
      "stage4_implemented": false
    },
    {
      "id": "A-002",
      "case_id": "TC01",
      "point": "DB 落库状态字段",
      "route": ["DB"],
      "route_provisional": true,
      "severity": "A",
      "assertion_type": "hard",
      "timeout_ms": 3000,
      "wait_condition": "none",
      "depends_on": ["data.default_account"],
      "evidence": null,
      "impl": "SELECT status, active_flag FROM xxx WHERE id=?",
      "selector_source": null,
      "stage4_implemented": false
    }
  ]
}
```

### JSON 字段说明

| 字段 | 必填 | 说明 |
|---|---|---|
| `id` | 是 | 唯一标识（A-001, A-002, ...） |
| `case_id` | 是 | 对应 `stage1_cases.json` 的 `cases[].id`；每条用例至少一条断言 |
| `point` | 是 | 验证点（业务语言） |
| `route` | 是 | **数组**：`["UI"]` / `["DB"]` / `["API"]` / `["UI", "DB"]`（多路由并举） |
| `route_provisional` | 是 | 默认 `true`；阶段 4 DOM 核实后可改 `false`；若路由修订则记入 plan 冲突表 |
| `severity` | 是 | `A`（阻塞）/ `B`（功能）/ `C`（提示） |
| `assertion_type` | 是 | `hard` / `soft` / `negative` / `conditional` |
| `timeout_ms` | 是 | 等待超时（毫秒） |
| `wait_condition` | 是 | `toast_visible` / `element_present` / `url_contains` / `none` 等 |
| `depends_on` | 否 | 数据依赖声明（对应 stage2 数据工厂标识） |
| `evidence` | 否 | 断言依据来源（KB 规则编号 / 录制工作流三元组） |
| `impl` | 是 | 验证语义 + 路由（不写 selector，阶段 4 DOM 核实后定稿） |
| `selector_source` | 否 | 阶段 4 回填：`page_cache/xxx#L42` / `存量PO xxx#L15` / `null`（C 类延后） |
| `stage4_implemented` | 是 | 阶段 4 逐条标记实现状态 |

## 审查门判据（强制，L0 协议 + 域包补充）

写完两份产出 → **暂停**，请用户审查：

1. 覆盖是否全（按 `stage1_cases.json` 逐用例核对，每条用例至少一条断言）
2. 路由是否合理（`route_provisional` 默认 true，阶段 4 可修订）
3. 严重级别与执行强度是否恰当（A/B/C × hard/soft/negative）
4. 等待策略是否声明（每条断言 `wait_condition` + `timeout_ms`）
5. 有无过度断言（视觉断言排除、第三方系统细节排除）
6. 关键业务结果是否多路由并举（任务书提交/安保检查单提交/状态流转 → UI+DB 双断言）

用户确认前不得进入阶段 4。

## Exit Gate 输入
- 产出物：stage3_assertions.md + stage3_assertions.json
- human_intervention 重点：审查门中用户的修正必须记 true + note
