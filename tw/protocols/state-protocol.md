# State Protocol（状态机协议 v1.0）

> TW 框架的状态机唯一规范。所有 /tw:* 命令与 validate 工具以此为准。
> 本协议与技术栈无关、与项目无关——schema 冻结，存量数据零转换。

## 1. 存储位置

```
<project>/.claude/workflows/
├── _template/state.json          ← 新 feature 的模板
├── <feature_name>/state.json     ← 每个 feature 一份，随项目 git 跟踪
├── .current                      ← 本地工作指针（单行 feature 名，git 忽略）
└── dashboard.md                  ← 进度看板
```

- feature 命名：snake_case 英文小写（如 `low_visibility_report`）
- 一次只激活一个 feature（`.current` 单指针）；切换 = 更新 `.current`，旧 feature 保留审计

## 2. state.json schema

```json
{
  "feature": "<feature_name，必须与目录名一致>",
  "created": "<ISO-8601>",
  "mode": "manual",
  "current_stage": 1,
  "stages": {
    "1_business":    { "status": "in_progress", "started_at": "<ISO-8601>", "human_intervention": null, "intervention_note": null },
    "2_data":        { "status": "pending", "human_intervention": null, "intervention_note": null },
    "3_assertion":   { "status": "pending", "human_intervention": null, "intervention_note": null },
    "4_case":        { "status": "pending", "human_intervention": null, "intervention_note": null },
    "5_verify":      { "status": "pending", "human_intervention": null, "intervention_note": null },
    "6_e2e":         { "status": "pending", "human_intervention": null, "intervention_note": null },
    "7_report":      { "status": "pending", "human_intervention": null, "intervention_note": null },
    "8_kb_feedback": { "status": "pending", "human_intervention": null, "intervention_note": null }
  },
  "bypasses": []
}
```

### 字段规则

| 字段 | 规则 |
|---|---|
| `current_stage` | 1-9 整数；9 = 全部完成 |
| `mode` | 枚举：`manual`（默认）/ `semi-auto` / `full-auto`。决定工作流推进方式：`manual` 需用户手动调用 `/tw:workflow-next`；`semi-auto` 由 `/tw:auto` 或 `/tw:continue` 驱动，在阶段 1/3/4/5 出口暂停等待用户确认；`full-auto` 由 `/tw:auto-full` 或 `/tw:continue` 驱动，全程无暂停。mode 在 feature 创建时设定，运行期间不变 |
| `status` | 枚举：`pending` / `in_progress` / `done` / `skipped` / `failed` |
| `human_intervention` | **布尔三态**：`true`（用户介入）/ `false`（AI 独立）/ `null`（未执行）。禁止字符串 "true"/"false" |
| `intervention_note` | `human_intervention=true` 时必填，说明用户介入的内容 |
| `started_at` / `completed_at` | ISO-8601；`in_progress` 必须有 started_at |
| `subsystem`（可选，顶层附加） | 多子系统仓库中本 feature 归属的子系统名；分发器据此读
  `.claude/profiles/<subsystem>.md` 解析域包。单栈仓库不写；validate 不校验附加字段（向后兼容） |
| `platform`（可选，顶层附加） | 混合子系统内本 feature 的端（web/app/…）；分发器据此取
  `pack_by_platform[platform]` 的域包与对应端约定。单端子系统不写 |
| `bypasses[]` | `{stage: int, reason: str(≥5字符), timestamp: ISO-8601}`，每个被跳过阶段一条 |

## 3. current_stage 自洽规则

`current_stage` = 第一个 status ∉ {done, skipped} 的阶段号；全部完成则 9。

**阶段 5 失败**：`5_verify.status == failed` 时，manual 和 semi-auto 回拨到 **4**，full-auto 停在 **5**。用例修复后重跑 `/tw:verify`，通过后正常推进。

## 4. status 转换约束

- 只能由 /tw:* 命令的 Exit Gate 推进状态，**禁止手改 state.json**
- `skipped` 必须伴随 bypasses 记录（双向对账）
- `failed` 仅预期出现在 `5_verify`（其他阶段出现视为异常）
- bypass 不允许回退（target_stage 必须 > current_stage）；**强烈不建议 bypass 阶段 5**（质量闸门）

## 5. 阶段产出物

