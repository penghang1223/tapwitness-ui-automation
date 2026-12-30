---
name: record
description: >
  [TW 录制] 启动浏览器录制工具（Playwright codegen），生成测试代码骨架和页面对象。
  域包按 pack.yaml `auxiliary.record` 能力声明开放（当前仅 playwright-python 声明）。
  触发：录制操作 / record / 录制浏览器 / 生成测试代码。
---

# /tw:record — 浏览器操作录制

> 先按插件 `docs/runtime-pilot.md` 用 `tw/runtime_cli.py route --entry record --project-root <宿主绝对路径>` 查询使用范围。 独立使用，收到 --pilot 时停下说明范围。 禁止推进阶段、改写任务状态或当前指针。

## 何时用

- ✅ 快速生成测试代码骨架（录制用户操作 → 自动生成代码）
- ✅ 阶段 2（数据构造）：录制数据准备操作，生成数据构造脚本
- ✅ 阶段 4（用例开发）：录制测试步骤，生成 Page Object + 测试用例骨架
- ✅ 独立使用：不依赖工作流，快速生成代码片段
- ❌ 复杂交互（多 iframe、动态内容）→ 录制后需人工调整，或直接用 `/tw:ui-test-case`
- ❌ 想从录制派生一整套正式用例 → `/tw:record-feature`（录制驱动工作流：本命令只覆盖其阶段 1 的录制+后处理；用例派生、依据化断言、独立审核、执行修复都在工作流阶段 2-5）
- ❌ 域包未声明 record 能力（pack.yaml `auxiliary` 无 `record` 键）→ 不支持（域包声明该键并提供实现文档即可开放）

## 参数

- `output_name`（必填）：输出文件名（如 `login_flow.py`），不含路径
- `feature_name`（可选）：工作流名称。有则保存到 `.claude/workflows/<feature>/`；无则保存到当前目录
- `--page-object`（可选）：同时生成 Page Object 类（`<output_name>_page.py`）
- `--storage-state`（可选）：保存 `storage_state.json`（用于登录态复用）
- `--url <URL>`（可选）：目标 URL。无则从 profile 读取或询问用户
- `--with-assertion`（可选）：录制完成后自动从操作序列推断验证点，生成断言代码建议 + 断言清单，交给人工审查。**仅推断级建议（未经依据核实）**——正式用例的依据化断言请走 `/tw:record-feature` 阶段 2

## 执行步骤

### Step 1 前置：profile 检查
读 `.claude/project_profile.md`：
- 缺失 → 提示"请先 `/tw:project-scan` 接入框架"
- 存在 → 获取 `pack` 字段

### Step 2 域包能力检查（auxiliary 派生，不硬编码域包白名单）
读本 plugin `tw/packs/<pack>/pack.yaml`：
- `auxiliary` 声明了 `record` 键 → 继续，记下其 `file`（**录制实现文档**，包根相对路径；
  playwright-python 为 `tools/record.md`），Step 4 / 5.3 / 5.4 / 6 均用它
- 未声明 → 提示"当前域包 `<pack>` 未声明 record 能力（pack.yaml auxiliary 无 record 键），不支持录制。"→ **停止**

### Step 3 参数解析与校验
```
1. 解析 output_name（必填，不含路径）
2. 解析 feature_name（可选）
3. 解析 flags：--page-object / --storage-state / --url / --with-assertion
4. 若未指定 --url：
   - 从 profile.run.base_url 读取
   - 或询问用户："请输入目标 URL："
```

### Step 4 委托域包实现
读本 plugin `tw/packs/<pack>/<auxiliary.record.file>`（Step 2 取得的录制实现文档；
相对本 SKILL.md `../../tw/`；不确定路径就 Glob 搜 `**/tw/packs/<pack>/pack.yaml` 定位 plugin 根），按其指令执行。

**传入参数**：
- `output_name`
- `feature_name`（可选）
- `--page-object` / `--storage-state` / `--url` / `--with-assertion`

### Step 5 输出确认

