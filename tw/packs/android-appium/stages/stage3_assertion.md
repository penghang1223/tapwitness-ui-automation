# 阶段 3：断言设计（Android Appium 域）【强制审查门】

> **L0 协议引用**：栈无关方法论（三维分类、路由规则、两层覆盖模型、等待分离、失败契约、
> 负面断言约束、DB 五条纪律、业务封装、排除项、一用例一主断言）定义在
> `tw/protocols/assertion-protocol.md`。本文件只写 Android Appium 域实现要点。执行前先 Read L0 协议。

## 目标
将业务依据转成可验证的断言。

## 前置输入
- **`tw/protocols/assertion-protocol.md`（L0 断言协议）**
- stage1_business.md / **stage1_cases.json（逐用例设计断言，断言带 `case_id`）** / stage2_data.md
- `profile.data_layer.db_assert_channel`

---

## 步骤
按以下维度逐条选择证据通道、判定时点和失败处理。

## 1. 断言三维分类（Android 实现要点）

按 L0 协议 §1 三个维度标注每条断言。Android 域实现要点：

| 层次 | Android Appium 实现 |
|---|---|
| 页面级 | `driver.current_activity` / `driver.current_package` |
| 元素级 | `element.text` / `element.get_attribute("checked")` / `element.is_enabled()` |
| 数据级 | 走 profile 的 `db_assert_channel` |

## 2. 两层覆盖模型（L0 协议 §3）

第一层（操作类型）+ 第二层（交互形态）见 L0 协议 §3.1-§3.2。Android 域特化必验：

- **Activity 落地断言**：跳转后 `current_activity` 符合预期（页面级，severity=A, hard）
- **多环境包名差异**：断言值不得含硬编码包名；从 profile 读取 `app_package` 变量注入
- Activity 断言在 `stage3_assertions.md` 单独列一节

## 3. 路由规则（L0 协议 §2）

**核心原则：验证目标决定路由，关键业务结果多路由并举。**

| 路由 | Android Appium 实现 |
|---|---|
| **UI** | `WebDriverWait`+`EC` 显式等待后取 text/exists 断言；toast 用 `EC` 或 uiautomator2 toast 定位 |
| **DB** | 共享 DB 封装（`profile.data_layer.db_assert_channel`） |
| **API** | 接口断言（requests/项目封装） |

`route` 写数组（`["UI"]` / `["UI", "DB"]`）；`route_provisional` 默认 `true`。

## 4. 等待与断言分离（L0 协议 §4，硬约束）

每条断言声明 `wait_condition` + `timeout_ms`；断言函数自身不得包含等待；`sleep` 全框架禁止。
Android 实现：`WebDriverWait` 等待 → 断言方法取值对比，两步分离。

## 5. 失败契约（L0 协议 §5）

所有断言失败输出 `[ASSERT-FAIL]` 格式（id / 用例 / 路由 / 期望 / 实际 / 等待 / Activity / 现场 / 归因预设）。

## 6. 负面断言 + DB 纪律 + 业务封装 + 排除项

按 L0 协议 §6/§7/§8/§9 执行，域包不重复定义。

## 产出要求

- `stage3_assertions.md`（人读）：覆盖分析（按 `stage1_cases.json` 逐用例）+
  Activity 断言清单 + 断言分类一览 + 断言清单（按用例分组）
- `stage3_assertions.json`（机器读）：schema 与 playwright 域一致，
  每条必带 `case_id` + 路由；每条用例至少一条断言；Activity 断言额外带 `activity` 字段；
  `case_id` 必须存在于 `stage1_cases.json`
- 不一致以 json 为准

## 审查门判据（强制）

逐用例覆盖完整 / Activity 链断言齐全 / DB 字段完整 / 路由合理 / 级别与强度恰当 /
等待策略声明 / 无过度断言。暂停等用户确认。

## Exit Gate 输入
md+json；审查修正记 human_intervention
