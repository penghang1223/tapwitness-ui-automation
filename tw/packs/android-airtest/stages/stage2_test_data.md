# 阶段 2：测试数据构造（Android Airtest 域）

> 通用阶段注册表 tw/protocols/stage-registry.md §1 数据准备槽位，先验证目标端可见性。

## 目标
确定数据从哪来、怎么造、App 端何时可见、怎么清理。

## 前置输入
- stage1 数据依赖 + **stage1_cases.json（按用例准备数据：`data_rows` 是数据需求来源）**；`profile.data_layer`（本项目入口与账号/设备事实）

## 步骤与方法论（四层同通用，App 特化点）
- 造数走门面/接口层（后端造数后 App 拉取有延迟）→ **造数后等同步或重启 App 再验证可见**
- 设备维度数据：机型/分辨率/系统版本影响图像识别 → 数据方案必须注明**基准设备**
  （图像模板在哪个设备截的，回归尽量同设备或同分辨率族）
- 账号/权限事实从 profile 读（如维修/放行角色账号差异）

## 清理
scope 对齐 + teardown try/except 幂等 + App 回主界面/清缓存（clear_app 按需）。

## 产出要求（stage2_data.md）
数据需求清单 / 入口（抄录 profile）/ 基准设备声明 / 可见性验证 / 清理策略。

## 审查门判据
写入前须可确认归属与清理条件。无法隔离时停止写入。

## Exit Gate 输入
产出物 stage2_data.md + 坑点候选
