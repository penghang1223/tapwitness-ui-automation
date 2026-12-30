---
name: new-feature
description: >
  [TW 入口] 初始化一个新的 8 阶段工作流 feature：建目录、写 state.json、
  设置 .current 指针、登记 dashboard，然后引导进入阶段 1。
  开始任何新功能自动化开发前调用。触发：开始新功能 / 初始化工作流 / start new feature。
---

# /tw:new-feature <feature_name> — 工作流入口

> 显式 `--pilot <任务名>` 先按插件 `docs/runtime-pilot.md` 执行 `tw/runtime_cli.py route --entry new-feature --workflow 8-stage --feature <任务名> --project-root <宿主绝对路径>`。按返回动作处理，报错即停，禁止进入下方旧流程或读写其指针。旧入口发现 `_tw` 即停止写入。

## 何时用

- ✅ 开始一个全新的功能自动化（新测试文件 + 页面对象）
- ❌ 给已有用例加测试点 → 直接 `/tw:ui-test-case`（无需工作流）
- ❌ 基于已开发完成的用例派生新场景 → `/tw:ui-test-extend --case <TCxx> "<新场景>"`（无需工作流）
- ❌ 修 bug / 调试 → `/tw:ui-test-diagnosis`

## 参数

- `feature_name`（必填）：snake_case 英文小写（如 `low_visibility_report`）
- `module_name`（可选）：业务模块名，传给阶段 1

## 执行步骤

### Step 0 解析项目与任务归属

使用工具虚拟环境，插件及项目路径均传绝对路径。创建前执行 `python -I "<plugin>/tw/runtime_cli.py" resolve --project-root "<项目>" --workflow 8-stage --feature "<feature_name>"`。同名任务已存在时加 `--legacy` 读取其绑定。多个候选时请用户选择，按需追加 `--subsystem <名称> --platform <端>`。解析失败立即停止，禁止回退到默认包。新建时将返回的 `binding` 中非空的 `subsystem` 和 `platform` 写入状态顶层，`pack` 也填到顶层供后续核对。按 `sources.pack` 相对项目 `.claude/` 读取选中的配置。

### Step 1 检查 feature 是否已存在
读 `.claude/workflows/<feature_name>/state.json`：
- 存在 + `current_stage < 9`：更新 `.current` 指向它 → `/tw:workflow-status` 展示 → **停止**
- 存在 + `current_stage == 9`：提示已完成，新 feature 用新名字 → **停止**
- 不存在：继续

### Step 2 创建目录与 state.json
```
mkdir .claude/workflows/<feature_name>
```
从本 plugin 模板复制（相对本 SKILL.md `../../tw/templates/_template/state.json`；
不确定路径就 Glob 搜 `**/tw/templates/_template/state.json`），
替换占位符 `<feature_name>`、`<ISO-8601>` 为实际值。

采用 Step 0 确认的任务归属，勿重复选择。

> 字段语义：`human_intervention` = true（用户介入，须配 note）/ false（AI 独立）/ null（未执行）。
> 阶段收尾必须如实填写；阶段 7 汇报依赖此字段汇总介入点。

### Step 3 设置 .current 指针
写 `.claude/workflows/.current` 单行 = `<feature_name>`。
确认 `.claude/workflows/.gitignore` 含 `.current` 与 `page_cache/`（无则追加；
`page_cache/` 是阶段 4/5 的 dump 产物缓存，见 `tw/protocols/dump-artifact-protocol.md` §7）。

### Step 4 刷新 dashboard.md（强制）
`.claude/workflows/dashboard.md` 的"阶段 1"桶新增本 feature（状态 0/8），
更新头部与统计计数（`_template` 不计入）。不存在 dashboard → 用基础结构创建
（头部固定格式 `**X / N 完成** | **Y 进行中** | **Z 未启动**` + 三桶）。
运行 validate（本 plugin `python "<plugin>/tw/tools/validate_workflow.py" --workflows-dir "<项目>/.claude/workflows" --profile "<项目>/.claude/project_profile.md" --feature "<feature_name>"`）确认。

### Step 5 引导进入阶段 1
```
✅ 工作流 <feature_name> 已初始化。
8 阶段：业务知识→数据准备→断言设计→用例开发→本地验证→端到端→开发汇报→知识反哺
现在进入阶段 1，请调用：/tw:business-context <module_name>
查看进度：/tw:workflow-status | 下一步：/tw:workflow-next
```

## 反模式

- ❌ 跳过 /tw:new-feature 直接调阶段命令 → ✅ Gate 会拒绝，先初始化
- ❌ 多 feature 并行 → ✅ .current 单指针；切换 = 更新 .current，旧 feature 保留审计
- ❌ 复用已完成的 feature 名 → ✅ 新 feature 新名字
- ❌ feature 名用中文/大写 → ✅ kebab-case 英文
