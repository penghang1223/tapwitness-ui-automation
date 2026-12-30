# 阶段 2：测试数据构造（Android Appium 域）

> 通用阶段注册表 tw/protocols/stage-registry.md §1 数据准备槽位，先验证目标端可见性。

## 目标
准备可见、可复用且能隔离的测试数据。

## 前置输入
stage1 数据依赖 + **stage1_cases.json（按用例准备数据：`data_rows` 是数据需求来源）**；profile.data_layer；**设备与 apk 事实从 profile 读**

## 步骤与方法论（四层同通用，Appium 特化）
- 造数走门面/接口；App 拉取有延迟 → 造数后等同步或重启 App 再验证可见
- **apk 按环境分**（如 DEMO_SIT.apk / DEMO_UAT.apk）：数据方案必须注明目标环境对应 apk；
  安装用 `adb install -r <apk>` 或 conftest 自动安装逻辑（以 profile 为准）
- 设备维度：并发跑时设备池与原子锁（~/device_locks）占用情况影响"哪台设备跑哪条用例"，
  数据方案不绑定具体设备（除非分辨率/机型敏感）
- 账号/角色事实从 profile 读（司机/设备员/调度等角色差异）

## 清理
scope 对齐 + teardown try/except 幂等 + 释放设备锁（release 流程见 stage5）。

## 产出要求（stage2_data.md）
数据需求清单 / 入口（抄录 profile）/ 环境-apk 声明 / 可见性验证 / 清理策略。

## 审查门判据
写入前须可确认归属与清理条件。无法隔离时停止写入。

## Exit Gate 输入
stage2_data.md + 坑点候选
