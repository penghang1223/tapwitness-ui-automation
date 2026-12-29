# Assertion Protocol（断言协议 v1.0）

> TW 框架的断言设计 L0 规范。所有域包（playwright/ios-appium/android-appium/android-airtest）
> 的阶段 3 指令**必须引用本协议作为栈无关方法论基准**。域包 `stage3_assertion.md`
> 负责补充技术栈实现要点（具体等待 API、定位符写法），不重复本协议中已定义的规则。

---

## 1. 断言的三个维度

每个断言必须三维定位（验证层次 × 严重级别 × 执行强度），缺一不可。
禁止只用 `hard` / `soft` 一个维度分类。

### 1.1 维度 1：验证层次（断言落在哪一层）

| 层次 | 断言对象 | 典型内容 | 稳定性 |
|---|---|---|---|
| **页面级** | 浏览器/App 状态 | URL、title、重定向、弹窗数量、Activity | 高 |
| **元素级** | DOM/控件状态 | 存在/可见/可点击/选中/disabled、text、attribute、value | 中 |
| **数据级** | 后端状态 | DB 记录、接口响应、缓存、消息队列 | 高 |
| **业务级** | 端到端结果 | 任务书是否落库、准备状态是否正确、状态机流转 | 高 |
| **时序级** | 顺序与耗时 | toast 出现、loading 消失、动画完成 | 低 |
| **样式级** | 渲染结果 | 颜色、字号、对齐、布局、截图对比 | 低 |

> **核心原则**：越靠近业务和数据的断言越稳定，越靠近像素的断言越脆弱。
> 能用数据层验证的，就别只靠 UI 层。

### 1.2 维度 2：严重级别（失败了怎么办）

| 级别 | 含义 | 行为 |
|---|---|---|
| **A（阻塞）** | 业务主结果 | 失败即用例失败，**建议直接中止后续步骤**（后续步骤已无意义） |
| **B（功能）** | 页面功能正确性 | 失败记录但**继续跑**，最后统一汇总 |
| **C（提示）** | 文案、样式、提示语 | 失败**只告警**，或放到视觉回归套件里跑；不触发探查-修复循环 |

### 1.3 维度 3：执行强度（怎么失败）

| 强度 | 行为 | 适用场景 |
|---|---|---|
| **hard** | 失败立即抛异常终止 | A 类阻塞断言 |
| **soft** | 失败收集，用例末尾统一判定 | B 类功能断言、非关键的次级检查点 |
| **negative** | 兼容旧字段，表示负向预期。时间语义按 §6 独立指定，保留已批准的失败处理 | 负面用例、非法操作校验 |
| **conditional** | 只记录不断言（观察性指标） | CI 环境变动的暂时性指标、灰度期间的过渡断言 |

### 1.4 实用对照表

| 断言内容 | 建议级别 | 执行强度 | 备注 |
|---|---|---|---|
| 登录后 URL 跳转到工作台 | A | hard | 最稳定，放最前面 |
| 任务书提交后状态变为「已提交」、DB `t_demo_items` 有记录 | A | hard | UI + 数据双验证 |
| 列表加载出 N 条数据 | B | soft | 依赖数据准备 |
| 按钮文案为"提交" | B | soft | 易被文案调整打断 |
| 提示语"保存成功" | C | soft + 短超时 | toast 生命周期短 |
| 卡片圆角 8px、主色 #1677FF | C | conditional | 走视觉回归套件，不纳入本阶段 |
| 某元素不出现 | B | soft + 显式超时 | 天然脆弱，要控制等待时长 |

---

## 2. 路由规则（替代原"UI > DB > API"优先级）

### 2.1 核心原则

**验证目标决定路由，关键业务结果多路由并举。**

UI / DB / API 验证的是**不同事实**，不可互相替代：

| 路由 | 验证的事实 | 能替代吗 |
|---|---|---|
| **UI** | 用户**看到**什么、**能操作**什么 | 不能被 DB 替代（UI 可能只是前端假状态） |
| **DB** | 系统**持久化**了什么 | 不能被 UI 替代（前端提示成功 ≠ 后端落库） |
| **API** | 后端**规则**是否生效（无 UI 呈现时） | 补缺 |

