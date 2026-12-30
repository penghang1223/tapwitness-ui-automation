# 阶段 3：断言设计（iOS Appium 域）【强制审查门】

> **L0 协议引用**：栈无关方法论（三维分类、路由规则、两层覆盖模型、等待分离、失败契约、
> 负面断言约束、DB 五条纪律、业务封装、排除项、一用例一主断言）定义在
> `tw/protocols/assertion-protocol.md`。本文件只写 iOS Appium 域实现要点。执行前先 Read L0 协议。

## 目标
为每个业务验证点指定断言方式与路由（UI/DB/API）。跳过本阶段直接写用例 =
漏 DB 断言 / 只查 3 个字段抄模板——这是本域最常见的缺陷。

## 前置输入
- **`tw/protocols/assertion-protocol.md`（L0 断言协议）**
- stage1_business.md / **stage1_cases.json（逐用例设计断言，断言带 `case_id`）** / stage2_data.md
- `profile.data_layer.db_assert_channel`

---

## 步骤
按以下维度逐条选择证据通道、判定时点和失败处理。

## 1. 断言三维分类（iOS 实现要点）

按 L0 协议 §1 三个维度为每条断言标注：**验证层次 × 严重级别 × 执行强度**。

| 维度 | iOS Appium 实现 |
|---|---|
| 页面级 | `current_activity` / `page_source` 含关键元素 |
| 元素级 | `is_element_displayed` / `is_popup_displayed` / 元素 text/attribute 断言 |
| 数据级 | `assert_db_state(work_no, expected, query_fn)` 式包装 |
| 业务级 | 组合断言封装为业务方法 |
| 时序级 | toast 超 10s 未出现 = 性能问题，**报 bug** 而非放宽断言 |

## 2. 两层覆盖模型（L0 协议 §3）

第一层（操作类型）+ 第二层（交互形态）见 L0 协议 §3.1-§3.2。iOS 域特化必验：

- **DB 字段完整性检查**：期望数据 JSON 必须列全主从表字段 + 关联键映射（从 t_main 取关联键断言 t_detail）
- **权限弹窗序列**（首次安装/清数据后的允许链）作为前置断言或单独用例

## 3. 路由规则（L0 协议 §2）

**核心原则：验证目标决定路由，关键业务结果多路由并举。** 详见 L0 协议 §2。

| 路由 | iOS 实现 |
|---|---|
| **UI** | 项目断言工具类的元素可见/弹窗断言（如 `is_element_displayed`/`is_popup_displayed`）；每条断言上方标 `# [路由: UI]` |
| **DB** | `assert_db_state(work_no, expected, query_fn)` 式包装，query_fn 走门面的查询方法或 DB 直查 |
| **API** | 事件/接口断言（如 `assert_event_emitted`） |

`route` 写数组（`["UI"]` / `["UI", "DB"]`）；`route_provisional` 默认 `true`，阶段 4 DOM 核实后可修订。

## 4. 等待与断言分离（L0 协议 §4，硬约束）

每条断言声明 `wait_condition` + `timeout_ms`；断言函数自身不得包含等待；`sleep` 全框架禁止。
iOS 实现：`WebDriverWait` 等待元素出现 → 断言方法取值对比，两步分离。

## 5. 失败契约（L0 协议 §5）

所有断言失败输出 `[ASSERT-FAIL]` 格式（id / 用例 / 路由 / 期望 / 实际 / 等待 / 页面 / 现场 / 归因预设）。
iOS 在断言工具类或 conftest failure hook 中统一输出。

## 6. 负面断言 + DB 纪律 + 业务封装 + 排除项

按 L0 协议 §6（负面断言约束）、§7（DB 五条纪律）、§8（断言业务封装）、§9（排除项）执行，
域包不重复定义。

## 产出要求

- `stage3_assertions.md`（人读）：覆盖分析（按 `stage1_cases.json` 逐用例）+
  断言分类一览（三维交叉表）+ 断言清单（按用例分组）
- `stage3_assertions.json`（机器读）：schema 与 playwright 域一致（见
  `packs/playwright-python/stages/stage3_assertion.md` 的 JSON 字段说明表），
  每条必带 `case_id`；每条用例至少一条断言；`case_id` 必须存在于 `stage1_cases.json`
- md 与 json 不一致时**以 json 为准**，提示用户确认

## 审查门判据（强制）

写完暂停等用户确认：覆盖是否全（逐用例）/ DB 字段是否完整（主从表 + 关联键）/
路由是否合理 / 严重级别与执行强度是否恰当 / 等待策略是否声明 / 有无过度断言。

## Exit Gate 输入
- 产出物：stage3_assertions.md + .json
- human_intervention：审查中的修正记 true + note
