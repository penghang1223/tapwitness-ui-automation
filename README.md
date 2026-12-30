# TW Workflow —— 可跨项目泛化的 UI 自动化测试工作流框架

一个 Claude Code plugin：把 UI 自动化开发做成跨项目复用的框架。内置**两条独立工作流**——
从业务知识出发的「8 阶段工作流」，以及从人工录制出发的「录制驱动工作流」。
命令恒定（`/tw:*`），技术栈差异由**域包**吸收，项目差异由 **profile** 吸收。

当前插件版本为 **1.50.0**，授权见 [LICENSE](LICENSE)。

## 架构（三层）

查询 34 个入口的工作流和动作可用 `tw/runtime_cli.py entries --project-root <宿主绝对路径>`。新建、恢复、扩展、录制和诊断分别见[入口说明](docs/runtime-pilot.md)。反馈默认进入本地队列，经脱敏预览、明确授权和回执核对后登记。[反馈操作](skills/feedback/SKILL.md)

```
L0 流程内核（本仓库 skills/ + tw/protocols/ + tw/workflows/ + tw/tools/）
   34 个 /tw:* 命令（8 阶段工作流 25 个 + 录制驱动工作流 9 个）+ 两套状态机协议 —— 换项目换栈都不变
L1 域包（tw/packs/<技术栈>/）
   每技术栈一本"8 阶段作业手册 + 坑点库" —— 换栈换域包
L2 项目适配层（各项目 .claude/project_profile.md + profiles/<子系统>.md）
   目录/命令/数据层/知识库/坑点表 —— 换项目换 profile（多子系统仓库每子系统一份）
```

## 已支持的技术栈

| 域包 | 状态 | 录制驱动工作流 |
|---|---|---|
| playwright-python | ✅ v1.12.1 实战验证（示例项目 多 feature 走完 8 阶段） | ✅ 已实现（5 阶段齐全） |
| ios-appium | ✅ v1.6.0（自 mobile-demo 13 个 skill 重构；项目切换待授权） | ⏳ 未实现（`/tw:record-feature` 会明确拒绝） |
| android-airtest | ✅ v1.4.0（自 base_page_app + demo_mobile 提炼；待真实需求启用） | ⏳ 未实现 |
| android-appium | ✅ v1.4.0（自 demo_web 分支提炼：UiAutomator2 + 包名运行时替换 + 原子设备锁并发） | ⏳ 未实现 |

> 录制驱动工作流的适用范围由 `tw/workflows/record-driven/workflow.yaml` 的 `applies_to_packs` 声明
> （与域包 pack.yaml `auxiliary.record` 能力声明由校验器 W3R 双向对账），目前仅 `playwright-python`。

## 安装（每台机器一次）

```bash
claude plugin marketplace add https://github.com/penghang1223/tapwitness-ui-automation.git
claude plugin install tw@tw-marketplace
```

详见 [docs/install.md](docs/install.md)。**同事使用教程（在哪用/怎么用/FAQ）：[docs/使用教程.md](docs/使用教程.md)**。

## 使用教程（完整流程）

### 第 0 步：项目接入（每项目一次）

> **前置：项目根要有 `CLAUDE.md`。** `/tw:project-scan` 最后会把「TW 工作流章节」写进项目根
> CLAUDE.md——那是**跨会话的说明书**，新会话靠它知道本项目已接入 TW、下一步该敲哪条命令。
> **项目还没有 CLAUDE.md 的话，请先跑一次 `/init` 生成**：扫描不会替你新建这个文件，
> 缺了它这一章节无处追加（profile 与 `.claude/workflows/` 照常生成、命令照常能用，
> 只是每个新会话都得靠人记着命令，插件效率会明显打折）。

> **空目录（还没有测试工程）**：先跑 `/tw:project-init` 创建 Playwright + Python 测试骨架。
> 它只接受不存在或仅含 `.git` 的目录，已有文件时停止、不覆盖；按生成的 README 安装依赖并
> 设置 `TW_BASE_URL`，再执行 `/tw:project-scan`。移动端初始化模板尚未提供。

在 Claude Code 会话里说"接手这个项目"或直接运行：

```
/tw:project-init        空目录先建测试工程骨架（Playwright+Python；已有文件时停止，不覆盖）
/tw:project-scan        检测技术栈 → 匹配域包 → 生成 profile + 脚手架（含环境健康快检）
/tw:env-setup           快检有缺失时：按域包体检清单逐项补齐（依赖/浏览器内核或模拟器/
                        pytest.ini/conftest 钩子/目录/MCP 等；playwright E1–E8、iOS E1–E11），
                        回写 profile
```

