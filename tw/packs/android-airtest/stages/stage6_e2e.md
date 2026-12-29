# 阶段 6：端到端集成（Android Airtest 域）

## 步骤
1. 环境完整性：设备+App+数据；**多设备时声明回归设备矩阵**（图像模板基准设备优先）
2. 回归：suite_command；结果收集（allure/项目报告方式）
3. 失败分诊：新用例→阶段 5；存量→failure_taxonomy_android；图像类批量失败优先怀疑
   **App 改版/分辨率变化**（系统性），而非单点修
4. flaky 治理：quarantine 四步（识别→标记→非阻塞隔离→台账），同通用

## 产出要求（stage6_e2e.md）
设备矩阵/命令/结果统计/失败分诊/遗留风险。

## Exit Gate 输入
stage6_e2e.md；小改动可 bypass（reason 必填）
