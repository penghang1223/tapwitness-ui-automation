# 阶段 6：端到端集成（iOS Appium 域）

> 通用阶段注册表 tw/protocols/stage-registry.md §6.5。分开保留新增失败与隔离记录。

## 目标
完整环境 + 全量/相关回归 + 报告。单文件跑通 ≠ 套件可用。

## 前置输入
核对本地验证通过回执、回归范围、可用设备和清理条件。

## 步骤
1. 环境完整性：按 profile.run 启动完整环境（模拟器+Appium+App 安装脚本等）；
   数据在回归环境可见
2. 执行回归：suite_command（全量或本 feature 模块集）；Allure 收集结果并生成报告
3. 失败分诊：本 feature 新用例失败 → 回阶段 5；存量被带挂 → 按 failure_taxonomy
   分类（代码影响 vs flaky vs 环境），必要时 `/tw:ui-test-diagnosis`
4. flaky 治理：quarantine 四步（识别→标记→非阻塞隔离→台账），同 playwright 域包 stage6 §5

## 产出要求（stage6_e2e.md）
环境/命令/结果统计/报告位置/失败分诊/遗留风险。

## 审查门判据
新增失败先回本地验证，既有失败与隔离项需明确影响、责任和处置。

## Exit Gate 输入
- 产出物：stage6_e2e.md
- 小改动 feature 可 bypass 本阶段（reason 必填，审计留痕）
