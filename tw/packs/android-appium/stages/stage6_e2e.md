# 阶段 6：端到端集成（Android Appium 域）

## 步骤
1. 环境完整性：设备池（并发数=设备数）+ Grid/本地模式声明 + apk 环境一致
2. 并发回归：suite_command；**并发度受设备锁约束**（锁保证一设备一 worker）
3. 失败分诊：新用例→阶段 5；存量→failure_taxonomy；**设备个体差异**（某台设备独败）
   单独标记，不混入脚本问题
4. flaky 治理：quarantine 四步，同通用

## 产出要求（stage6_e2e.md）
模式（Grid/本地）/设备矩阵/并发数/结果统计/失败分诊（含设备维度）/遗留风险。

## Exit Gate 输入
stage6_e2e.md；小改动可 bypass（reason 必填）
