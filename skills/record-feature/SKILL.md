---
name: record-feature
description: >
  [TW 录制入口] 初始化一个录制驱动工作流 feature：建目录、写 record_state.json、
  设置 .current 指针、登记 dashboard，然后引导进入阶段 1 录制。
  用「先人工录制一条真实流程，再派生完整用例集」的方式做自动化前调用。
  触发：开始录制工作流 / 新建录制任务 / start record workflow。
---

# /tw:record-feature <feature_name> — 录制驱动工作流入口

> 显式 `--pilot <任务名>` 先按插件 `docs/runtime-pilot.md` 执行 `tw/runtime_cli.py route --entry record-feature --workflow record-driven --feature <任务名> --project-root <宿主绝对路径>`。按返回动作处理，报错即停，禁止进入下方旧流程或读写其指针。旧入口发现 `_tw` 即停止写入。

> 本命令属于**录制驱动工作流**（`tw/workflows/record-driven/`），与 8 阶段工作流
> （`/tw:new-feature`）完全独立：独立状态目录、独立协议、独立看板。两者可并行使用，互不干扰。
> **选哪个**：从零理解业务再写脚本 → `/tw:new-feature`；已能手工跑通一条真实流程、
> 想从它派生整套用例 → 本命令。

## 何时用

- ✅ 能在被测系统上**手工完整跑通一条正向流程**，想从它派生出正向/边界/负面用例集
- ✅ 想要"零推理成本拿到稳定定位符"——人工操作不消耗 token，定位符天然来自真实 DOM
- ❌ 还没有可运行的环境 / 流程本身没跑通 → 先让流程可跑，再录制
- ❌ 给已有用例加测试点 → 直接 `/tw:ui-test-case`
- ❌ 基于已开发完成的用例派生新场景 → `/tw:ui-test-extend --case <TCxx> "<新场景>"`
- ❌ 修 bug / 调试 → `/tw:ui-test-diagnosis`
- ❌ 常规从业务知识出发的 8 阶段开发 → `/tw:new-feature`
- ❌ 只想单独录一段生成代码骨架（不进工作流、不派生用例）→ `/tw:record`
- ❌ 8 阶段工作流的进度查询 → `/tw:workflow-status`

## 参数

- `feature_name`（必填）：snake_case 英文小写（如 `cargo_rule_record`）
- `module_name`（可选）：业务模块名，供阶段 2 收集 KB 依据时定位模块

## 执行步骤

### Step 0 解析项目与任务归属

使用工具虚拟环境，插件及项目路径均传绝对路径。创建前执行 `python -I "<plugin>/tw/runtime_cli.py" resolve --project-root "<项目>" --workflow record-driven --feature "<feature_name>"`。同名任务已存在时加 `--legacy` 读取其绑定。多个候选时请用户选择，按需追加 `--subsystem <名称> --platform <端>`。解析失败立即停止，禁止回退到默认包。新建时将返回的 `binding` 中非空的 `subsystem` 和 `platform` 写入状态顶层，`pack` 也填到顶层供后续核对。按 `sources.pack` 相对项目 `.claude/` 读取选中的配置。录制只允许有录制能力的 Web 包，核实所选配置的 `run.base_url` 后再创建。

### Step 1 检查 feature 是否已存在
读 `.claude/record-workflows/<feature_name>/record_state.json`：
- 存在 + `current_stage < 6`：更新 `.current` 指向它 → `/tw:record-status` 展示 → **停止**
- 存在 + `current_stage == 6`：提示已完成，新 feature 用新名字 → **停止**
- 不存在：继续。**继续前先读 `.current`**——若它指向另一个 feature 且其 `record_state.json`
  的 `current_stage < 6`（进行中），先输出一句警告再创建：
  `⚠️ 当前活跃 feature 为 <旧名>（阶段 <N> 进行中）。创建 <feature_name> 会把活跃指针切到新 feature；如需继续 <旧名>，之后用 /tw:record-status 切回。`
  （仅提示、不阻断——多 feature 可并存，同一时刻只有一个活跃指针。）

> 注意与 8 阶段的区别：录制工作流状态在 `.claude/record-workflows/`，
> **不是** `.claude/workflows/`。同名的 8 阶段 feature 与本工作流互不冲突。

### Step 2 创建目录与 record_state.json
```
mkdir .claude/record-workflows/<feature_name>
```
从本 plugin 模板复制（相对本 SKILL.md `../../tw/workflows/record-driven/templates/record_state.json`；
不确定路径就 Glob 搜 `**/tw/workflows/record-driven/templates/record_state.json`），
替换占位符 `<feature_name>`、`<ISO-8601>` 为实际值（`created` 与 `1_capture.started_at` 同一时间戳）。

**保留模板里已有的非占位值**：`"workflow": "record-driven"` 是校验器用来识别状态文件归属的
字段，**不得删除或改写**；`_schema_notes` 保留作自文档。

### Step 3 设置 .current 指针
写 `.claude/record-workflows/.current` 单行 = `<feature_name>`。
确认 `.claude/record-workflows/.gitignore` 含 `.current`、`page_cache/` 与
`storage_state.json`（无则追加；`page_cache/` 是录制阶段 3 与后续 dump 的产物缓存，
`storage_state.json` 是阶段 1 `--save-storage` 产出的登录态文件——**含 auth token，
不进 git**；见 `tw/protocols/dump-artifact-protocol.md` §7）。
> 该指针独立于 8 阶段的 `.claude/workflows/.current`——切换工作流不影响另一个。

### Step 4 刷新 dashboard.md（强制）
`.claude/record-workflows/dashboard.md` 的"阶段 1 录制"桶新增本 feature，
更新头部统计行与计数。不存在 dashboard → 从本 plugin
`tw/workflows/record-driven/templates/dashboard.md` 复制基础结构再登记。

运行校验确认：
```
python "<plugin>/tw/workflows/record-driven/tools/validate_record_workflow.py" --workflows-dir "<项目>/.claude/record-workflows" --profile "<项目>/.claude/project_profile.md" --feature "<feature_name>"
```
（此处为非 strict 模式；新 feature 处于 `in_progress` 属正常状态，不应有 ERROR。）

### Step 5 引导进入阶段 1
```
✅ 录制工作流 <feature_name> 已初始化。
5 阶段：录制 → 生成用例 → 开发用例 → 执行并修复 → 代码审核（审核通过才算完成）

下一步：确认目标流程能手工跑通（账号/权限/前置数据就绪——本来就熟的可直接录），
然后调用 /tw:record-capture 启动录制，在弹出的浏览器窗口里把正向主流程
干净地操作一遍（异常分支不用录）。
录制窗口里的每次点击都会进代码且不可撤销，试错请留在录制前。

阶段 2 会问派生模式：完整用例集（默认）或 --single 只开发录制的这条
查看进度：/tw:record-status | 自动推进：/tw:record-auto
```

## 反模式

- ❌ 跳过本命令直接调 `/tw:record-capture` → ✅ Gate 会拒绝，先初始化
- ❌ 把状态写到 `.claude/workflows/` → ✅ 录制工作流独立用 `.claude/record-workflows/`
- ❌ 流程没跑通/前置没就绪就开录 → ✅ 先确认能手工跑通（账号/权限/前置数据；本来就熟的可直接录），否则录出来的是"走不通的流程"，试错点击也会全部进代码
- ❌ 一次录多条流程 → ✅ 每次只录**一条正向主流程**，扩展交给阶段 2（这正是本工作流的价值所在）
- ❌ 复用已完成的 feature 名 → ✅ 新 feature 新名字
