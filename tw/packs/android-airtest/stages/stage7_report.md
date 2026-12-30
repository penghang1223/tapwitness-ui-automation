# 阶段 7：开发汇报（Android Airtest 域）

> 通用阶段注册表 tw/protocols/stage-registry.md §2 产物消费链。从主线审查记录汇总干预原因。

## 目标
向接手者说明覆盖、结论与剩余风险。

## 前置输入
读取交付清单、本地验证日志、回归结果及干预记录。

## 步骤（收集 4 项）
1. 完成了什么：PO + 用例清单 + 场景覆盖
2. 测了什么：UI-控件/UI-图像/DB/API 各路由断言统计；基准设备声明
3. 踩了什么坑：三层回写清单（profile / pitfalls / KB）
4. 待确认项：模板有效期、设备差异、ID 配置缺失等

汇总 human_intervention 介入点；external_sync 按 profile 触发。

## 产出要求（stage7_report.md）
四节 + 介入记录表。完成后 current_stage=8。

## 审查门判据
统计与原始回执必须一致，首跑失败、未运行项和风险放行分别说明。

## Exit Gate 输入
提交报告路径、人工介入清单、回归统计及风险项。外部同步单列回执或待核对原因。