多子系统仓库：`/tw:project-scan <子系统名>` 逐个接入，各持一份 profile；
重扫走增量合并，坑点表/项目约定/项目现状偏差/人工确认字段默认保留。

**新项目（greenfield）与差代码**（两块都容易漂）：
- 新项目无存量样本 → 「项目约定」留空，阶段 4 按**域包默认风格基线**写代码
  （四个域包均有 §0：playwright-python / ios-appium 在 `references/page_object_guide.md`，
  android-appium / android-airtest 在 `references/app_page_guide.md`；九项默认值），并在
  `stage4_plan.md` 里逐条标「默认（§0）」。首个 feature 完成后**由阶段 8 回填**
  「项目约定」并摘掉 `greenfield` 标记——回填前 `validate_workflow.py --profile` 会持续报
  `[greenfield]` warning（预期；**处置方式是回填，不是删标记**）。
- 扫描的**质量过滤**：存量写法若违反域包硬规则或 L0 协议，**只进「项目现状偏差」
  （新代码不沿用）**，不进「项目约定」——即使多数存量文件都这么写也不升格。风格优先级是
  三档：**域包硬规则 + L0 协议 > profile「项目约定」（只管可变点）> 域包默认基线**。

### 8 阶段工作流（从业务知识出发）

```
/tw:new-feature <name> 初始化（建 state.json + dashboard 登记，单指针不并行）
```

| 阶段 | 命令 | 做什么 | 门 / 关键纪律 |
|---|---|---|---|
| 1 业务知识 | `/tw:business-context` | **先确认召回来源与范围**（第 0 步：KB 地址/存量代码/额外材料 + 被测模块范围）→ KB 召回 + 页面流程梳理（含异常分支）→ **召回完整性检查**（已确认/UNKNOWN/CONFLICT）→ **用例派生**（full 正向+边界+负面 / single 只出主流程） | **强制前置确认门 + 强制用例审核门**（AI 提议，用户逐条 keep/merge/delete）；无依据不生成，UNKNOWN 不猜 |
| 2 数据准备 | `/tw:ui-test-data` | 定数据方案并**实测可见** | 复用 > 造数 > DB 直插 > 常量；DB 直插须确认 |
| 3 断言设计 | `/tw:ui-test-assertion` | **三维分类**（验证层次 × 严重级别 × 执行强度）+ **两层覆盖**（操作类型 + 交互形态）+ **验证目标决定路由**（关键结果 UI+DB 并举）+ 等待与断言分离 | **强制审查门①**；断言 JSON 13 字段（id/case_id/route/severity/assertion_type/timeout_ms/wait_condition…）；impl 只写验证语义，selector 标「待阶段 4 DOM 核实」 |
| 4 用例开发 | `/tw:ui-test-case` | **4-pre 分级采集 DOM**（缓存/存量 PO 命中→免采；断言密集的新页面→MCP 自动导航/脚本主动采集写入 page_cache；其余→延后标注）→ **4a-0 DOM 冲突对照**（逐条核实；impl 与 **route** 双轨修订，`route_provisional` 可改路由）→ plan → 编码 | **强制审查门②（plan）**；每个定位符标来源，缺页不许猜着写；**「测试方法→PO 方法调用表」每行只能是 PO 方法**；4b 收尾跑 PO 边界机械自检（`check_code_boundary.py`，error 未清零不进阶段 5）；stage3 断言全部实现才能进阶段 5 |
| 5 本地验证 | `/tw:verify` | 首跑 → 失败走探查-修复循环（抓现场 → **按断言三维字段自动归因**：超时→脚本/环境，值不对→产品缺陷，C 类→仅告警 → **按需采集单页 DOM**（写回 page_cache）→ 修 → 重跑） | ≤7 轮，用尽回拨阶段 4；禁放宽断言迁就实现；**全绿后复检 PO 边界**（循环内改过的文件） |
| 6 端到端 | `/tw:ui-test-e2e` | 全量/套件回归 + Allure 报告 + flaky quarantine 四步 | 可 bypass（reason 必填） |
| 7 开发汇报 | `/tw:report` | 完成/覆盖/坑/待确认 4 项 + 人工介入点汇总 | — |
| 8 知识反哺 | `/tw:wiki-feedback` | 业务知识写回 KB（auto/manual/off），闭环回阶段 1 | 完成后强制提示提交 tw_feedback 队列 |

每阶段出口过 **Exit Gate 五步**：写产出物 → 审查门 → 更新 state → 坑点三层路由（项目层 profile / 域层 feedback 队列 / 业务层 KB）→ 刷新 dashboard + validate。

单栈 Web 和混合仓的 Web 端可选[隔离执行层试点](docs/runtime-pilot.md)，支持审批恢复、失败重验与 pytest 回执。新建试点按[逐行执行证据](docs/runtime-evidence.md)校验参数节点、断言和写入清理。四个域包均可解析配置，移动端执行和未传 `--pilot` 的命令继续使用原任务目录。

