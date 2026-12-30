# 阶段 8：知识反哺（Android Airtest 域）

域层反馈统一由 `/tw:feedback` 调用 `tw/tools/submit_feedback.py`，先本地入队并预览，凭已核对的 Issue 链接登记提交结果。

## 目标
把本轮发现按适用范围写入可维护的位置。

## 前置输入
读取开发报告、本轮回写记录、项目约定及反馈台账。

## 步骤
1. 汇总：阶段 1 新补知识 + 三层路由判为业务层的条目 + 已澄清待确认项
2. 按 profile.kb.writeback 执行（auto/manual/off）；遵循 KB 自身 Ingest 流程
3. 核对：图像模板清单/设备矩阵等**资产台账**是否更新（本域特有：模板是资产，
   过期模板要标记废弃）
4. **greenfield 回填**（profile 标了 `greenfield: true` 时强制，见 gate-protocol Step 4 末）：
   把 `stage4_plan.md` 里按 §0 默认基线写的约定回填 profile「项目约定」并注依据文件；
   违反硬规则的存量记「项目现状偏差」（新代码不沿用）；摘掉 `greenfield` 标记，跑
   `validate_workflow.py --profile <profile>` 确认 `[greenfield]` warning 消失

## 产出要求（stage8_kb_feedback.md）
反哺清单 + KB 更新记录 + 三层回写总核对 + 模板资产台账变更；greenfield 项目另附
约定回填表（5 维 / 依据文件 / 与 §0 是否一致）。完成后 current_stage=9。

## 审查门判据
本地动作逐项有据。远端结果未知时登记待核对，单列外部待办。

## 收尾：域层反馈提交提示（强制）

阶段 8 完成后（Exit Gate 五步执行完毕），**必须**检查并提示：

```
1. 读 .claude/tw_feedback.md，统计"状态=待提交"行数
2. 若行数 > 0：
   询问用户："发现 N 条域层待提交反馈（.claude/tw_feedback.md），
   是否立即运行 /tw:feedback 整理提交？(y/稍后)"
   - 用户选 y：调用 /tw:feedback 进入提交流程
   - 用户选"稍后"：提示"可用 /tw:workflow-status 查看队列状态"，不阻塞
3. 若行数 == 0 或文件不存在：
   不打印提示（避免噪音）
```

这条提示是协议强制的，目的是在自然流程节点引导用户提交反馈。

## Exit Gate 输入
提交知识反馈报告、项目约定回填情况、本地队列条数与尚待核对的反馈编号。与既有条目逐一对照后关闭任务。
