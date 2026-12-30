# 阶段 8：知识反哺（iOS Appium 域）

域层反馈统一由 `/tw:feedback` 调用 `tw/tools/submit_feedback.py`，先本地入队并预览，凭已核对的 Issue 链接登记提交结果。

## 目标
闭环：本 feature 产生的**业务知识**写回 KB；工程知识已在各 Exit Gate 落到
profile/pitfalls。

## 前置输入
读取开发报告、本轮回写记录、项目约定及反馈台账。

## 步骤
1. 汇总待反哺：阶段 1 标注"KB 无覆盖、本项目新补"的知识；三层路由判为业务层的条目；
   待确认项中已澄清部分
2. 按 profile.kb.writeback 执行：
   - auto：按 KB 自身 Ingest 工作流写入（更新 wiki 页/追加 log/更新索引）
   - manual：整理清单进产出，标"待人工确认后入 KB"
   - off / path=none：记录后正常收尾
3. 核对：域级坑点在 pitfalls、项目级在 profile，无遗漏
4. **greenfield 回填**（profile 标了 `greenfield: true` 时强制，见 gate-protocol Step 4 末）：
   把 `stage4_plan.md` 里按 §0 默认基线写的约定（定位符 / 用例结构 / 命名 / fixture / 断言）
   回填 profile「项目约定」并注依据文件；违反硬规则的存量记「项目现状偏差」（新代码不沿用）；
   摘掉 `greenfield` 标记，跑 `validate_workflow.py --profile <profile>` 确认
   `[greenfield]` warning 消失（**处置方式是回填，不是删标记**）

## 产出要求（stage8_kb_feedback.md）
反哺清单（条目×类型×目标×状态）+ KB 更新记录 + 三层回写总核对；
greenfield 项目另附约定回填表（5 维 / 依据文件 / 与 §0 是否一致）。

## 审查门判据
本地动作逐项有据。远端结果未知时登记待核对，单列外部待办。

## Exit Gate 输入
- 产出物：stage8_kb_feedback.md
- **greenfield 项目额外判据**：约定已回填 + 现状偏差已记 + `greenfield` 标记已摘除 +
  `validate --profile` 无 `[greenfield]` warning（缺任一 → 审查门不通过）
- 完成后 current_stage=9，工作流结束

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