推进方式：

```
/tw:workflow-next       手动逐阶段（审查门暂停）
/tw:auto                半自动连跑（阶段 1 召回范围补确认 + 阶段 3/4/5 出口暂停审查）
/tw:auto-full           全自动（阶段 5 未通过时停止，复测通过后再回归）
/tw:continue            中断后按原模式恢复
/tw:workflow-status     看进度          /tw:workflow-bypass  跳阶段（留痕）
/tw:ui-test-diagnosis   失败深度诊断    /tw:dump-page        抓页面（批量自动导航 + 单页按需模式）
/tw:live-check          附着已打开的应用实时验证一步操作/定位符（免工作流；当前 ios-appium 提供实现）
/tw:ui-test-extend      基于已有用例派生新场景（只差数据 → parametrize；逻辑不同 → 新建用例）
/tw:ui-test-lint        测试代码规范扫描与分级修复（先 boundary 后 style；存量补扫；不阻塞工作流）
/tw:setup-mcp           核对当前宿主的浏览器、设备和采集能力
/tw:feedback            本地登记、脱敏预览及反馈提交核对
```

### 录制驱动工作流（从人工录制出发，仅 playwright-python）

前提：**先在被测系统手工跑通一条正向主流程**。

```
/tw:record-feature <name>  初始化（独立状态目录 .claude/record-workflows/）
/tw:record-capture         阶段1 录制一条正向主流程（codegen + 后处理 + 登录复用 + 1e 操作序列人工核对）
/tw:record-casegen         阶段2 拆解场景 → 三路依据（KB>DOM>查重）派生用例集
                           → 每条用例制定数据准备/清理计划（data_plan）【强制门】
                           └ --single：只输出录制的这一条用例（不派生，仍走阶段 3-5 开发/执行/审核）
/tw:record-dev             阶段3 开发（3a plan 暂停确认；定位符证据三元组禁猜 + steps→方法覆盖表）
/tw:record-run             阶段4 执行并修复（≤7 轮，用尽回拨阶段 3）
/tw:record-review          阶段5 独立子代理审核跑通后的最终代码（五类检查，逐条对账断言）【强制门】通过即完成
/tw:record-auto <name> [--single]  半自动跑完 5 阶段（1e 操作序列核对/阶段2出口/3a/阶段5出口四处暂停审查）
/tw:record-auto <name> --full      全自动跑完 5 阶段     /tw:record-status  看进度
```

**全自动模式（`--full`）**：四个审查门不暂停、直接按结论推进（每门在阶段条目记 `review_needed=true`
留痕，**不写 `bypasses`**——该数组只记阶段级跳过）；
阶段 5 有阻塞项自动回拨阶段 3 修（≤2 轮，重走开发→执行→审核整轮）；独立子代理审核照常执行（跳过的只是"人看结论"）。
**安全阀不许跳过**（触发即停下报告，不自动继续）：阶段 2 依据降级（`evidence.degraded`）、
阶段 4 归因为环境/真实 bug、validator 报 ERROR、修复轮次超限。
**物理限制**：全自动不包含"录制"动作本身——阶段 1 的 codegen 需要人在浏览器里把正向主流程
操作出来；实际节奏 = 手工跑通流程 → `--full` 启动 → 阶段 1 人工录一遍 → 之后 2-5 全程自动。
首次使用建议先跑半自动，确认三个门的产物质量后再上 `--full`。

核心纪律：阶段 2 边界/负面用例**必须有真实依据**，三路皆空显式降级为只出正向变体——不凭空编造边界值；**每条用例必须有 `data_plan`（数据来源 + 前置清理 + 后置清理），禁止依赖录制残留数据**；阶段 5 断言覆盖对 `stage2_cases.json` **逐条对账**（含 ②.5 数据准备/清理），过度设计类建议永不判阻塞；**阶段 3c 与阶段 5 都跑 PO 边界机械校验**（`tools/check_code_boundary.py`）——测试方法体内不得出现页面句柄/定位符/内联 JS（error），新写 PO 不暴露 `page`、PO 内 JS 须就近注明理由（warning；存量基类已公开 `self.page` 的项目不强制重构，把现状记进 profile「项目现状偏差」），清单 1.11~1.13 判阻塞；录制产物天生是"用例层穿透"形态，提取骨架时必须把 locator 整体搬进 PO。

**`/tw:record`（独立工具）与工作流的关系**：只覆盖阶段 1 的录制+后处理（同一份执行权威 `tools/record.md`），不进状态机、不派生用例；其 `--with-assertion` 产物是**推断级建议**（未经依据核实），正式用例请走 `/tw:record-feature` 阶段 2。

