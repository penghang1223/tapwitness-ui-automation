# 录制工作流阶段 2：生成用例（playwright-python 域）

## 目标
依据已核对的录制流程和可追溯证据生成可独立执行的候选用例，并为每项断言保留依据。

## 前置输入
重读 `stage1_record.md` 和操作序列，检查页面证据、已有用例及可用知识来源；缺失时按降级规则处理。

## 步骤
### 2-0. 前置检查
确认输入齐全。
### 2-a. 依录制协议执行（真相源 record gate-protocol.md §7 阶段 2）
- 先定 `full`（默认）/ `single`（cases 长度 1、expansion_mode="single"）→ 2-0 前置检查 → 2a 拆解 → 2b 三路依据（KB > DOM > 查重）→ 2c 派生 → 2d 挂断言 → 2e `data_plan` → 2f 双格式 → 2g 强制审查门。
- 禁止凭空生成 / full·single / 三路依据 / 降级策略见 `tw/protocols/case-expansion-protocol.md §1/§2/§3`；三路皆空**不编造**，只出正向变体，`evidence.degraded=true`，md 顶部显式降级说明。
- `--full` 安全阀 1 见 record gate-protocol.md §5.4。

### 2-b. 用例与证据对照
- 对每个录制动作标记其所属场景和可见结果；可拆分场景必须说明独立前置条件和数据准备，不把录制顺序直接当作所有用例的依赖链。
- 每条派生用例写明来源、操作、预期结果及数据计划；无法从证据确认的异常路径标为待核实，不据此虚构预期。
- 对照 Markdown 和 JSON 的用例数量、标识及关键字段，检查一致后再提交人工审查。

## 产出要求
按 workflow.yaml.artifacts.2 写文件。

## 审查门判据
按 workflow.yaml 的 review_gate 执行。

## Exit Gate 输入
- 产出物：见 artifacts.2
- 坑点候选：无新增则显式写「本阶段无新增坑点」。
