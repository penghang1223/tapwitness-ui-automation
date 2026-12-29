# 阶段 7：开发汇报（Playwright 域）

## 目标
把本 feature 的开发过程变成可审计、可接手的透明记录。汇报不是形式——阶段 8 反哺和他人接手都以它为输入。

## 前置输入
- stage1~6 全部产出物
- state.json 的 `human_intervention` / `intervention_note`（全部阶段）
- 本 feature 的坑点回写记录（各 stage 文件的「Skill 回写记录」节）

## 步骤：收集 4 项汇报内容

1. **完成了什么**：Page Object/测试文件清单（stage4_files.md）+ 用例数
2. **测了什么**：stage3 断言清单的实现统计——UI/DB/API 各路由覆盖了多少验证点
3. **踩了什么坑**：本 feature 三层回写清单（项目层/域层/KB 各几条，摘要）
4. **待确认项**：DB 字段未映射、业务规则存疑、环境限制等遗留问题

另汇总 **人工介入点**：遍历 state.json，列出 `human_intervention=true` 的阶段与 note。

若 `profile.external_sync` 配置了看板同步且 trigger 含阶段 7 → 执行同步。

## 产出要求（stage7_report.md）
```markdown
# <feature> 开发汇报

## 1. 完成了什么
## 2. 测了什么（断言覆盖统计：UI x 条 / DB y 条 / API z 条）
## 3. 踩了什么坑（三层回写清单）
## 4. 待确认项
## 5. 人工介入记录（state.json 汇总）
```

## Exit Gate 输入
- 产出物：stage7_report.md
- 完成后 current_stage=8，提示 `/tw:wiki-feedback`