## 两条工作流怎么选

| | 8 阶段工作流 | 录制驱动工作流 |
|---|---|---|
| 起点 | 业务知识召回（读 KB + 页面） | 人工录制一条真实流程 |
| 适用 | 复杂业务规则、需要先理解领域 | 流程已能手跑通，想快速拿到用例集 |
| 定位符 | 阶段 4 **分级采集**真实 DOM（缓存/存量 PO 免采、断言密集页主动采集），缺的由阶段 5 按需采集补齐，逐个标来源 | 天然来自 codegen 真实 DOM，最稳 |
| 用例扩展 | 阶段 1 用例派生（full/single，强制人工审核）→ 阶段 3 断言设计 → 阶段 4 开发 | 阶段 2 从一条录制派生正向/边界/负面，并为每条用例制定数据准备/清理计划 |
| 代码审核 | 审"写码前的 plan"（含 DOM 冲突修订表） | 审**跑通后的最终代码**（独立子代理，五类检查，工作流终点门） |
| 命令 | `/tw:new-feature` … | `/tw:record-feature` … |
| 状态目录 | `.claude/workflows/` | `.claude/record-workflows/` |

两者**完全独立**：独立状态机、独立状态目录、独立看板，可并行使用互不干扰
（录制工作流不修改 L0 任何文件，现有 8 阶段工具链不会扫描到它）。

## 仓库结构

```
.claude-plugin/    plugin + marketplace manifest
skills/            34 个命令 skill（8 阶段 25 + 录制驱动 9；分发器薄壳，统一模板生成）
tw/protocols/      8 阶段工作流协议（state/gate/stage-registry/dump-artifact/test-style/source-evidence）
tw/workflows/      录制驱动工作流定义（record-driven：workflow.yaml + 协议 + 模板 + 校验器）
tw/tools/          validate_workflow.py / gen_handoff.py / gen_dispatchers.py / check_test_style.py
tw/templates/      state.json / profile / pack 模板
tw/packs/          域包（playwright-python ...）；域包内 workflows/record-driven/ 放其录制工作流做法
baselines/         iOS 存量校验基线（迁移安全锚点）
docs/              安装与使用文档
```

## 开发约定（贡献者）

- 阶段分发器由生成器统一模板生成，改完跑 `--check` 防漂移：
  - 8 阶段：`python tw/tools/gen_dispatchers.py --check`
  - 录制驱动：`python tw/workflows/record-driven/tools/gen_record_dispatchers.py --check`
- 域包改动后跑 `validate_workflow.py --check-pack` 自检（C1/C2/C5 + C2R 反向声明校验：
  stages/references/tools 下存在的 .md 必须已声明）；`auxiliary` 能力键是 skills 与域包
  的门控契约——skills 按键存在性决定可用性，不硬编码域包白名单
- 域包内**可执行工具**（`auxiliary` 中指向 `.py` 的键，如 playwright-python 的
  `code-boundary`）改动后必须跑其 fixture 自测：
  `python -I tw/packs/playwright-python/tools/check_code_boundary_selftest.py`
  ——脚本类纪律要 fixture 实证，不能只写在文档里
- L0 规范扫描器改动后跑 fixture 自测：
  `python -I tw/tools/check_test_style_selftest.py`（T1–T19；规则码见
  `tw/protocols/test-style-protocol.md`）
- L0 校验器改动后同样跑 fixture 自测：
  `python -I tw/tools/validate_workflow_selftest.py`
  （当前覆盖 greenfield 约定回填闭环：约定为空报 warning / 已回填不报 / 非 greenfield 不追责 /
  多子系统指名子系统 / `--strict` 升级为失败）
- profile 模板 / 域包 / skill 改动后跑 `validate_workflow.py --check-profile-contract`
  （字段契约：消费方引用的 `run.*`/`paths.*`/`kb.*` 等必须在模板 frontmatter 有定义，
  防 base_url/test_cases 类"消费方存在而模板未定义"漂移；定义未消费仅提示预留）
- 录制工作流定义改动后跑 `validate_record_workflow.py --check-workflow` 自检
- 域包文件禁止写 state.json/.current/dashboard（约束 C3，状态推进归 Exit Gate）——
  录制工作流同样：禁止写 record_state.json/.current/dashboard
- 坑点按三层路由：项目层→profile / 域层→项目待提交队列（`/tw:feedback` 提交后合入 pack）/ 业务层→KB
- **新增/修改录制工作流时不得触碰 L0**（`tw/protocols/*`、`tw/tools/*`、`tw/templates/_template/*`）
  与现有 8 阶段 skill——两条工作流刻意保持零耦合