录制完成后输出：
```
✅ 录制完成
━━━━━━━━━━━━━━━━━━━━━━━━━━
生成文件：
  - <output_path>/<output_name>.py
  [- <output_path>/<output_name>_page.py]（若 --page-object）
  [- <output_path>/storage_state.json]（若 --storage-state）
━━━━━━━━━━━━━━━━━━━━━━━━━━
后续建议：
  1. 人工 review 生成代码（codegen 产物不一定最优）
  2. 调整 locator（优先用 getByRole/getByTestId）
  3. 想派生正式用例集 → /tw:record-feature（录制驱动工作流，本次录制可作为其阶段 1 输入）
  4. 仅想完善单条用例 → /tw:ui-test-case
```

### Step 5.3 自动复用已有登录方法

分析录制代码，检测是否包含登录操作：

**检测规则**：
- 连续出现 `fill("...用户名...")` + `fill("...密码...")` + `click("...登录...")`
- locator 或 text 包含关键词：`login`、`登录`、`用户名`、`密码`、`username`、`password`

**若检测到登录操作**：
1. 搜索项目已有的登录方法（见录制实现文档"复用已有登录方法"章节）
2. 按优先级自动选择（auth fixture > LoginPage > api_login），**无需人工确认**
3. 自动替换录制的登录代码
4. 输出替换报告

**若未检测到登录操作**：
- 跳过，直接进入 Step 5.5

### Step 5.4 自动断言生成（若 --with-assertion）

若传入了 `--with-assertion` 参数：

读录制实现文档（`tw/packs/<pack>/<auxiliary.record.file>`）的"自动断言生成"章节，按其指令执行。

**AI 执行**：
1. 从录制代码提取操作序列
2. 按操作类型推断验证点（创建/更新/删除/查询/状态流转）
3. 生成断言代码建议，插入到录制文件中
4. 生成断言清单（`record_assertions.md` + `record_assertions.json`）
5. 输出断言生成报告

**产出**：
- `record_assertions.md`（断言清单，待人工审查）
- `record_assertions.json`（机器读）
- 断言代码已插入录制文件（加注释标记）

### Step 5.5 询问缺失操作

录制完成后，输出 codegen 限制提示，并询问用户：

```
⚠️ codegen 限制提示：
以下操作 codegen 无法录制，需人工补充：
  - 鼠标滚动（wheel）
  - 悬停（hover）
  - 拖拽（drag & drop）
  - iframe 内操作
  - 文件上传/下载

💡 是否有以上操作需要补充？
请描述缺失的操作（如："登录后页面需要向下滚动才能看到提交按钮"）
若无缺失，输入 "无" 跳过。
```

- 用户输入 "无" → 跳到 Step 7（输出确认）
- 用户描述缺失操作 → 进入 Step 6

### Step 6 AI 补充缺失代码

读录制实现文档（`tw/packs/<pack>/<auxiliary.record.file>`）的"后处理：补充缺失操作"章节，按其指令执行。

**传入参数**：
- 录制的代码文件路径
- 用户的自然语言描述

**AI 执行**：
1. 解析用户描述，提取操作列表
2. 读取录制代码，定位插入点
3. 生成对应 Playwright 代码
4. 插入到录制代码中
5. 输出补充报告

### Step 7 最终输出确认
（同 Step 5 输出格式，额外标注：
- 若补充了缺失操作："已补充 N 个操作"
- 若生成了断言："已自动生成 N 条断言，请审查 record_assertions.md"）

## 反模式

- ❌ 完全依赖 codegen 生成代码不 review → ✅ 生成代码需人工调整（locator 优化、断言补充）
- ❌ 录制复杂交互后直接用于生产 → ✅ 复杂场景建议手动编写或 `/tw:ui-test-case`
- ❌ 域包未声明 record 能力就用 `/tw:record` → ✅ 以 pack.yaml `auxiliary.record` 为门控（当前仅 playwright-python 声明）
- ❌ 录制时不关闭无关浏览器标签 → ✅ 录制前关闭无关页面，避免干扰