### 2.2 路由选择规则

| 验证目标 | 路由 |
|---|---|
| 验证呈现 → | UI |
| 验证落库 → | DB |
| 验证纯后端规则 → | API |
| **验证关键业务结果（任务书提交/安保检查单提交/状态流转）→** | **UI + DB 双断言** |

> 单 UI 断言会漏掉"前端提示成功但后端没落库"这类经典 bug。
> 单 DB 断言会漏掉"数据对了但用户看到的是坏页面"。
> 两者互补。

多路由断言在 `stage3_assertions.json` 的 `route` 字段写数组：`["UI", "DB"]`。

### 2.3 稳定性分层（非"金字塔"）

- **DB 打底**（最稳）→ **UI 覆盖用户可见** → **API 补缺**
- 这不是"测试金字塔"（金字塔讲的是数量分布：底层多、顶层少），而是**验证视角分层**——每一层验证不同事实，不可互相替代。
- 用「**多视角验证**」指代这个分层模型，避免与测试金字塔混淆。

---

## 3. 两层覆盖模型

### 3.1 第一层：操作类型 → 数据/业务结果断言

| 操作类型 | 必验项 |
|---|---|
| **创建** | 提交成功提示(UI) + 列表可查(UI) + DB 落库字段正确(DB) |
| **读取/查询** | 条件命中(UI) + 空结果提示(UI) + 分页/总数(UI) |
| **更新** | 修改后回显(UI) + DB 字段变更(DB) + 修改时间/人(DB) |
| **删除** | 列表消失(UI) + DB 软删标记/物理删除(DB) + 关联数据处理(DB) |
| **状态流转** | 状态字段变更(UI+DB) + 非法流转被拦截(UI 报错提示) |

### 3.2 第二层：交互形态 → 呈现/交互断言

| 交互形态 | 典型断言 |
|---|---|
| **导航/路由** | URL 跳转、title、面包屑、菜单高亮、路由守卫拦截 |
| **表单/输入** | 必填校验、格式校验、长度限制、字段联动、禁用逻辑、草稿保存 |
| **列表/表格** | 排序正确性、筛选组合、分页边界、空态、加载态、错误态 |
| **纯前端交互** | 折叠展开、tab 切换、弹窗层级、拖拽、上传下载、快捷键 |
| **权限/角色** | 不同角色可见性、按钮权限、越权访问被拦 |
| **异常/容错** | 网络失败、会话过期、重复提交幂等、并发冲突、超时 |

> 每个 feature 按**实际涉及的形态**勾选，不涉及的不写。
> "必验项"是**特性整体覆盖**的约束，不是**单用例**的约束。
> 一个创建用例可以只验 UI 提示 + DB 落库，"列表可查"放到另一个独立用例。
> 特性出口时按 `stage3_assertions.json` 的覆盖标记校验完整性。

---

## 4. 等待与断言分离（硬约束，所有域包强制）

### 4.1 规则

1. 每条断言必须声明 `wait_condition` + `timeout_ms`（写进 `stage3_assertions.json`）
2. **断言函数自身不得包含等待**——把"等到条件满足"和"验证结果"分成两步
3. **`sleep` 全框架禁止**（包括 `time.sleep`、`page.wait_for_timeout` 无业务理由的调用）

### 4.2 为什么

不分离的后果：失败时分不清是"元素没出来"（超时/定位问题）还是"出来了但值不对"（真 bug）。
这两类归因完全不同，阶段 5 的探查-修复循环需要这个二分作为第一级归因输入。

### 4.3 反例与正例

```
# ❌ 断言自己偷偷等
assert page.locator(".toast").text_content() == "保存成功"  # 靠 auto-wait，不知道等了多久

# ❌ sleep 硬等
time.sleep(3)
assert page.locator(".toast").text_content() == "保存成功"

# ✅ 等待与断言分离
page.wait_for_selector(".toast", state="visible", timeout=5000)  # 等待
toast_text = page.locator(".toast").text_content()               # 取值
assert "保存成功" in toast_text, f"期望包含 保存成功，实际 {toast_text}"  # 断言
```

---

