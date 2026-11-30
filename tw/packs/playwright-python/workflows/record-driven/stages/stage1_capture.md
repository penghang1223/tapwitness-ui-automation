# 录制工作流阶段 1：录制（playwright-python 域）

## 目标
在可复现的浏览器环境中录制一条人工确认的正向操作序列，保留后续拆解所需的页面与动作依据。

## 前置输入
读取项目 profile 中的运行命令、浏览器配置和 viewport，确认被测入口、演示账号及录制依赖可用。

## 步骤
### 1-0. 前置检查
确认输入齐全。
### 1-a. 依录制协议执行（真相源 record gate-protocol.md §7 阶段 1）
- 1-0 依赖检查缺一即停；**只录一条正向主流程**，异常分支不录；codegen 带 `--viewport-size <run.viewport>`（缺省不得回落 1280×720）；后处理委托 `tools/record.md`（语法/引号/POM/自动复用已有登录方法/storage_state.json 加入 .gitignore）；`stage1_record.md` 登记流程描述与操作序列。
- **1e 操作序列人工核对**：逐条列序号/目标/值请用户确认无遗漏；single 模式无阶段 2 拆解兜底，**不可跳**。
- 1e 属阶段内部子步骤门，暂停机制见 §4.4（semi-auto 在此会停）；不执行 record.md 的 `--with-assertion` 段。

### 1-b. 录制证据与清理
- 按录制指引启动 codegen 并逐步执行已确认的正向流程；记录页面名称、动作、输入数据类别与可见结果，不将密码或令牌写入产物。
- 回看生成代码中每个定位符，确认其对应的页面和目标；录制中途环境异常或页面不可达时停止，记录失败步骤及可用证据，不补造后续动作。
- 操作序列与实际录制不一致时先修正并重新请人核对，再交给后续阶段。浏览器录制工具的用法参见 [Playwright 官方文档](https://playwright.dev/python/docs/codegen)。

## 产出要求
按 workflow.yaml.artifacts.1 写文件。

## 审查门判据
按 workflow.yaml 的 review_gate 执行。

## Exit Gate 输入
- 产出物：见 artifacts.1
- 坑点候选：无新增则显式写「本阶段无新增坑点」。