产出物写入 `<feature>/` 目录，文件名由激活域包的 `pack.yaml artifacts` 声明。默认规范（各域包一致）：

| 阶段 | 产出文件 |
|---|---|
| 1_business | stage1_business.md + stage1_cases.md + stage1_cases.json（业务知识 + 用例清单：人读 + 机器读） |
| 2_data | stage2_data.md |
| 3_assertion | stage3_assertions.md **+ stage3_assertions.json**（双格式：人读 + 机器读） |
| 4_case | stage4_plan.md + stage4_files.md |
| 5_verify | stage5_verify.log |
| 6_e2e | stage6_e2e.md |
| 7_report | stage7_report.md |
| 8_kb_feedback | stage8_kb_feedback.md |

每个 stage 产出文件末尾固定两节：**Skill 回写记录**（坑点路由结果）、**人工介入记录**。

## 6. dashboard.md 协议

- 头部固定格式（validate 正则对账依据）：`**X / N 完成** | **Y 进行中** | **Z 未启动**`
- 分桶：🟢 已完成 / 🟡 进行中（按阶段倒序分组）/ 🔴 未启动
- `_template` 不计入功能数
- 手工维护 + 每次状态变更后刷新 + validate 对账

## 7. 自动运行模式（mode 字段）

### 7.1 三种模式对比

| 模式 | 启动命令 | 推进方式 | 暂停点 | 适用场景 |
|---|---|---|---|---|
| `manual` | `/tw:new-feature` | 用户手动调 `/tw:workflow-next` | 每阶段出口 | 学习期 / 需要细粒度控制 |
| `semi-auto` | `/tw:auto` | `/tw:auto` 或 `/tw:continue` 自动推进 | 阶段 1/3/4/5 出口 | 日常 feature（推荐） |
| `full-auto` | `/tw:auto-full` | `/tw:auto-full` 或 `/tw:continue` 自动推进 | 无 | 极简单 feature / 信任 AI 判断 |

### 7.2 暂停点定义（semi-auto 模式）

阶段 1/3/4/5 出口为暂停点，自动推进时在这些位置停下等待用户确认：

| 暂停点 | 阶段 | 审查内容 | 用户选项 |
|---|---|---|---|
| 0 | 阶段 1 出口（业务知识） | 展示「召回来源与范围」+ KB 覆盖——这是阶段内第 0 步**前置确认门**的补确认（召回已按 profile 默认来源执行），edit 修正范围 → 重新召回并更新产出 | Enter 继续 / edit 修改 / skip 跳过 / exit 退出 |
| 1 | 阶段 3 出口（断言设计） | 展示断言表格，确认"测什么" | Enter 继续 / edit 修改 / skip 跳过 / exit 退出 |
| 2 | 阶段 4 出口（用例开发） | 展示用例产出，确认"怎么写" | 同上 |
| 3 | 阶段 5 出口（本地验证） | 展示测试结果 | pass 时同上；fail 时停止，修复后复测 |

### 7.3 自动推进机制

`/tw:auto` 和 `/tw:auto-full` 技能内部维护推进循环：

```
for stage in 1..8:
    执行阶段 skill（Exit Gate 更新 state.json）
    if mode == semi-auto and stage in [1, 3, 4, 5]:
        暂停，展示审查 UI，等待用户输入
        if 用户选择 exit: break
    else:
        自动继续下一阶段
```

`/tw:continue` 技能从 `state.json.current_stage` 恢复，按相同逻辑继续推进。

### 7.4 与手动模式的兼容性

- `mode` 字段默认 `manual`，老 workflow（无 mode 字段）视为 manual
- `/tw:workflow-next` 仅响应 manual 模式；在 semi-auto/full-auto 模式下提示用户使用 `/tw:continue`
- `/tw:auto` / `/tw:auto-full` 仅响应 manual 模式（创建新 feature）；已存在的 workflow 用 `/tw:continue` 恢复

### 7.5 错误处理

- 阶段 5 失败时：semi-auto 暂停让用户决策；full-auto 也停止，修复重验通过后才进入回归
- 任何阶段异常退出：`/tw:continue` 从 `current_stage` 恢复，重跑当前阶段
- 用户选择 `exit`：workflow 停留在当前阶段，后续可用 `/tw:continue` 或 `/tw:workflow-next` 手动继续