## 5. 失败诊断信息统一契约（所有域包强制）

### 5.1 格式

每个断言失败必须输出以下信息，让人**不用重跑就能定位**：

```
[ASSERT-FAIL] <id> <point>
  用例: <test_case_id>（<用例名>）
  路由: <route>
  期望: <expected>
  实际: <actual>
  等待: 已等待 <timeout_ms>ms，<wait_condition_result>
  页面: <url / current_activity>
  现场: screenshot://<path>  dom://<path>
  归因预设: <PRODUCT | SCRIPT | ENV | DATA | FLAKY>
```

### 5.2 归因预设

| 归因 | 判定条件 | 下一步 |
|---|---|---|
| **PRODUCT** | 元素正常出现但值不对 | 大概率产品缺陷 → 报告 |
| **SCRIPT** | 超时 / 定位符失效 / selector 不对 | 探查-修复循环 |
| **ENV** | 网络不可达 / 服务未启动 / 登录态过期 | 环境修复 |
| **DATA** | 数据依赖不满足 / 脏数据 | 转阶段 2 逻辑 |
| **FLAKY** | 偶现成功偶现失败 / StaleElement | 保存失败证据并核对时序。改变强度或观察窗口须重新裁决 |

---

## 6. 负面断言约束

### 6.1 规则

1. **终态不存在**用 `observation=terminal`，先等明确的业务完成信号 `wait_condition`，再检查目标。**整个窗口从未出现**用 `observation=never`，触发前安装连续观察器，记录完整的 `window_ms`。终点检查无法证明窗口内从未出现。
2. **"按钮不可用"优于"点击后报错"**——选前者，断言点更靠前、失败信息更清楚
3. 正负方向不决定失败强度。不得因抖动将已批准检查改成只记录。无法持续观察、完成信号缺失或观察提前中断时，不能判通过。
4. 区分 DOM 存在和 CSS 可见。注明实际观察对象、等待条件、窗口及失败现场。

### 6.2 反例与正例

```
# ❌ 隐式等待干等——不知道实际等了多久，可能是假绿
assert page.locator(".error-tip").count() == 0

# ❌ 点击后报错——断言点太靠后，失败信息不清晰
page.click(".submit")
assert page.locator(".error").is_visible()

# Web 试点测试层。页面对象只封装动作、状态和观察器。
def test_edit_absent_after_loading(role_page, tw_evidence):
    role_page.open_permissions()
    tw_evidence.terminal("A01", role_page.wait_until_loaded, role_page.has_edit_entry)

def test_edit_never_appears(role_page, tw_evidence):
    tw_evidence.never("A02", role_page.watch_edit_entry, role_page.open_permissions)
```

---

## 7. DB 断言五条纪律（所有域包强制）

1. **先 DESCRIBE 确认字段名**：新模块的表结构可能与旧模块不同，勿按旧模块猜测字段。
   正确做法：先查一次实际落库值（`SELECT status, active_flag FROM xxx LIMIT 1`），再设计断言
2. **数据依赖显式声明**：每条 DB 断言在 `depends_on` 字段声明数据来源（对应 stage2 数据工厂标识）。
   不声明 → 断言结果受脏数据影响，排查无从下手
3. **软删/硬删判定规则**："列表消失"可能只是软删，DB 断言要查 `deleted_at IS NOT NULL`
   而非 `count=0`。与开发确认删除策略后再写 DB 断言
4. **时间字段用区间断言**：`update_time` 不要写"等于某个值"，写"在 [t0, t1] 区间"。
   时区与精度差异（毫秒截断、timezone 转换）会导致等值断言抖动
5. **列注释吻合 ≠ 同一份数据**：两个数据库可能有同名同结构的表但存储不同数据。
   insert 一条已知业务键的记录 → 在候选表中查到它 → 闭环验证通过，才能确认表对应关系

---

## 8. 断言封装为业务语义方法（硬约束）

### 8.1 规则

用例中**禁止裸写 locator 断言**。断言必须封装为业务语义方法：

