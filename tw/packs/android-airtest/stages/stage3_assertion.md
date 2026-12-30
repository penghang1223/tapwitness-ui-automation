# 阶段 3：断言设计（Android Airtest 域）【强制审查门】

> **L0 协议引用**：栈无关方法论（三维分类、路由规则、两层覆盖模型、等待分离、失败契约、
> 负面断言约束、DB 五条纪律、业务封装、排除项、一用例一主断言）定义在
> `tw/protocols/assertion-protocol.md`。本文件只写 Android Airtest 域实现要点。执行前先 Read L0 协议。

## 目标
每个验证点指定断言方式与路由（UI/DB/API），含**图像识别断言的置信度策略**。

## 前置输入
- **`tw/protocols/assertion-protocol.md`（L0 断言协议）**
- stage1_business.md / **stage1_cases.json（逐用例设计断言，断言带 `case_id`）** / stage2_data.md
- `profile.data_layer.db_assert_channel`

---

## 步骤
按以下维度逐条选择证据通道、判定时点和失败处理。

## 1. 断言三维分类（Airtest 实现要点）

按 L0 协议 §1 三个维度标注每条断言。

Airtest 特化：图像断言属于**元素级**（UI-图像路由），稳定性视 threshold 与设备适配而定。
threshold 0.7 的断言标 severity=B/soft；≥0.8 且注明基准设备的标 severity=A/hard。

## 2. 两层覆盖模型（L0 协议 §3）

第一层（操作类型）+ 第二层（交互形态）见 L0 协议 §3.1-§3.2。Airtest 域特化必验：

- **图像识别断言置信度策略**：默认 threshold 0.7；**关键断言 ≥0.8** 并注明基准设备分辨率
- **权限弹窗序列**：首次安装/清数据后的允许链作为前置断言或单独用例

## 3. 路由规则（L0 协议 §2）

**核心原则：验证目标决定路由，关键业务结果多路由并举。**

| 路由 | Android Airtest 实现 |
|---|---|
| **UI-控件** | `poco_exists` / `poco_get_text` 断言文本；`wait_for_page` 断言到达 |
| **UI-图像** | `airtest_exists(threshold)`；**阈值选择要论证**（默认 0.7；关键断言 ≥0.8 并注明设备） |
| **DB** | 项目 DB 封装（从 `profile.data_layer.db_assert_channel` 读） |
| **API** | 接口断言（requests/项目封装） |

`route` 写数组：`["UI-图像"]` / `["UI-控件"]` / `["DB"]` / `["UI-控件", "DB"]`。
`route_provisional` 默认 `true`。

## 4. 等待与断言分离（L0 协议 §4，硬约束）

每条断言声明 `wait_condition` + `timeout_ms`。Airtest 实现：

```python
# ✅ 等待与断言分离
wait(Template("btn.png"), timeout=5)              # 等待
assert_exists(Template("btn.png"), "期望按钮可见")  # 断言
```

断言函数自身不得包含隐式等待；`sleep()` 全框架禁止。

## 5. 失败契约（L0 协议 §5）

所有断言失败输出 `[ASSERT-FAIL]` 格式（id / 用例 / 路由 / 期望 / 实际 / 等待 / 当前页面 / 现场 / 归因预设）。
图像断言失败附：基准截图路径、threshold 设定、当前屏幕截图。

## 6. 负面断言 + DB 纪律 + 业务封装 + 排除项

按 L0 协议 §6/§7/§8/§9 执行，域包不重复定义。

## 产出要求

- `stage3_assertions.md`（人读）：覆盖分析（按 `stage1_cases.json` 逐用例）+
  图像断言清单（threshold/基准设备）+ 断言分类一览 + 断言清单（按用例分组）
- `stage3_assertions.json`（机器读）：schema 与 playwright 域一致，
  每条必带 `case_id` + 路由；图像断言额外带 `threshold` 与 `baseline_device`；
  每条用例至少一条断言；`case_id` 必须存在于 `stage1_cases.json`
- 不一致以 json 为准

## 审查门判据（强制）

逐用例覆盖完整 / 图像断言阈值合理性 / 基准设备已注明 / 权限弹窗序列覆盖 /
路由合理 / 级别与强度恰当 / 等待策略声明。暂停等用户确认。

## Exit Gate 输入
产出物 md+json；审查修正记 human_intervention
