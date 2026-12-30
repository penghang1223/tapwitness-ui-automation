# 阶段 8：知识反哺（Playwright 域）

域层反馈统一由 `/tw:feedback` 调用 `tw/tools/submit_feedback.py`，先本地入队并预览，凭已核对的 Issue 链接登记提交结果。

## 目标
闭环：把本 feature 开发中产生的**业务知识**写回知识库，让下一个 feature（和下一个人）不用重新踩。

## 前置输入
- stage7_report.md（踩坑清单、待确认项）
- 各 stage 产出中标注为 KB 路由的坑点候选
- `profile.kb.path` 与 `profile.kb.writeback`（auto/manual/off）
- profile frontmatter 的 **`greenfield` 标记**（true → 本阶段强制回填「项目约定」，见步骤 4）
- stage4_plan.md 的「遵循的项目约定」5 行 + 本次产出的 PO/测试文件（回填的依据）

## 步骤

### 1. 汇总待反哺知识
- 阶段 1 中标注"KB 无覆盖、本项目新补"的业务知识
- 坑点三层路由中判为业务层的条目（业务规则/流程，与技术栈无关）
- 待确认项中已澄清的部分

### 2. 按 writeback 模式执行
- **auto**：按 KB 自身的 Ingest 工作流写入（遵循 KB 的 CLAUDE.md/schema：
  更新 wiki 页、追加 log、更新索引——具体以 KB 自身约定为准）
- **manual**：整理成反哺清单写入产出，标注"待人工确认后入 KB"
- **off** 或 path=none：产出中记录知识条目，说明未反哺原因

### 3. 技术类知识的去向确认（不属于本阶段但需核对）
- 域级坑点已在各 Exit Gate 写入 pack pitfalls.md —— 核对无遗漏
- 项目级约定/坑点已在 profile —— 核对无遗漏

### 4. greenfield 约定回填（profile 标了 `greenfield: true` 时**强制**，见 gate-protocol Step 4 末）
本项目是**新项目定向接入**的：接入时「项目约定」为空，阶段 4 是按
`references/page_object_guide.md` **§0 默认风格基线**写的代码。现在有了真实样本（本 feature
的产出），把它固化下来：

1. 读 `stage4_plan.md` 的「遵循的项目约定」5 行（标着「默认（§0）」的那些）+ 本次实际产出的
   PO / 测试文件，把**实际采用的**5 维约定写进 profile「项目约定」，每条注明依据文件：
   定位符风格 / 用例结构 / 命名规范 / fixture 约定 / 断言风格
2. 实际写法与 §0 默认不同的（例如沿用了项目脚手架的目录结构）→ 按**实际写法**记，
   并写明"偏离 §0 默认的原因"；不要把默认值抄进去当既成事实
3. 开发中发现的**存量现状与域包硬规则的冲突**（如基类公开 `self.page`、存量用例在测试层
   定位）→ 写进「项目现状偏差」小节，注明"新代码不沿用，见 page_object_guide 文头 ①档"
4. 摘掉 frontmatter 的 `greenfield: true`（删行或置 false）
5. 跑 `python <plugin>/tw/tools/validate_workflow.py --profile <profile>` 确认
   `[greenfield]` warning 已消失（**处置方式是回填，不是删标记**）

不做这一步：下个 feature（很可能是另一个会话）会再选一套风格 → 同项目分叉，
且下次 `/tw:project-scan` 的"先计数再下结论"会把两种写法都数成主流。

## 产出要求（stage8_kb_feedback.md）
```markdown
# <feature> 知识反哺

## 反哺清单
| 知识条目 | 类型（实体/规则/流程） | 目标（KB 页/待办） | 状态 |

## KB 更新记录（auto 模式：改了哪些页 / log 条目）

## 三层回写总核对（项目层 x 条 / 域层 y 条 / KB z 条）

## greenfield 约定回填（仅 profile 标了 greenfield: true 时）
| 维度 | 实际采用值 | 依据文件 | 与 §0 默认是否一致 |
（5 行：定位符风格 / 用例结构 / 命名规范 / fixture 约定 / 断言风格）
- 「项目现状偏差」条目：<n 条 / 无>
- greenfield 标记：已摘除（validate --profile 复查无 [greenfield] warning）
```

## 审查门判据
本地动作逐项有据。远端结果未知时登记待核对，单列外部待办。

## Exit Gate 输入
- 产出物：stage8_kb_feedback.md
- **greenfield 项目额外判据**：「项目约定」5 维已回填（每条注明依据文件）+「项目现状偏差」
  已记 + frontmatter `greenfield` 标记已摘除 + `validate --profile` 复查无 `[greenfield]` warning
  ——缺任一项 → 审查门不通过（本阶段就是它的执行者，不能再往后推）
- 完成后 current_stage=9，工作流结束；dashboard 移入「已完成」桶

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