```python
# ❌ 不允许——裸写 assert + locator
assert page.locator("#tbl tr").first.text_content() == "..."

# ✅ 允许——断言封装成业务方法，定位符变更只改一处
post_flight_book.assert_status_is("已提交")
post_flight_book.assert_time_sum_matches()
security_check.assert_edit_hidden_for_fo()
```

### 8.2 方法名与 JSON 的对应

断言方法的业务语义名应与 `stage3_assertions.json` 的 `impl` 字段对应，
方便阶段 4 实现时逐条对账——`impl` 是设计层语义，封装方法是代码层语义，
两者应该同名对应。

### 8.3 取值同样不得在用例层（§8.1 的补漏）

"没有裸写 `assert locator`" **不等于合规**——把定位与取值拆到 `assert` **之前**，
一样绕过了封装，而且更隐蔽（看起来"断言很干净"）：

```python
# ❌ 不允许——定位/取值在用例层，只是把 assert 拆成两步
options = check_page.page.locator(".el-select-dropdown__item:visible").all_inner_texts()
assert "已安检" in options

# ❌ 不允许——内联 JS 取值（还绕过了 Playwright 的等待与可见性语义）
rows = page.evaluate("() => [...document.querySelectorAll('.el-table__row')].map(r => r.innerText)")
assert len(rows) == 3

# ✅ 允许——取值封在 PO，用例层只断言返回值
assert "已安检" in security_check_page.get_status_options()
assert load_plan_page.get_loaded_row_count() == 3
```

判据一句话：**用例方法体内不得出现定位符、页面句柄与内联 JS**——无论它出现在 `assert`
里还是 `assert` 之前。

**为什么按硬约束处理**：这类写法用例**照样跑绿**，"测试通过了吗"这类功能性审查抓不到它；
代价留在后面——改一处 UI 要改 N 个用例，且即时取值/JS 常在元素渲染完成前拿到空集合，
断言写得不严（`assert "x" not in []` 之类）就直接假绿。

**机械校验**：域包若提供 PO 边界校验工具（playwright-python：`tools/check_code_boundary.py`），
开发阶段收尾**必须跑一次**并把输出写进阶段产出物；error 未清零不得进下一阶段。
豁免须在代码里写 `# tw-boundary-exempt: <原因>` 并在产出物中逐条交代。

---

## 9. 排除项（不纳入本阶段断言）

以下内容**明确不纳入阶段 3 断言设计**，走独立套件或由用户决策：

| 排除项 | 原因 | 替代方案 |
|---|---|---|
| **视觉断言**（颜色/字号/对齐/间距/布局） | 稳定性低，像素级对比易受环境抖动 | 走独立视觉回归套件（pixelmatch / Percy / Chromatic） |
| **业务规则依赖视觉时**（如"超时后按钮变灰"） | 有业务含义的视觉变化 | 用 `attribute/class` 断言（`get_attribute("disabled")`），不用截图对比 |
| **第三方系统的展示细节** | 不可控 | 断言与本系统交互的结果，不断言第三方内部状态 |
| **动画时长** | 天然不稳定 | 断言动画完成后的最终状态 |
| **绝对像素坐标** | 不同分辨率/devices 不同 | 用相对定位或语义定位符 |

---

## 10. 一用例一主断言

一个测试 = 验证一个行为。如果发现自己写了 8 个 `assert`，通常说明这个用例该拆。

- 主结果用 A 类 hard 断言（一用例一个）
- 次级检查点用 B 类 soft 断言收集
- 断言顺序：先断稳定的（URL、核心元素存在），再断易变的（文案、样式）

---

## 11. 交叉引用

- 阶段 3 域包指令（Playwright）：`tw/packs/playwright-python/stages/stage3_assertion.md`
- 阶段 4 DOM 冲突对照（含路由修订）：`tw/packs/playwright-python/stages/stage4_case_dev.md` §4a-0
- 阶段 5 失败归因（对齐断言字段）：`tw/packs/playwright-python/stages/stage5_verify.md`
- 精简代码阶梯（断言豁免清单）：`tw/packs/playwright-python/references/lean_code_ladder.md` §2
- Gate Protocol（审查门判据）：`tw/protocols/gate-protocol.md`
- State Protocol（state.json schema）：`tw/protocols/state-protocol.md`
