# TW Workflow 架构与工程质量审计

**评审基线**　2026-12-23 · 插件 v1.50.0 · 迁移前工作区 · 当前工作区  
**适用读者**　测试负责人、框架维护者、技术栈适配开发者  
**审计方式**　主审复核、三项独立专项评审、临时副本验证。没有改动实现，也没有连接业务系统。

[摘要](#sec1) · [评分](#sec2) · [架构图](#sec3) · [设计优点](#sec4) · [问题清单](#sec5) · [十个场景](#sec6) · [设计取舍](#sec7) · [目标架构](#sec8) · [路线图](#sec9) · [复现记录](#sec10)

<a id="sec1"></a>

## 1　执行摘要

**建议继续投入，优先把“何时可以进入下一步”交给程序判定。** 当前适合由测试工程师监督，在已接入的 Web 项目中使用。建议将无人值守运行限制在试点范围，在失败、审批和产出校验通过验收前，不让工作流的“已完成”单独决定发布。

最值得保留的资产是从业务依据到用例、断言、页面操作、执行证据的追溯关系。比如，录制一条运单查询后，框架会要求核对原始操作，再对照最终代码检查每个步骤和断言。这样能发现“脚本跑通了，却漏掉了一个操作”这类单靠测试结果很难发现的问题。详见 [录制 阶段1 · L123–154](../tw/packs/playwright-python/workflows/record-driven/stages/stage1_capture.md#L123-L154)、[录制 阶段5 · L48–67](../tw/packs/playwright-python/workflows/record-driven/stages/stage5_review.md#L48-L67)。

**最严重的冲突出现在本地验证失败之后。** 全自动命令要求继续回归，状态协议要求回到开发，Web 回归又要求先有通过日志。实际向校验器提交“失败后进入回归”的状态，得到了“应为 4”的错误。工程师必须自行决定听哪一条规则。见 F02。

| 需要做的决定 | 本次证据 | 建议 |
|---|---|---|
| 能否相信严格校验通过 | 两条流程的所有声明产出都为空文件时，严格检查仍返回 0 | 保留结构校验，增加本次执行的内容和关联校验 |
| 能否放心中断后继续 | 半自动先推进指针，再让人审查。未裁决的最终审核可被记录成已完成 | 先保存待审状态，收到决定后再推进 |
| 是否马上合并两条流程 | 起点、审核对象、失败策略不同，指针和看板也已隔离 | 保留两条流程，共享解析、迁移和校验代码 |
| 是否先扩展更多技术栈 | 四个域包静态检查通过，但缺入口的模拟包也通过。新建 Web 工程自带用例触发 3 个错误 | 先打通一个从初始化到失败恢复的可重复样例 |
| 是否改用大型工作流引擎 | 主要缺口集中在本地文件、状态迁移和产出契约 | 先用现有 Python 工具补最小执行层。远端调度有实需再评估 |

本报告列出 **18 项发现，7 项 P1、10 项 P2、1 项 P3**。未发现足以定为 P0 的已证实事故。最先处理 [F01 校验目标](#f01)、[F02 失败路径](#f02)、[F03 待审恢复](#f03)、[F04 空产出](#f04)、[F07 测试预期](#f07)。混合仓库推广前另须处理 [F05 项目选择](#f05) 和 [F06 配置校验](#f06)。

**阅读顺序**　负责人可先看第 2、8、9 节。维护者可从第 5 节的问题编号进入具体文件，按第 10 节复现。文中证据链接指向本仓库的文件和行号。Web、iOS、Android Appium、Airtest 后的数字表示阶段，录制流程单独编号。

**当前使用建议**　对已接入的单栈项目，可从以下方式中选一个开始。手动模式用 `/tw:new-feature waybill_query`，半自动直接用 `/tw:auto waybill_query`。已有稳定 Web 操作可选 `/tw:record-auto waybill_query --single`。三者是不同的启动方式。交接前核对目标任务、最后批准的清单、实际运行数量和失败记录。现阶段不建议仅根据看板勾选发布。[new-feature · L18–31](../skills/new-feature/SKILL.md#L18-L31)、[auto · L33–48](../skills/auto/SKILL.md#L33-L48)、[record-auto · L25–43](../skills/record-auto/SKILL.md#L25-L43)

<a id="sec2"></a>

## 2　评分与适用范围

评分按当前版本的可交付能力给出。9–10 分要求有跨场景的实测和自动回归，7–8 分表示设计明确且部分关键路径有工具保障，5–6 分表示可用但仍需人处理例外，4 分及以下表示关键路径存在可复现阻断。评分表达评审判断，不能换算成成功率。

| 维度 | 分数 / 10 | 置信度 | 主要依据 |
|---|---:|---|---|
| 架构合理性 | 7 | 高 | 三层分别处理流程、技术与项目差异，自动调度另写了执行规则。F05、F13 |
| 模块解耦 | 6 | 高 | 工作流状态隔离，仍共享项目文件。移动端断言引用 Web 规范。F08、F13 |
| 可维护性 | 6 | 高 | 13 个阶段分发器能再生成，阶段映射、门禁和示例多处维护。F10、F13 |
| 可扩展性 | 6 | 中高 | 有能力声明和反向核对，语言与子系统适配仍散落在入口。F05、F06、F13 |
| 可靠性 | 4 | 高 | 默认校验找错位置，失败迁移冲突，空产出可通过。F01–F04 |
| AI 执行稳定性 | 5 | 中 | 有落盘重读与证据约束，指令冲突、上下文负担明确。未做跨模型重复实验。F03、F14 |
| 自动化测试专业性 | 8 | 中高 | 重视用例依据、页面对象、数据可见性、逐步复核。负面断言和修复策略仍有盲点。F07、F10–F11 |
| 用户体验 | 6 | 中 | 有初始化、录制、续跑和小改入口，首次扫描与命令指引会让人走错。F09、F18 |
| 工程成熟度 | 6 | 中高 | 自测与历史基线有价值，当前缺少整条命令链和升级兼容的验收。F06、F12、F17 |
| 跨平台能力 | 6 | 中 | 四套主流程手册齐全，录制只支持 Web，独立审核依赖宿主能力。见第 6 节 |

### 范围与证据等级

- **静态范围**　审计前 Git 跟踪 154 个文件。对 `skills/` 与 `tw/` 下的 137 个文件做清点、结构检查和交叉检索，沿关键路径精读分发器、协议、Python 实现、阶段手册及其引用。另核对插件清单、使用说明、历史基线、设计计划和 Vue 验收样例。个人编辑器配置、会话设置和宣传页不作为运行能力的证据。
- **独立评审**　分为状态与恢复、测试质量、分层与扩展三个方向。主审重新执行高影响反例，查找相反证据。举例说，录制流程确实会拦截缺失文件，问题在于它无法识别已经存在的空文件。
- **证据等级**　“实测”表示直接运行仓库脚本或给出的搜索命令。“静态”表示从控制流或明确指令得出。“推演”表示有触发条件的风险，尚无真实事故证据。各条置信度针对判断本身，未估计生产发生概率。
- **限制**　未调用实际 Claude Code 代理链，未连接浏览器业务页面、数据库、知识库、GitLab、模拟器或真机。未验证真实执行时延、费用、缺陷检出率、多人写入竞争或节省工时。README 的实战描述保留为项目方经验。[插件 · L1–4](../.claude-plugin/plugin.json#L1-L4)、[README · L18–28](../README.md#L18-L28)

<a id="sec3"></a>

## 3　当前架构与依赖关系

### 3.1　架构全景

```mermaid
flowchart TB
  U["测试工程师"] --> H["Claude Code 插件 tw"]
  subgraph L0["L0 · 工作流与工具"]
    C["34 个命令"]
    M["主流程协议与阶段表"]
    R["录制工作流定义与协议"]
    V["Python 初始化、生成器、校验器与静态检查"]
    C --> M
    C --> R
    C -.调用.-> V
  end
  H --> C
  subgraph L1["L1 · 技术栈域包"]
    W["Web · Playwright Python"]
    I["iOS · Appium"]
    A["Android · Appium 或 Airtest"]
  end
  subgraph L2["L2 · 宿主测试仓库"]
    P["根配置与子系统配置"]
    S["两套状态目录、产出与看板"]
    T["页面对象、测试代码与运行命令"]
  end
  P --> C
  M --> W
  M --> I
  M --> A
  R --> W
  C --> S
  V -.检查.-> S
  W --> T
  I --> T
  A --> T
  T --> E["浏览器、设备与测试环境"]
```

架构上的关键区别在于**谁执行规则**。Claude Code 根据 Markdown 指令选择阶段、写文件、启动测试和解释结果。Python 提供部分确定性检查。仓库内没有一个统一程序接收所有推进请求、验证前置条件并提交新状态。以用例开发为例，分发器先读协议，再选项目和域包，写计划、写实现，最后按文字指令更新状态。[ui-test-case · L16–44](../skills/ui-test-case/SKILL.md#L16-L44)、[主门禁 · L32–79](../tw/protocols/gate-protocol.md#L32-L79)、[主校验 · L747–782](../tw/tools/validate_workflow.py#L747-L782)

| 范围 | 文件数 | 实际职责 |
|---|---:|---|
| `skills/` | 34 | 8 个主阶段、5 个录制阶段由生成器覆盖，其余 21 个入口承担接入、调度、工具和反馈等职责 |
| `tw/packs/` | 75 | 四个域包的清单、指令、经验、参考资料，含 Web 录制子树和边界检查工具 |
| `tw/protocols/` | 10 | 主状态与门禁、断言、用例派生、页面采集、源码证据及反馈配置 |
| `tw/workflows/` | 7 | 录制工作流定义、模板、状态、门禁和两份工具 |
| `tw/tools/` | 7 | 初始化、交接、主分发器生成、状态校验和风格检查等 |
| `tw/templates/` | 4 | 新任务状态、项目配置、子系统配置和域包模板 |

这 137 个文件包含 116 份 Markdown、11 份 Python、6 份 YAML、4 份 JSON。Markdown 中既有运行指令也有参考材料。将它们一律当作普通说明文档会低估真实维护成本。

### 3.2　模块依赖

```mermaid
flowchart LR
  GEN["两个分发器生成器"] --> DIS["13 个阶段 Skill"]
  META["auto / continue"] --> FILE["按阶段名直接找手册"]
  DIS --> CFG["根配置、子系统、平台"]
  CFG --> PK["域包清单"]
  PK --> FILE
  REC["录制分发及自动模式"] --> WF["workflow.yaml"]
  WF --> RF["Web 录制手册"]
  FILE --> COMMON["共用派生、断言、页面与证据规范"]
  RF --> COMMON
  RF --> REF["Web 的 PO 指南、经验库和检查器"]
  FILE --> REF
  MOBILE["移动端断言手册"] -.引用字段定义.-> WEB["Web 阶段 3"]
  REG["阶段表、交接表、状态模板"] -.分别维护.-> MAP["阶段号、命令和产出映射"]
  VALID["主流程校验器"] --> MAP
  RV["录制校验器"] --> WF
```

生成器与产物一致，只能证明生成器的内容已同步。主流程的阶段定义还分布在注册表、交接工具、自动循环和校验器中。录制流程已把更多信息放入 YAML，但生成器中仍有执行细节。没有发现需要优先处理的 Python 循环导入。真正增加修改成本的是规则多处重复，以及一条流程的公共字段由另一技术栈手册定义。[主生成器 · L56–74](../tw/tools/gen_dispatchers.py#L56-L74)、[录制生成器 · L83–98](../tw/workflows/record-driven/tools/gen_record_dispatchers.py#L83-L98)、[stage-registry · L48–58](../tw/protocols/stage-registry.md#L48-L58)、[交接生成器 · L19–43](../tw/tools/gen_handoff.py#L19-L43)、[auto · L55–68](../skills/auto/SKILL.md#L55-L68)、[iOS 阶段3 · L66–71](../tw/packs/ios-appium/stages/stage3_assertion.md#L66-L71)

### 3.3　两条工作流

**业务驱动。** 适合需要先厘清规则、验证多个业务分支的功能。图中虚线为手册提出但缺少完整状态迁移定义的回退。

```mermaid
flowchart LR
  B1["1 确认依据与用例"] --> B2["2 准备数据"]
  B2 --> B3["3 设计断言"]
  B3 --> B4["4 计划、审查与编码"]
  B4 --> B5{"5 本地验证"}
  B5 -->|通过| B6["6 回归"]
  B5 -->|修复轮次耗尽| B4
  B5 -.全自动要求失败也继续.-> B6
  B6 -.新用例失败.-> B5
  B6 --> B7["7 汇报"]
  B7 --> B8["8 回填项目约定和业务知识"]
```

**录制驱动。** 适合已能手动走通的 Web 主路径。录制动作需要人在浏览器中完成，`--full` 只改变后续决策方式。代码审核看的是执行修复后留下的版本。[录制定义 · L10–24](../tw/workflows/record-driven/workflow.yaml#L10-L24)、[录制定义 · L65–95](../tw/workflows/record-driven/workflow.yaml#L65-L95)、[录制 阶段1 · L60–72](../tw/packs/playwright-python/workflows/record-driven/stages/stage1_capture.md#L60-L72)、[record-auto · L124–145](../skills/record-auto/SKILL.md#L124-L145)

```mermaid
flowchart LR
  C1["1 人工录制与操作核对"] --> C2["2 场景、依据与数据计划"]
  C2 --> C3["3 设计与实现"]
  C3 --> C4{"4 执行与修复"}
  C4 -->|通过| C5{"5 独立审核"}
  C4 -->|人工或半自动耗尽| C3
  C4 -->|全自动耗尽| STOP["停止并报告"]
  C5 -->|需修且仍有额度| C3
  C5 -->|通过或有记录的人工放行| DONE["完成"]
  C5 -->|超过回拨上限| STOP
  C2 -->|全自动且依据完全降级| STOP
```

### 3.4　状态迁移

图中区分“阶段状态”和“当前阶段指针”。主流程 9、录制 6 表示到达终点。当前的 `done` 表示某个动作结束。例如录制审核发现阻塞项仍会将审核阶段记为 `done`，同时回到开发。[主状态 · L45–68](../tw/protocols/state-protocol.md#L45-L68)、[录制状态 · L70–92](../tw/workflows/record-driven/protocols/state-protocol.md#L70-L92)

```mermaid
stateDiagram-v2
  [*] --> pending
  pending --> in_progress: 进入阶段
  in_progress --> done: 完成本次阶段动作
  pending --> skipped: 跳过并说明原因
  in_progress --> skipped: 跳过并说明原因
  in_progress --> failed: 验证或执行失败
  failed --> in_progress: 修复后重新验证
  done --> in_progress: 录制重做时重新进入
  done --> [*]
  skipped --> [*]
  note right of done
    半自动可能已写 done
    人工裁决仍未结束
  end note
  note right of failed
    主线失败要求回 4
    全自动又要求进入 6
  end note
```

### 3.5　数据与产出流转

```mermaid
flowchart TB
  KB["业务知识、用户确认、需求"] --> CASE["主线 stage1_cases.json"]
  CASE --> DATA["stage2_data.md"]
  CASE --> ASSERT["stage3_assertions.json"]
  DATA --> PLAN["stage4_plan.md"]
  ASSERT --> PLAN
  SRC["前端源码候选、真实页面和已有 PO"] --> PLAN
  CAP["录制脚本与 stage1_record.md"] --> RC["录制 stage2_cases.json 含数据计划"]
  RC --> RP["stage3_plan.md"]
  PLAN --> CODE["页面对象和测试文件"]
  RP --> CODE
  CODE --> LOG["执行日志和失败现场"]
  LOG --> REGR["主线回归与阶段 7 报告"]
  LOG --> REVIEW["录制最终审核"]
  REGR --> KB
  REVIEW --> Q["项目约定、反馈队列和待办"]
  REGR --> Q
```

主线的阶段 4 会回写早期清单中的实现标记，阶段 5 再从磁盘读取。更改原始预期与补充实现细节必须能区分，才能判断“修好了脚本”还是“改变了测试标准”。[stage-registry · L33–46](../tw/protocols/stage-registry.md#L33-L46)、[Web 阶段4 · L113–138](../tw/packs/playwright-python/stages/stage4_case_dev.md#L113-L138)、[Web 阶段4 · L249–253](../tw/packs/playwright-python/stages/stage4_case_dev.md#L249-L253)、[verify · L39–51](../skills/verify/SKILL.md#L39-L51)

<a id="sec4"></a>

## 4　最值得保留的五项设计

| 设计 | 工程价值 | 适用边界与证据 |
|---|---|---|
| **按证据派生用例** | 确认、页面推断、未知和冲突分开处理，可把“缺哪些覆盖”明确交给业务方 | 知识过期仍需人工识别。[case-expansion · L43–56](../tw/protocols/case-expansion-protocol.md#L43-L56)、[Web 阶段1 · L67–95](../tw/packs/playwright-python/stages/stage1_business_context.md#L67-L95) |
| **项目约定与已有问题分开** | 先统计再抽样，核实方法是否有实现。历史写法再常见，也不能自动成为新代码的规范 | 小样本标低置信，首次产出后再回填。[project-scan · L135–166](../skills/project-scan/SKILL.md#L135-L166)、[Web 阶段8 · L30–44](../tw/packs/playwright-python/stages/stage8_kb_feedback.md#L30-L44) |
| **运行证据与页面对象双重约束** | 源码用于找候选，页面用于核实。写完代码和失败修复后分别检查页面对象边界，避免把定位细节散落到测试方法 | 边界扫描只能识别特定语法，不能证明业务断言正确。[source-evidence · L12–36](../tw/protocols/source-evidence-protocol.md#L12-L36)、[Web 阶段4 · L279–298](../tw/packs/playwright-python/stages/stage4_case_dev.md#L279-L298)、[Web 阶段5 · L69–81](../tw/packs/playwright-python/stages/stage5_verify.md#L69-L81) |
| **录制前后分两次查漏** | 人核对工具漏录的动作，独立评审再查代码漏掉的步骤、断言和清理。可维护性建议不应牺牲覆盖 | 审核只能对照已有清单，未录且未补的动作仍会遗漏。[录制 阶段1 · L140–154](../tw/packs/playwright-python/workflows/record-driven/stages/stage1_capture.md#L140-L154)、[审核清单 · L85–91](../tw/packs/playwright-python/workflows/record-driven/references/code_review_checklist.md#L85-L91)、[录制 阶段5 · L54–67](../tw/packs/playwright-python/workflows/record-driven/stages/stage5_review.md#L54-L67) |
| **按风险渐进治理** | 存量问题与新增问题分级，允许说明豁免，域包正反向核对，初始化用排他创建并在异常时清理本次新文件 | 旧项目一次性转严格模式代价高。现有 iOS 历史基线记录 21 个功能、104 条告警，适合从新增差异开始管。[iOS 基线 · L1–6](../baselines/ios-validate-normal-baseline.txt#L1-L6)、[主校验 · L184–193](../tw/tools/validate_workflow.py#L184-L193)、[录制校验 · L424–440](../tw/workflows/record-driven/tools/validate_record_workflow.py#L424-L440)、[初始化脚本 · L70–105](../tw/tools/init_project.py#L70-L105) |

这些机制是项目区别于直接生成一段脚本的主要价值。跨项目能积累的资产包括缺陷模式、证据规则、反例和可执行验收。命令数量本身难以形成同等价值。

<a id="sec5"></a>

## 5　问题清单与验收条件

P0 表示已证实的严重事故或普遍不可用。P1 影响对结果的信任或阻断关键流程，建议在扩大使用前解决。P2 影响特定场景、维护效率或规模化使用。P3 主要影响理解和操作。工作量按一名熟悉项目的工程师估计，包含最小回归测试，不含业务环境等待。不同项可共用实现，工时不宜直接相加。

<a id="f01"></a>

### F01　退出校验可能检查了插件自己的目录

**P1 · 实测 · 高置信 · 0.5–1 人日**

主流程退出第 5 步给出的命令没有传宿主目录。脚本默认使用自身上两级目录，实际为插件的 `tw/`。在副本运行原命令，校验了 0 个功能，报缺少指针及看板，退出 1。即使切到宿主目录执行绝对路径脚本，默认目录仍按脚本位置计算。创建功能与跳阶段的命令已显式传参，说明同一仓库已有正确做法。[主门禁 · L135–138](../tw/protocols/gate-protocol.md#L135-L138)、[主校验 · L747–751](../tw/tools/validate_workflow.py#L747-L751)、[new-feature · L57–61](../skills/new-feature/SKILL.md#L57-L61)、[workflow-bypass · L34–36](../skills/workflow-bypass/SKILL.md#L34-L36)

录制门禁的命令带插件根，生成的阶段指令却使用相对于当前目录的 `tw/...`。插件安装目录与宿主分开时，照抄后一条可能找不到脚本。首次扫描还存在另一种情况，宿主目录和零计数看板已建、尚无任务时，主校验报缺指针，安装 FAQ 又将其视为正常。[录制门禁 · L114–117](../tw/workflows/record-driven/protocols/gate-protocol.md#L114-L117)、[record-dev · L50–55](../skills/record-dev/SKILL.md#L50-L55)、[project-scan · L169–183](../skills/project-scan/SKILL.md#L169-L183)、[主校验 · L249–256](../tw/tools/validate_workflow.py#L249-L256)、[安装 · L75–80](../docs/install.md#L75-L80)

**改进与验收**　统一从生成器和公共调用入口传入插件根、项目根、状态目录和适用的配置，打印实际扫描路径及目标任务。分别在插件目录、宿主目录、第三方工作目录运行，均须命中同一任务。区分“首次接入无任务”和“有任务但指针丢失”，后者继续报错。这能消除误报，也避免误把别处的检查当作本项目验证。

<a id="f02"></a>

### F02　主流程失败后不存在一条所有组件都认可的路线

**P1 · 实测与静态 · 高置信 · 2–4 人日**

| 场景 | 当前指令及后果 | 验证结果 |
|---|---|---|
| 全自动第 5 阶段失败 | 要求保留 failed 并进入 6，状态规则要求回到 4，Web 第 6 阶段要求 PASS | `current_stage=6` 非严格也退出 1，提示应为 4。改为 4 并把 6 置回待执行，严格通过 |
| 从 4 回到验证 | 特殊分支要求将 5 改为执行中，未同时明示把指针改回 5 | 仅改 5 的状态且指针仍为 4，退出 1，提示应为 5 |
| 第 6 阶段发现新用例失败 | 四个域包都指向阶段 5。通用入口阻止重入已完成阶段，跳过命令只向前 | 协议没有给出重新打开阶段 5、使旧回归结果失效的完整操作。属于静态缺口 |

证据见 [auto-full · L39–64](../skills/auto-full/SKILL.md#L39-L64)、[主门禁 · L19–30](../tw/protocols/gate-protocol.md#L19-L30)、[主门禁 · L71–79](../tw/protocols/gate-protocol.md#L71-L79)、[主门禁 · L208–213](../tw/protocols/gate-protocol.md#L208-L213)、[主状态 · L57–68](../tw/protocols/state-protocol.md#L57-L68)、[主校验 · L195–207](../tw/tools/validate_workflow.py#L195-L207)、[Web 阶段6 · L6–24](../tw/packs/playwright-python/stages/stage6_e2e.md#L6-L24)、[iOS 阶段6 · L8–11](../tw/packs/ios-appium/stages/stage6_e2e.md#L8-L11)、[Android Appium 阶段6 · L4–8](../tw/packs/android-appium/stages/stage6_e2e.md#L4-L8)、[Airtest 阶段6 · L4–8](../tw/packs/android-airtest/stages/stage6_e2e.md#L4-L8)。

**改进与验收**　默认让所有模式在本地验证失败时停止正常回归，明确记录“待修复”或“待环境恢复”。需要继续收集诊断时可额外运行诊断套件，单列结果。把重开、修复、重新验证和下游失效实现成一次受检变更。用三种模式分别覆盖 5 失败、重试、6 退 5、修复后重跑，每次落盘都能通过校验，任何失败路径都不能显示为正常通过。

<a id="f03"></a>

### F03　半自动的审查决定可能在恢复时丢失

**P1 · 实测与推演 · 高置信 · 3–5 人日**

主线半自动在出口写 `review_needed=true` 后，先把阶段 N 记为完成并启动 N+1，再让人确认。此时选择退出或窗口关闭，续跑从 N+1 开始，没有明确要求先重放上一次待审项。合成“阶段 3 完成待审、4 执行中”的状态严格通过。按半自动界面把“跳过审查”写入 `bypasses`，又会因阶段 3 已完成而非跳过，在严格模式失败。[主门禁 · L60–78](../tw/protocols/gate-protocol.md#L60-L78)、[auto · L66–93](../skills/auto/SKILL.md#L66-L93)、[continue · L33–53](../skills/continue/SKILL.md#L33-L53)、[主校验 · L209–230](../tw/tools/validate_workflow.py#L209-L230)

录制半自动也可能在最终裁决前写成 6。构造阶段 5 完成且仍需审查，严格通过，恢复入口看到 6 就停止。主线阶段 1 已有单独的审核记录，值得复用。若录制审核有阻塞项，循环先判断回拨，后展示 `fix/accept`，裁决时点也不唯一。主线另有“4a 审后再写代码”和“第 4 阶段结束才暂停”的时间差。以上证明状态允许歧义，未观察到真实用户被跳过审批。[录制门禁 · L61–92](../tw/workflows/record-driven/protocols/gate-protocol.md#L61-L92)、[record-auto · L39–64](../skills/record-auto/SKILL.md#L39-L64)、[record-auto · L108–120](../skills/record-auto/SKILL.md#L108-L120)、[ui-test-case · L38–44](../skills/ui-test-case/SKILL.md#L38-L44)、[Web 阶段4 · L307–324](../tw/packs/playwright-python/stages/stage4_case_dev.md#L307-L324)、[Web 阶段1 · L251–258](../tw/packs/playwright-python/stages/stage1_business_context.md#L251-L258)

**改进与验收**　显式保存待审阶段、子步骤、产出版本、裁决人和结果。半自动先停在 `awaiting_review`，确认后再迁移。全自动的事后复核标记另存。仅跳过完整阶段才写 `bypasses`。在主线 1、3、4a、5 和录制 1e、2、3a、5 各模拟一次退出与重启，恢复后首先出现同一份待审内容，重复确认只生效一次，计划未批时不写实现。

<a id="f04"></a>

### F04　严格校验能接受没有有效内容的“已完成”

**P1 · 实测 · 高置信 · 3–6 人日**

把两套模板的阶段都标为完成，补齐合法时间、介入标记、指针和看板，按清单创建 **12 个主线空文件或 7 个录制空文件**。两边 `--strict` 都返回 0、零告警。即使 JSON 无法解析、测试日志无结论、审核报告为空，也无法从该结果判断。主线在非严格下缺失整个阶段 1 的三份产出只会告警，录制缺少阶段 1 报告则失败。后者说明两条线有意采用不同的存量兼容策略。[Web 包 · L40–48](../tw/packs/playwright-python/pack.yaml#L40-L48)、[录制定义 · L75–83](../tw/workflows/record-driven/workflow.yaml#L75-L83)、[主校验 · L184–193](../tw/tools/validate_workflow.py#L184-L193)、[录制校验 · L230–236](../tw/workflows/record-driven/tools/validate_record_workflow.py#L230-L236)

目前“用例有断言、断言都已实现、录制步骤已实现”主要靠指令和人工或模型复核。即使 `implemented=true`，也不能独立证明对应断言运行过。[Web 阶段3 · L271–288](../tw/packs/playwright-python/stages/stage3_assertion.md#L271-L288)、[Web 阶段4 · L249–251](../tw/packs/playwright-python/stages/stage4_case_dev.md#L249-L251)、[Web 阶段4 · L279–297](../tw/packs/playwright-python/stages/stage4_case_dev.md#L279-L297)、[录制 阶段5 · L55–64](../tw/packs/playwright-python/workflows/record-driven/stages/stage5_review.md#L55-L64)

**改进与验收**　分三层做检查。先查常规文件、非空和 JSON 可解析，再查唯一 ID、有效 `case_id`、每个保留用例至少一条有效断言、阶段性实现标记和数据计划，最后核对测试进程结果、实际执行数、文件版本和审核结论。零执行、全跳过记为未验证。新增任务执行强规则，历史任务按版本或已登记的欠账宽容处理。删一个断言、造一个悬空 ID、换成旧日志、全跳过和空报告均须拦截，并给出具体字段及修复方法。

<a id="f05"></a>

### F05　混合仓库的入口和校验器可能选择不同的项目配置

**P1 · 静态与推演 · 高置信 · 2–4 人日**

扫描会把项目的运行参数、路径和数据层迁往子系统，且告诉用户两套入口都会询问归属。主阶段分发器支持 `subsystem → platform → pack`。录制的创建、自动推进和分发器只读根配置的默认包，主线下一步的占位检查也只看根包。校验器在遍历所有任务之前选一次清单。[project-scan · L53–66](../skills/project-scan/SKILL.md#L53-L66)、[project-scan · L184–190](../skills/project-scan/SKILL.md#L184-L190)、[new-feature · L42–47](../skills/new-feature/SKILL.md#L42-L47)、[ui-test-case · L21–31](../skills/ui-test-case/SKILL.md#L21-L31)、[record-feature · L36–41](../skills/record-feature/SKILL.md#L36-L41)、[record-auto · L34–37](../skills/record-auto/SKILL.md#L34-L37)、[录制生成器 · L58–64](../tw/workflows/record-driven/tools/gen_record_dispatchers.py#L58-L64)、[workflow-next · L39–42](../skills/workflow-next/SKILL.md#L39-L42)、[主校验 · L756–779](../tw/tools/validate_workflow.py#L756-L779)

若默认 Android 而子系统是 Web，录制入口可能提前拒绝。默认 Web 时可能缺少子系统 URL、视口和测试路径，需要重新询问。**四个现有包的八阶段产出清单逐项相同**，因此单一清单目前未造成可见的文件名差异，未来扩展才会放大该问题。

**改进与验收**　共享一个只读配置解析函数，返回来源文件、子系统、端、域包、运行参数和能力。按任务分开校验。使用“根 Android + 子 Web”“根 Web + 子 Android”“同一子系统双端”“单项目”四个夹具，创建、下一步、执行、恢复、校验要选中同一配置。确实不支持的端在写文件前明确停止。

<a id="f06"></a>

### F06　配置不合法时，严格模式仍可能给出通过结论

**P1 · 实测 · 高置信 · 2–4 人日**

| 输入变化 | 观察到的行为 | 根因 |
|---|---|---|
| 显式指定的根配置写 `pack: typo` 或损坏的 YAML | 两次主流程严格校验都返回 0，零告警 | 正则未解析到已安装域包时回落默认清单，YAML 解析异常变成空映射 |
| 对照组，子系统指定不存在的配置和域包 | 返回 1，两个错误均被发现 | 注册表对已解析出的子系统有检查 |
| 模拟包只有八个 `status: implemented` 和空经验文件 | 没有阶段入口、命令和产出清单仍通过严格包检查 | 主校验只对有值的路径检查存在性 |
| 分别改录制定义的终点为 14、审核枚举为非法值、阶段 2 产出为空列表 | 逐项单独变异，三次严格自检均通过 | 检查了阶段必填字段和产出键，未覆盖上述值之间的关系 |

见 [主校验 · L80–117](../tw/tools/validate_workflow.py#L80-L117)、[主校验 · L377–415](../tw/tools/validate_workflow.py#L377-L415)、[主校验 · L453–467](../tw/tools/validate_workflow.py#L453-L467)、[主校验 · L682–703](../tw/tools/validate_workflow.py#L682-L703)、[录制校验 · L98–142](../tw/workflows/record-driven/tools/validate_record_workflow.py#L98-L142)、[录制校验 · L383–456](../tw/workflows/record-driven/tools/validate_record_workflow.py#L383-L456)。上述均为隔离反例，仓库原有四个包的清单自检都通过。

**改进与验收**　明确区分“未传配置”“主动声明兼容旧版”“显式输入无法读取”。后者不得静默回退。校验阶段命令、入口文件、非空产出列表、数量与终点、审查枚举、回拨目标及路径归属。把表内反例加入测试，错误须指明文件、字段和期望值，四个现存包及合法占位包继续通过。

<a id="f07"></a>

### F07　实现细节可能反过来改变原本要验证的业务预期

**P1 · 静态与逻辑反例 · 中高置信 · 2–4 人日**

这是最值得业务负责人参与的一项。源码协议把业务裁决与字段约束分开，阶段 4 也明确不得削弱关键结果的双路验证。但 Web 阶段 4 对长度冲突给出“源码 100，阶段 3 假设 50，按源码改”的例子，未在这一步先判定 50 是临时猜测还是已确认需求。Web 阶段 5 又允许偶发负面断言降为只记录的 `conditional`。录制执行允许正式修订清单后按新版审核。[source-evidence · L12–20](../tw/protocols/source-evidence-protocol.md#L12-L20)、[Web 阶段4 · L113–150](../tw/packs/playwright-python/stages/stage4_case_dev.md#L113-L150)、[Web 阶段5 · L40–52](../tw/packs/playwright-python/stages/stage5_verify.md#L40-L52)、[Web 阶段5 · L83–90](../tw/packs/playwright-python/stages/stage5_verify.md#L83-L90)、[assertion · L36–43](../tw/protocols/assertion-protocol.md#L36-L43)、[录制 阶段4 · L74–80](../tw/packs/playwright-python/workflows/record-driven/stages/stage4_run.md#L74-L80)

**反例**　业务确认“运单备注应最多 50 字”，当前页面实现错误地接受 100 字。如果把原本应失败的 51 字用例改到 101 字，测试可能变绿，缺陷却仍存在。若 50 只是 AI 假设，则按有据可查的实现修订是合理的。风险来自未区分两种依据。本次未认定真实业务已经出现漏报。

**改进与验收**　给预期记录依据类型、来源版本和批准状态，分开保存“批准的期望”“观察到的值”“实现方式”。AI 可修复定位和等待。改变已确认预期、移除断言或降为观察项要展示差异并获得裁决。用上述 50/100 反例和一个纯定位符变更做对照，前者必须保留原失败并列为争议，后者可自动修复。审核能看到修复前后两版清单。

<a id="f08"></a>

### F08　状态写入、跨会话恢复和并发缺少共同的提交边界

**P2 · 实测与推演 · 中高置信 · 4–7 人日**

两套校验器都接受前两阶段同时 `in_progress`，因为只对照第一个未完成阶段。主线还接受未知模式、进行中缺少开始时间。录制回拨超过 2 次在普通模式只告警，代码为人工特许留了口子，实际停止要靠执行者。录制生成器将轮次递增写在模式分支之前，手册则仅在真正回到 3 时计数。[主校验 · L157–207](../tw/tools/validate_workflow.py#L157-L207)、[录制校验 · L183–260](../tw/workflows/record-driven/tools/validate_record_workflow.py#L183-L260)、[录制生成器 · L155–160](../tw/workflows/record-driven/tools/gen_record_dispatchers.py#L155-L160)、[录制 阶段4 · L63–72](../tw/packs/playwright-python/workflows/record-driven/stages/stage4_run.md#L63-L72)

两条流程的状态目录相互独立，但共享项目配置、反馈队列、知识库和目标测试代码。出口先写状态再回写经验和看板，若在中间中断，按新指针恢复可能遗漏回写。录制按名恢复旧任务 A 时，创建步骤可被跳过，指针可能仍指向 B。协议称状态命令可切换任务，但该命令明确只读。[主门禁 · L71–99](../tw/protocols/gate-protocol.md#L71-L99)、[录制门禁 · L72–116](../tw/workflows/record-driven/protocols/gate-protocol.md#L72-L116)、[record-auto · L39–49](../skills/record-auto/SKILL.md#L39-L49)、[录制状态 · L94–102](../tw/workflows/record-driven/protocols/state-protocol.md#L94-L102)、[record-status · L69–72](../skills/record-status/SKILL.md#L69-L72)

**改进与验收**　以工作流、任务名、修订号绑定每次写入。使用短时互斥和版本比较，临时文件原子替换单个状态文件。看板由状态重建，反馈和外部回写使用稳定事件 ID 并可补偿。恢复时显式选择任务并核对指针。分别模拟双写、写状态后中断、A/B 切换、重复恢复，要求旧写入被拒、无重复反馈、看板可重建。同一目录短锁只负责本机并发，多工作副本仍需合并策略。

<a id="f09"></a>

### F09　新工程生成的第一条测试违反本包规则

**P2 · 实测与静态 · 高置信 · 1–2 人日**

空目录初始化成功，再次执行会拒绝覆盖。生成的是 unittest 加 Playwright 的环境冒烟测试，测试方法直接使用页面句柄。对原样工程运行 Web 边界扫描，`tests/test_smoke.py` 第 16、17、20 行出现三个 B1，退出 1。未配置被测地址时，实际执行为 `OK (skipped=1)`，没有验证任何页面。生成器文档对此已有正确提示。[初始化脚本 · L15–65](../tw/tools/init_project.py#L15-L65)、[初始化脚本 · L70–88](../tw/tools/init_project.py#L70-L88)、[project-init · L12–18](../skills/project-init/SKILL.md#L12-L18)、[边界检查 · L117–135](../tw/packs/playwright-python/tools/check_code_boundary.py#L117-L135)

按扫描规则，脚手架已有 Playwright 依赖和 pages 目录，至少得 4 分。它不再符合“信号全 0”的新项目分支。环境补齐又使用 pytest 和页面夹具。这是三套入口的默认约定错位。增量开发只检查本次文件，因此不能断言每次开发都会被阻塞。[Web 包 · L6–15](../tw/packs/playwright-python/pack.yaml#L6-L15)、[project-scan · L83–95](../skills/project-scan/SKILL.md#L83-L95)、[project-scan · L197–213](../skills/project-scan/SKILL.md#L197-L213)、[Web 环境 · L20–33](../tw/packs/playwright-python/tools/env_setup.md#L20-L33)、[Web 环境 · L85–106](../tw/packs/playwright-python/tools/env_setup.md#L85-L106)

**改进与验收**　优先让骨架使用同一运行器和最小页面对象。若保留极简探针，需明确用途、独立目录和扫描范围。通过脚手架标记区分“没有业务样本”和“没有技术信号”。测试初始化、二次拒绝、扫描、首次用例和首次回填，要求全量边界零错误，全跳过显示未验证。

<a id="f10"></a>

### F10　负面断言的时间语义和规范正例不一致

**P2 · 实测与逻辑反例 · 高置信 · 1–3 人日**

“2 秒后没有提示”与“在 2 秒内从未出现提示”是两种需求。如果提示在 0.3 秒出现、0.8 秒消失，先等 2 秒再查数量无法区分它与从未出现。协议允许这一硬等待作为例外，风格检查会无条件报 S011。把 Web 正例两行放入页面对象方法，另触发 S003 和 S041。后两项与代码所放的层和定位符位置有关。风格扫描是独立补扫，不会直接卡住工作流。[assertion · L187–214](../tw/protocols/assertion-protocol.md#L187-L214)、[Web 阶段3 · L184–195](../tw/packs/playwright-python/stages/stage3_assertion.md#L184-L195)、[风格检查 · L429–431](../tw/tools/check_test_style.py#L429-L431)、[风格检查 · L667–680](../tw/tools/check_test_style.py#L667-L680)、[test-style · L30–37](../tw/protocols/test-style-protocol.md#L30-L37)、[test-style · L50](../tw/protocols/test-style-protocol.md#L50)、[ui-test-lint · L20–27](../skills/ui-test-lint/SKILL.md#L20-L27)

**改进与验收**　把正负条件、观察区间、失败策略拆开。终态断言等明确的业务完成信号，全程禁止出现则从触发前记录相关事件。确认 PO 的 `assert_xxx` 兼容策略并让正例随同检查器执行。对未出现、闪现、延迟出现、持续存在四种轨迹验证两种语义，示例不再触发意外错误。[PO 指南 · L25–30](../tw/packs/playwright-python/references/page_object_guide.md#L25-L30)、[Web 阶段4 · L244–248](../tw/packs/playwright-python/stages/stage4_case_dev.md#L244-L248)

<a id="f11"></a>

### F11　共享环境的数据清理和失败证据可能互相覆盖

**P2 · 静态与推演 · 中高置信 · 2–4 人日**

主线已有前置清理与可见性验证，录制有逐条数据计划，iOS 还要求造数与清理的作用域一致。弱点出现在两个任务共用业务键时。录制审核把隔离键列为建议，按同一业务键预清理可能干扰另一任务。Web 的失败钩子按 `item.name` 保存同名文件，采集异常时静默跳过，排障却优先采信该路径。重跑覆盖、同名用例或截图失败可能使旧证据看似属于本轮。[Web 阶段2 · L21–28](../tw/packs/playwright-python/stages/stage2_test_data.md#L21-L28)、[Web 阶段4 · L274–277](../tw/packs/playwright-python/stages/stage4_case_dev.md#L274-L277)、[iOS 阶段2 · L20–27](../tw/packs/ios-appium/stages/stage2_test_data.md#L20-L27)、[录制 阶段2 · L106–123](../tw/packs/playwright-python/workflows/record-driven/stages/stage2_casegen.md#L106-L123)、[审核清单 · L108–118](../tw/packs/playwright-python/workflows/record-driven/references/code_review_checklist.md#L108-L118)、[Web 环境 · L85–101](../tw/packs/playwright-python/tools/env_setup.md#L85-L101)、[dump-artifact · L137–147](../tw/protocols/dump-artifact-protocol.md#L137-L147)、[Web 阶段5 · L22–32](../tw/packs/playwright-python/stages/stage5_verify.md#L22-L32)

**改进与验收**　只读用例可声明无需清理。共享写场景必须有运行归属或专用账号，清理前核对所有权，无法证明归属即停止。现场以运行 ID、完整用例 ID、尝试轮次分目录，采集失败明确标记缺失。两个工作任务使用相同业务键并模拟一次中断及一次截图失败，不能互删数据，也不能读到另一轮的旧图。

<a id="f12"></a>

### F12　版本字段没有形成可执行的升级约定

**P2 · 实测与静态 · 高置信 · 2–4 人日**

安装说明称一次更新影响该机所有项目。根模板写 `core_version: 1.4.0`，Android Appium 包要求最低 1.5.0。用这组值校验正常的在途任务，严格模式通过。两个状态模板都没有保存创建时的插件和域包版本。另有一处直接漂移，README 标 iOS 1.5.0，清单为 1.6.0。插件、内核、域包各自版本可以独立增长，单凭数字不同不能认定运行不兼容。[安装 · L28–50](../docs/install.md#L28-L50)、[根模板 · L5–14](../tw/templates/project_profile.template.md#L5-L14)、[Android Appium 包 · L1–4](../tw/packs/android-appium/pack.yaml#L1-L4)、[主模板 · L1–17](../tw/templates/_template/state.json#L1-L17)、[录制模板 · L1–15](../tw/workflows/record-driven/templates/record_state.json#L1-L15)、[README · L20–25](../README.md#L20-L25)、[iOS 包 · L1–4](../tw/packs/ios-appium/pack.yaml#L1-L4)

**改进与验收**　定义 `core_version` 指的是执行器版本还是配置契约版本。运行记录保存工作流、配置格式、实际插件及域包版本。恢复时给出可继续、需迁移、暂不支持三种结果。用旧模板、新模板和在途回拨任务做双版本测试，旧数据有明确读取策略，不做无提示批量改写。

<a id="f13"></a>

### F13　公共规则分散，自动入口容易绕开正常分发路径

**P2 · 静态与实测 · 高置信 · 4–7 人日**

主分发器根据清单选文件和附件，半自动循环直接列八个文件名。交接文档称映射取自阶段表，生成脚本实际维护自己的常量。iOS 的 runner 注册是可选子步骤，依赖的 `runner_registry` 与 `runner_module_mapping` 只在该手册出现。配置检查将两份模板的字段合并，用指定前缀的正则扫描 Markdown，因此 20 个字段检查通过不代表覆盖了这些可选字段。[auto · L55–68](../skills/auto/SKILL.md#L55-L68)、[verify · L34–43](../skills/verify/SKILL.md#L34-L43)、[stage-registry · L48–51](../tw/protocols/stage-registry.md#L48-L51)、[交接生成器 · L19–43](../tw/tools/gen_handoff.py#L19-L43)、[iOS 包 · L21–24](../tw/packs/ios-appium/pack.yaml#L21-L24)、[iOS 阶段5b · L3–15](../tw/packs/ios-appium/stages/stage5b_register_runner.md#L3-L15)、[主校验 · L444–450](../tw/tools/validate_workflow.py#L444-L450)、[主校验 · L487–524](../tw/tools/validate_workflow.py#L487-L524)

共享协议又将部分字段定义交给 Web 手册，iOS、Airtest 以其为参照，Airtest 还增加了图像阈值、基准设备和特殊路由。录制生成器直接带 Python 录制目标，通用风格检查只搜 Python 文件。对仅含 TypeScript 的目录传入 `--root`，实际返回 2 并提示需要传参。现有四个包以 Python 为主，当前成本有限。[case-expansion · L251–258](../tw/protocols/case-expansion-protocol.md#L251-L258)、[iOS 阶段3 · L66–71](../tw/packs/ios-appium/stages/stage3_assertion.md#L66-L71)、[Airtest 阶段3 · L40–43](../tw/packs/android-airtest/stages/stage3_assertion.md#L40-L43)、[Airtest 阶段3 · L66–73](../tw/packs/android-airtest/stages/stage3_assertion.md#L66-L73)、[录制生成器 · L89–97](../tw/workflows/record-driven/tools/gen_record_dispatchers.py#L89-L97)、[风格检查 · L265–268](../tw/tools/check_test_style.py#L265-L268)、[风格检查 · L951–959](../tw/tools/check_test_style.py#L951-L959)

另一个可直接核对的例子，README 称断言有 13 个字段，Web 字段表从 `id` 到 `stage4_implemented` 实列 14 项，含可选字段。用文字手填总数字很难随契约同步。[README · L87](../README.md#L87)、[Web 阶段3 · L271–288](../tw/packs/playwright-python/stages/stage3_assertion.md#L271-L288)

**改进与验收**　每条流程保留一个结构化阶段定义。让手动、自动、续跑都调用同一阶段入口，交接表由定义生成。公共断言字段上移，平台扩展在包内声明。将扫描器按语言做能力分发。替换一个阶段文件名、加入占位包或可选子步骤后，三种入口须得到相同的可用性、附件和下一步。未支持的语言应报告能力缺失。

<a id="f14"></a>

### F14　固定加载的经验材料可能挤占任务上下文

**P2 · 文本量实测，影响待测 · 中置信 · 2–4 人日**

依照阶段分发器的直接文件引用估算。逐阶段计入该 Skill、两份门禁与状态协议、主线域包清单或录制定义、阶段手册、已列引用和子步骤、经验库。按 UTF-8 读取并统一换行后计 Unicode 字符。未加入项目配置、业务源码、页面快照、阶段产出、递归引用和额外审核对话。可选材料按全部展开计算。

| 流程 | 各阶段分别完整读取之和 | 按路径去重 | 单个最大阶段 |
|---|---:|---:|---:|
| Web 八阶段 | 506,672 | 143,680 | 4，102,871 |
| Web 录制 | 409,193 | 158,776 | 5，98,368 |
| iOS 八阶段 | 175,616 | 49,588 | 4，26,028 |
| Android Appium 八阶段 | 157,146 | 45,195 | 4，24,335 |
| Android Airtest 八阶段 | 157,520 | 45,541 | 4，24,728 |

Web 经验库单文件 36,516 字符。仅它在主线八次完整读取中就占 292,128 字符，约 58%。录制审核子代理还会另读相关材料。上述数字是直接引用的文本规模模型，**不能当作实际 Token、单次上下文峰值、费用或可节省比例**。同会话复用、按需读取与工具截断都会改变结果。[ui-test-case · L33–36](../skills/ui-test-case/SKILL.md#L33-L36)、[Web 包 · L21–24](../tw/packs/playwright-python/pack.yaml#L21-L24)、[Web 阶段4 · L18–24](../tw/packs/playwright-python/stages/stage4_case_dev.md#L18-L24)、[record-dev · L43–45](../skills/record-dev/SKILL.md#L43-L45)、[录制 阶段5 · L38–46](../tw/packs/playwright-python/workflows/record-driven/stages/stage5_review.md#L38-L46)、[Web 经验库 · L1–7](../tw/packs/playwright-python/pitfalls.md#L1-L7)

**改进与验收**　先分出短小的必读规则，再按阶段、组件、错误特征索引经验。保留阶段 5 对当前断言和计划的磁盘重读，版本未变的通用材料才可复用。用同一组任务比较输入量、运行时间、遗漏和返工，只有关键规则命中率没有退步才推广。

<a id="f15"></a>

### F15　反馈与人工介入记录可能高估实际完成度

**P2 · 静态与推演 · 高置信 · 1–2 人日**

主门禁要求域级问题进项目待提交队列，Web 第 8 阶段仍称已写入包内经验库。反馈命令的 API 路径用返回编号和链接确认，浏览器预填或提醒用户转发的路径也有“已提交”指令。用户关掉预填页时，问题可能提前离开待办。另有部分 DOM、路由或源码修订指令直接要求记人工介入，状态协议却将该字段定义为用户实际参与。[主门禁 · L85–99](../tw/protocols/gate-protocol.md#L85-L99)、[Web 阶段8 · L26–28](../tw/packs/playwright-python/stages/stage8_kb_feedback.md#L26-L28)、[feedback · L73–104](../skills/feedback/SKILL.md#L73-L104)、[Web 阶段4 · L119–121](../tw/packs/playwright-python/stages/stage4_case_dev.md#L119-L121)、[Web 阶段4 · L133–136](../tw/packs/playwright-python/stages/stage4_case_dev.md#L133-L136)、[Web 阶段4 · L147–150](../tw/packs/playwright-python/stages/stage4_case_dev.md#L147-L150)、[主状态 · L46–50](../tw/protocols/state-protocol.md#L46-L50)、[Web 阶段7 · L11–20](../tw/packs/playwright-python/stages/stage7_report.md#L11-L20)

**改进与验收**　把本地记录、已准备、已确认发送、已吸收分开，成功回执或人工确认才算已发送。分别记录自动修订与人工裁决。模拟取消、超时、重复提交和独立自动修订，不能丢待办、重复记成功或虚增人工投入。现有“已吸收”去重可保留。[feedback · L14–28](../skills/feedback/SKILL.md#L14-L28)

<a id="f16"></a>

### F16　源码证据入口和验收样例存在不一致

**P2 · 搜索实测与静态 · 高置信 · 1–2 人日**

Web 手册要求根据配置枚举钩子和动态 ID，但工具示例搜索固定的 `data-testid`。在仓库 Vue 样例照抄该命令命中 3 处，动态 `:id` 位于另一个组件，需要再按上下文查找。验收样例期待 4 项。该结果只说明示例命令覆盖不足，完整阅读组件仍有可能识别第四项。[源码索引 · L29–47](../tw/packs/playwright-python/tools/source_index.md#L29-L47)、[Web 阶段4 · L38–50](../tw/packs/playwright-python/stages/stage4_case_dev.md#L38-L50)、[列表页 · L3–15](../docs/验收样例/frontend-demo/src/views/WaybillList.vue#L3-L15)、[表格 · L1–5](../docs/验收样例/frontend-demo/src/components/Table.vue#L1-L5)、[验收样例 · L26–34](../docs/验收样例/README.md#L26-L34)

更关键的是，版本漂移协议定义“源码有、DOM 无、非条件渲染”，样例第 4 步却让人移除源码中的提交钩子。它测试的是相反方向。协议还写录制 3-pre 适用，当前录制手册主要使用录制和页面证据，未列出与主线同等的源码索引步骤。[source-evidence · L7–10](../tw/protocols/source-evidence-protocol.md#L7-L10)、[source-evidence · L38–49](../tw/protocols/source-evidence-protocol.md#L38-L49)、[Web 阶段4 · L140–145](../tw/packs/playwright-python/stages/stage4_case_dev.md#L140-L145)、[录制 阶段3 · L27–46](../tw/packs/playwright-python/workflows/record-driven/stages/stage3_case_dev.md#L27-L46)

**改进与验收**　按配置属性查找，单列动态绑定。使用固定的源码与 DOM 两份输入，分别验证两种缺失方向、条件渲染、自定义属性、组件透传。明确录制是否支持该能力。样例需稳定给出 4 项、其中 1 项动态禁用，只有满足判据的场景才判为疑似漂移。

<a id="f17"></a>

### F17　异常输入和解释器依赖会让校验结果难以解释

**P2 · 实测 · 高置信 · 1–2 人日**

把任一流程的首阶段对象改成非空字符串，两套校验均抛出 `AttributeError`。主线在早期已经记录类型错误，后续自洽检查仍调用了 `.get()`。风格与边界扫描首次读取能处理解码异常，但豁免判断重新读文件时只捕获 I/O 异常。三字节非 UTF-8 样例令两个工具都以 `UnicodeDecodeError` 中止。[主校验 · L157–163](../tw/tools/validate_workflow.py#L157-L163)、[主校验 · L195–202](../tw/tools/validate_workflow.py#L195-L202)、[录制校验 · L200–206](../tw/workflows/record-driven/tools/validate_record_workflow.py#L200-L206)、[录制校验 · L230–235](../tw/workflows/record-driven/tools/validate_record_workflow.py#L230-L235)、[风格检查 · L838–849](../tw/tools/check_test_style.py#L838-L849)、[风格检查 · L869–878](../tw/tools/check_test_style.py#L869-L878)、[边界检查 · L157–164](../tw/packs/playwright-python/tools/check_code_boundary.py#L157-L164)、[边界检查 · L227–236](../tw/packs/playwright-python/tools/check_code_boundary.py#L227-L236)

另有可重复的环境差异。系统 Python 普通运行能读取用户目录中的 PyYAML 6.0.2，隔离参数 `-I` 下不可见，主校验自测出现 9 项断言失败。临时虚拟环境中让同版本依赖对隔离解释器可见，G1–G7 全通过。安装前提未说明这项依赖，实施计划还称校验仅需标准库。[安装 · L5–9](../docs/install.md#L5-L9)、[实施计划 · L7–9](../docs/实施计划-阶段4源码证据通道-2026-12-15.md#L7-L9)、[validate-workflow-selftest · L159–165](../tw/tools/validate_workflow_selftest.py#L159-L165)、[主校验 · L453–467](../tw/tools/validate_workflow.py#L453-L467)

**改进与验收**　声明校验工具环境并在入口检测依赖。结构非法时仅跳过该项后续推导，其他任务继续检查。扫描只解码一次，单列未扫描文件。用坏 JSON、异常阶段类型、非法编码、缺少 PyYAML 和同批正常文件回归，均有短诊断和一致退出码。

<a id="f18"></a>

### F18　轻量入口、恢复方式与命令提示容易误导

**P3 · 静态 · 高置信 · 0.5–1 人日**

阶段表和新建入口把“给已有用例加测试点”指向可脱离工作流的 `/tw:ui-test-case`，它实际上先读当前指针并校验第 4 阶段。另有单独的 `ui-test-extend` 已能处理基于已开发用例的场景扩展。半自动会自行创建任务，若先按手动方式建同名任务，再调用 `auto`，会被提示续跑，而 `continue` 又拒绝手动模式。[stage-registry · L60–66](../tw/protocols/stage-registry.md#L60-L66)、[new-feature · L11–20](../skills/new-feature/SKILL.md#L11-L20)、[ui-test-case · L16–19](../skills/ui-test-case/SKILL.md#L16-L19)、[ui-test-extend · L11–25](../skills/ui-test-extend/SKILL.md#L11-L25)、[auto · L30–45](../skills/auto/SKILL.md#L30-L45)、[continue · L29–35](../skills/continue/SKILL.md#L29-L35)

**改进与验收**　首页按“新功能、已有场景扩展、录制、恢复、诊断”列入口。明确单纯追加一个断言的适用命令，区分两种新建方式，保留已有命令兼容性。用无指针、手动在途、半自动在途、已完成四种状态做文档走查，每条推荐路径都能到达一个合法动作。

<a id="sec6"></a>

## 6　十个场景推演

下面按实际入口、输入、输出与恢复动作推演。表内“低”表示可复用已有工件或重试一步，“中”表示需人工比对或重跑一个阶段，“高”表示可能重新准备数据、重录或重做多个阶段。没有把推演写成端到端实测。

| 场景 | 正常路径 | 异常路径与当前薄弱点 | 建议恢复与成本 |
|---|---|---|---|
| 1．从空目录开发首条 Web 用例 | `project-init` → 配环境 → `project-scan` → 选择创建模式 → 用例 → 回填 | 已实测初始化、拒绝覆盖、空地址跳过和 3 个 B1。脚手架也可能被当成存量。F01、F09 | 保留工程，核实实际运行器、页面对象及配置，再测首条业务用例。中 |
| 2．接入大量历史代码 | 检测信号、按端匹配、计数和抽样、记录偏差、增量重扫 | 两个样本难以代表多个团队；根包与目标子系统可能不一致。既有告警会淹没新增问题。F05、F12 | 按子系统确认配置，记录存量基线，只阻断新增差异。中 |
| 3．完整业务八阶段 | 确认规则与用例 → 数据可见 → 断言 → 计划和代码 → 本地验证 → 回归 → 汇报 → 知识回写 | 计划审核时点分歧，自动失败与回归前提冲突，空文件也可能满足结构校验。F02–F04 | 从最后一份已批准清单恢复，重新取得本次日志和覆盖证据。中至高 |
| 4．完整录制五阶段 | 人工录一遍 → 生成场景和数据计划 → 步骤映射与代码 → 执行修复 → 独立审核 | `--single` 直接继承录制步骤。若叠加 `--full`，操作核对可能仅留痕，审核者看不到从未录入的动作。F03 | 对照原始操作序列，漏录先补录，漏实现回开发，整轮重跑。中至高 |
| 5．关闭会话后续跑 | 读指针、模式、当前阶段、磁盘产出 | 关在提交状态与用户确认之间会跳过待审。按名恢复还可能遇到不同活跃指针。F03、F08 | 先核对任务身份和待审版本。缺证据就从该门恢复，不能仅凭指针放行。中 |
| 6．自动修复持续失败 | 主线或录制内部最多 7 轮，录制回到开发另计次数 | 主线指针与动作分歧。录制人工及半自动回拨，自动执行耗尽直接停；审核需修则可重开，超过 2 次停止。F02、F08 | 核对最后一次真实现场及重试类别，先消除根因再开新轮。高 |
| 7．真实产品缺陷 | 值不符时保存证据，复核业务预期，停止修改脚本 | 元素一直不出现也可能是产品缺陷；若一律归为脚本或环境，容易空转。改写预期会掩盖问题。F07、F10 | 冻结原失败与预期，复核输入、部署版本和业务依据，确认后交产品处理。定位中，等待时间未知 |
| 8．加入 Playwright TypeScript | 定义依赖信号、八个阶段、经验及能力，再运行定义和样例自检 | 阶段路径、生成器、风格扫描、录制语言和初始化支持不对称。模拟空包竟可通过。F06、F13 | 先让新栈通过最小合同测试，再逐项开放录制与自动修复。高 |
| 9．多项目、多版本共存 | 一台机器安装插件，多个项目保留各自配置和历史文件 | 同机更新会影响各项目，跨机器可能版本不同。在途任务无法还原创建时的规则。F12 | 保存版本摘要并以只读方式试解析，先迁移副本，必要时继续使用原运行环境。中至高 |
| 10．知识库缺失、过期或冲突 | 标注依据级别，缺业务信息则收缩范围，冲突提请裁决 | 一条过期但无反证的规则仍可能被当成确认依据。仅有存量用例重叠并不能提供新的业务判据。F07 | 保存来源版本、批准时间和未覆盖列表，重新确认受影响规则后只重建有关用例。低至高，取决于规则影响面 |

**判断时需要保留的例外**

- 阶段 1 的用例文件已有 `review.required/approved/actions`。它是恢复审批的好起点，目前通用续跑没有统一消费该字段。主线 `full-auto` 的“不暂停”和领域手册要求裁决冲突、确认高风险写数据的要求也需要明确优先级。建议风险操作缺许可就停止，日常审查才允许配置为事后查看。[Web 阶段1 · L251–258](../tw/packs/playwright-python/stages/stage1_business_context.md#L251-L258)、[Web 阶段1 · L278–289](../tw/packs/playwright-python/stages/stage1_business_context.md#L278-L289)、[Web 阶段2 · L65–66](../tw/packs/playwright-python/stages/stage2_test_data.md#L65-L66)、[auto-full · L27–44](../skills/auto-full/SKILL.md#L27-L44)
- 录制自动模式已经要求在证据完全降级、环境故障、真实缺陷、校验错误等情况下停止。不能据此推断主线也有同等强制控制。录制的 `--single` 控制派生数量，`--full` 控制暂停策略，两个开关需要组合测试。[record-auto · L26–30](../skills/record-auto/SKILL.md#L26-L30)、[record-auto · L77–84](../skills/record-auto/SKILL.md#L77-L84)、[record-auto · L136–145](../skills/record-auto/SKILL.md#L136-L145)、[录制 阶段2 · L51–73](../tw/packs/playwright-python/workflows/record-driven/stages/stage2_casegen.md#L51-L73)
- Web 回归有不稳定用例的标记、隔离和台账；隔离后的成功率必须与未隔离总量一起展示。一次重跑成功不足以排除真实的间歇性产品缺陷。建议关键业务断言进入隔离时记录负责人、到期日和解除条件。[Web 阶段6 · L32–44](../tw/packs/playwright-python/stages/stage6_e2e.md#L32-L44)、[录制 阶段4 · L42–57](../tw/packs/playwright-python/workflows/record-driven/stages/stage4_run.md#L42-L57)

### 6.1　平台能力与实际交付边界

下表依据清单和阶段手册。主线“8/8”表示八个槽位声明为已实现且文件可定位，不能推导出八个阶段在真实项目里都运行成功。

| 技术栈 | 主线 | 录制工作流 | 主要差异与验证重点 |
|---|---|---|---|
| Playwright Python 1.12.1 | 8/8 | 5/5 | 唯一提供录制、源码索引、PO 边界工具的包。优先补首用、业务预期和失败恢复。[Web 包 · L17–38](../tw/packs/playwright-python/pack.yaml#L17-L38) |
| iOS Appium 1.6.0 | 8/8 | 无 | 支持实时检查和环境补齐，验证通过后有可选 runner 注册，要求三次通过。[iOS 包 · L21–35](../tw/packs/ios-appium/pack.yaml#L21-L35)、[iOS 阶段5 · L38–53](../tw/packs/ios-appium/stages/stage5_verify.md#L38-L53) |
| Android Appium 1.4.0 | 8/8 | 无 | 关注设备池、包名、会话和设备锁。锁由宿主工程提供，不能等同于流程状态文件锁。[Android Appium 包 · L29–34](../tw/packs/android-appium/pack.yaml#L29-L34)、[Android Appium 阶段5 · L6–25](../tw/packs/android-appium/stages/stage5_verify.md#L6-L25) |
| Android Airtest 1.4.0 | 8/8 | 无 | 关注图像阈值、分辨率、模板和基准机型，有明确的失败排查路线。[Airtest 阶段3 · L20–23](../tw/packs/android-airtest/stages/stage3_assertion.md#L20-L23)、[Airtest 阶段5 · L7–28](../tw/packs/android-airtest/stages/stage5_verify.md#L7-L28) |

两种 Android 域包均声明设备接入和页面采集能力，未声明 `env-setup`。引导应依据当前包实际能力生成。Web 与 iOS 环境补齐本身设有逐项确认。[Airtest 包 · L29–34](../tw/packs/android-airtest/pack.yaml#L29-L34)、[Android Appium 包 · L29–34](../tw/packs/android-appium/pack.yaml#L29-L34)、[env-setup · L41–56](../tw/packs/ios-appium/tools/env_setup.md#L41-L56)

### 6.2　新增技术栈、工作流及迁移宿主的成本

| 目标 | 已能复用 | 实际需处理的工作 | 相对成本 |
|---|---|---|---|
| Playwright TypeScript 只接主线 | 命令名称、证据方法、状态形状、Node 依赖信号 | 按现有布局约 10 份基础文件，含清单、经验、8 份手册，另补定位和测试风格规范、运行命令、语言适配及合同测试 | 中高。只做示范可先把未实现阶段明确标成 stub |
| 同时支持初始化与录制 | 录制的 5 个阶段和审核原则 | 加初始化器、TypeScript 录制目标、语法检查、步骤映射、5 份手册及引用。同步核对 `auxiliary.record`、适用清单、生成器和扫描器 | 高。只增加 `pack.yaml` 无法交付全部能力 |
| 第三条工作流 | 已有协议、样例和校验经验 | 若照录制线复制，将再次拥有门禁、模板、调度、看板、生成器和校验器。先核对起点、状态迁移和完成标准是否真的不同 | 高。仅输入不同优先加入口或策略 |
| 迁移至 Codex 等宿主 | Markdown 手册、YAML、Python CLI、领域经验 | 替换插件发现、路径解析、指令装载、暂停交互、工具调用与独立评审。第一阶段可保留原目录读兼容 | 文档与 CLI 复用成本较低，完整行为等价成本中高。没有做跨宿主实测 |

依据见 [包模板 · L12–41](../tw/templates/pack.template.yaml#L12-L41)、[初始化脚本 · L108–115](../tw/tools/init_project.py#L108-L115)、[录制生成器 · L89–98](../tw/workflows/record-driven/tools/gen_record_dispatchers.py#L89-L98)、[录制校验 · L405–440](../tw/workflows/record-driven/tools/validate_record_workflow.py#L405-L440)、[ui-test-lint · L43–61](../skills/ui-test-lint/SKILL.md#L43-L61)、[录制 阶段5 · L28–46](../tw/packs/playwright-python/workflows/record-driven/stages/stage5_review.md#L28-L46)。若宿主不能提供隔离上下文的独立审核，应显式进入待人工审核。让编写者自行审核无法满足当前独立性承诺。

<a id="sec7"></a>

## 7　哪些复杂度值得保留，哪些可以删除

### 7.1　团队规模扩大时先出现什么问题

- **10 个技术栈**　按当前固定八槽，每栈逐段展开会有 80 处主阶段声明。平台专属步骤值得分开；同一个用例字段的解释、失败结果和审批规则不宜逐栈复制。先集中公共契约，用每个包的正反样例验证。
- **100 个命令**　当前 34 个入口并非都冗余。独立录制、扩展、排障和环境检查有不同副作用。风险在于自然语言触发词、帮助信息和相邻命令边界逐渐重叠。首页只列常用任务，各入口从同一份命令表生成适用条件、替代入口和例子。
- **100 人协作**　该数字是压力场景。每人的工作副本有各自的本地指针，不能据此断言会争用同一个指针。真正共享的是进 Git 的任务状态、看板、配置、反馈队列、测试环境和账号。建议先让看板可再生成，按任务拆分反馈，测试数据按所有权隔离，再统计实际合并冲突。[主状态 · L9–17](../tw/protocols/state-protocol.md#L9-L17)、[主门禁 · L81–104](../tw/protocols/gate-protocol.md#L81-L104)、[教程 · L147–158](../docs/使用教程.md#L147-L158)

### 7.2　取舍清单

| 设计 | 决策 | 理由 |
|---|---|---|
| 主线先审计划，录制后审最终代码 | 保留两个流程和各自状态空间 | 主线需要先识别测试目标，录制需要发现执行修复后丢失的步骤 |
| 两套门禁的读写、检查、重试、看板基础逻辑 | 逐步共享最小操作和校验函数 | 允许不同策略，例如主线历史缺文件告警、录制缺文件阻断。先用两条流程的行为测试固定差异 |
| 3 个主线推进循环和多份阶段映射 | 保留外部命令，合并调度实现 | 模式只决定在哪停、什么情况必须停。删除重复路径清单和手工交接映射 |
| Markdown 与 JSON 两份清单 | 保留两种阅读形式，停止分别维护同一事实 | 结构化数据存 ID、预期、实现、审批。人读表按数据生成，手写理由单列保留 |
| 每阶段通读全部经验 | 必须执行的短规则常驻，具体经验按需加载 | 先验证遗漏率和阅读成本，不拿压缩率替代有效性 |
| 每个小改动走完整阶段 | 为已有任务提供受限的增量入口 | 仅数据变体可复用参数化，新增业务规则仍要有依据和断言。增量也要重跑受影响用例。[ui-test-extend · L3–16](../skills/ui-test-extend/SKILL.md#L3-L16) |
| 反复让模型证明自己遵守了规则 | 用工具返回可复核结果 | 文件是否存在、运行目标、退出码、ID 关联和停止条件可重复验证。业务判断留给人和模型 |

<a id="sec8"></a>

## 8　推荐的目标架构

### 8.1　让一个阶段只有一种进入和提交方式

```mermaid
flowchart TB
  HOST["Claude Code / 其他宿主适配"] --> ENTRY["现有命令与交互"]
  ENTRY --> CORE["本地 Python 执行层"]
  DEF["两份独立工作流定义"] --> CORE
  CONF["项目配置、平台、版本与能力"] --> CORE
  CORE --> READY["解析任务并核准本阶段输入"]
  READY --> AI["AI 执行领域手册并提交候选结果"]
  PACK["域包与按需经验"] --> AI
  AI --> CHECK["结构、覆盖、执行结果和变更检查"]
  CHECK --> NEED{"需要人工裁决吗"}
  NEED -->|需要| PENDING["持久化待审版本"]
  PENDING --> USER["确认、修订或拒绝"]
  USER --> COMMIT["核对修订号并提交事件"]
  NEED -->|无需| COMMIT
  COMMIT --> STATE["独立任务状态与历史"]
  STATE --> VIEW["生成看板与报告"]
  STATE --> QUEUE["可重试回写队列"]
  STATE --> CORE
```

建议从现有脚本提取少量函数，以本地 CLI 包装，兼容当前文件布局。没有必要先建常驻服务。下表为建议接口，仓库当前没有这些统一命令。

| 操作 | 输入与输出 | 必须保证的行为 |
|---|---|---|
| `resolve` | 项目根、工作流、任务、子系统、平台 → 有效配置及来源 | 选择明确且可解释，显式坏配置停止 |
| `plan` | 任务快照、模式、阶段定义 → 下一合法动作、必读资料、检查项 | 手动、自动和恢复走同一条路径，待审优先于新阶段 |
| `validate-result` | 本轮任务、清单、代码版本、运行结果 → 结构错误、覆盖差异和未验证项 | 新结果可追溯，空产出、全跳过、旧证据不记通过 |
| `decide` | 审核对象版本、角色、结果、理由 → 决定记录 | 决定绑定具体版本，产出变更时旧裁决失效 |
| `transition` | 任务标识、预期修订号、事件、检查结果 → 下一状态 | 单次提交，重试同一事件不重复推进。失败重开保留历史并使必要的下游证据过期 |
| `reconcile` | 已提交状态、未完成的回写记录 → 看板、待补偿项 | 重建派生数据时不重复造数、发反馈或执行测试 |

**最低限度的数据模型**　保留原有 `current_stage` 和阶段记录以支持旧工具，增加独立的审批状态、测试结果、修订号、尝试次数和来源版本。区分“审核动作完成”“审核结论需修”“本轮测试通过”“人工决定放行”。不要让一个 `done` 同时表达四件事。

例如，半自动第 3 阶段待审时可以先保存下面这份增量信息。它是建议的设计示例，并非现行文件格式。

```json
{
  "feature": "waybill_query",
  "revision": 12,
  "current_stage": 3,
  "phase": "awaiting_review",
  "pending_review": {
    "gate": "assertion_plan",
    "artifact_revision": 4,
    "decision": null
  },
  "verification": { "outcome": "not_run", "attempt": 0 }
}
```

若用户批准版本 4，程序在任务修订号仍为 12 时提交，再把第 4 阶段置为执行中。如果另一会话已改成版本 5，展示差异并重新审查。对真实写操作还需要宿主层约束和 CI 独立复核。仅提供一个可选命令，不能保证所有 AI 写入都经过它。

### 8.2　技术选型建议

| 方案 | 收益 | 成本与采用条件 | 建议 |
|---|---|---|---|
| 小型 Python 执行层 | 确定性迁移、清晰错误、可离线验证 | 要维护两份策略的兼容矩阵，现有脚本可以逐步委托 | 现在做 |
| YAML 定义加结构校验 | 消除映射重复，可生成提示和手册索引 | 对 ID 关联、回退语义仍需代码检查 | 只描述阶段、能力、输入和策略，不设计通用编程语言 |
| 独立工作流引擎 | 服务端排队、长时任务、失败重试与集中调度 | 运维、权限、数据迁移和本地调试成本显著增加 | 出现跨机长任务且本地方案无法满足恢复要求时再评估 |
| SQLite 或集中数据库 | 事务、并发查询与跨项目统计 | 本地库会改变 Git 审阅方式。多人跨机写入还需服务边界 | 先保留文件，用可再生成索引做统计，实测写冲突后决策 |
| MCP 工具封装 | 统一浏览器、设备和其他宿主的调用方式 | 需要生命周期、能力探测、失效降级和版本管理 | 保留现有可选通道，先稳定 CLI，再按需求包一层 |
| 向量检索与多代理扩展 | 可能改善长经验库检索和独立复核 | 召回遗漏、额外费用和非确定性，须有评估集 | 先用标签和关键字索引。仅在最终独立审查等明确收益点使用代理 |

**如果重新设计一次**，第一步会先写六类可执行反例，即“审批未决、验证失败、结果全跳过、配置错误、证据过期、重复提交”。让一个 Web 功能在主线与录制线都能正确处理它们，再把领域手册和移动端经验接到同一组可验证的输入输出上。现有项目可以沿这个顺序渐进改造。

<a id="sec9"></a>

## 9　改进路线与投入决策

### 9.1　如果只有两周

以下按 **1 名维护者、10 个工程人日** 编排，优先解决会直接误导使用者的行为，只承诺最小可验收范围。完整重构按下一阶段安排。

| 日期 | 交付内容 | 依赖与验收 |
|---|---|---|
| 第 1 天 | 统一校验路径和环境检查，建立宿主与插件分目录样例。F01、F17 | 从任意目录均能命中指定任务。缺依赖明确报错，零任务接入不会误报 |
| 第 2–3 天 | 统一主线第 5 阶段失败策略，补重试和 6 退 5 的合法迁移。F02 | 三种模式均测试失败后停止、修复重跑、再次失败。任何写出的状态通过自身校验 |
| 第 4–6 天 | 将主线第 3 阶段、4a、录制最终审核的未决裁决持久化。F03 | 在决定前中断并重启，仍停在原审查点。审批跳过不污染阶段跳过 |
| 第 7–8 天 | 给新增任务补非空、JSON、用例与断言 ID、实际执行数检查。F04 | 第 10 节的空产出反例必须转为失败。历史基线不因已有问题新增阻断 |
| 第 9 天 | 固定业务预期变更流程，减少误放行。F07 | 用已批准的 50 字规则和纯定位变化两个样例验收。前者不可自动改，后者可修 |
| 第 10 天 | 回归、补入口说明、记录未完成范围。F18 | 原有九组检查和新增反例全部符合期望，给出回滚方式及适用范围 |

如果首批试点就是多子系统仓库，将 F05 的统一选包提前，在其通过前只开放已核实的单栈入口。有限人力下可以顺延其他审查点的迁移，明确标注未覆盖模式，不能用一条 Web 演示推断其余平台已就绪。

### 9.2　后续投入

| 窗口 | 重点与先后关系 | 新增工作量估算 | 退出标准 |
|---|---|---:|---|
| 1–2 个月 | 先完成 F05、F06 的配置解析与契约，再做 F08、F12、F13 的共享迁移和兼容。补 F09–F11 的首次使用、规范样例与隔离。把 F14–F17 的低成本修复放进对应模块 | 约 25–38 人日，建议由框架维护者与一位项目测试工程师共同验收 | 录制与主线分别拥有成功、失败、恢复夹具。双端仓、旧项目、空工程可回归。新旧版本差异可解释，典型缺陷不会被自动改绿 |
| 3–6 个月 | 在试点数据支持下，选择一个新语言包或第二宿主验证边界。建立真实项目的成本、覆盖与缺陷对照。按需评估集中调度 | 每个扩展试点约 15–30 人日，另留 5–10 人日观察与复盘 | 新栈依靠已公布的能力入口接入。普通业务包变更无需改动主流程调度。模型、平台与团队成本有可比数据后再决定是否平台化 |

**迁移顺序**　先让新校验只读运行，对比旧结果。随后对新增任务启用严格写入，对历史数据保留版本化读取。再逐条切换命令入口，最后删除重复实现。保留原始状态快照，升级失败时回到旧版与原快照，在确认没有二次造数或重复回写前不自动重放。

### 9.3　如何证明团队真的受益

建议选两类 Web 任务和一类移动任务，分别包含查询、带写入的状态流转、设备或系统差异。挑选难度相近的历史场景做配对，轮换执行者，固定环境、验收标准和业务答案。首批每类可先做 5 对，样本只用于找趋势。先记录现状，再承诺改善目标。

| 指标 | 计算方式 | 防止误判 |
|---|---|---|
| 每条被接受用例的人工分钟 | 需求澄清、录制、审核、修复和后续维护总分钟 ÷ 最终接受用例数 | 同时列出被合并和删除的用例，避免拆分用例虚增产量 |
| 关键缺陷检出率 | 在隔离样例预置的已知业务错误中，被正确测试检出的数量占比 | 独立审核预期。关键缺陷漏检单独报告，不能被大量简单通过冲淡 |
| 首跑与最终通过率 | 分别统计第一次执行和修复后的结果 | 单列失败、跳过、未执行、降级、隔离及人工放行，保留分母 |
| 恢复正确率 | 中断后恢复到正确任务、正确审查点且没有重复副作用的次数 ÷ 中断总次数 | 覆盖状态写入前后、确认前后和回写前后 |
| AI 成本与稳定性 | 每个被接受功能的实际输入输出 Token、耗时中位数与高分位、重跑轮次 | 按工作流、栈、模型和任务分类。相同输入多跑几次，记录关键规则遗漏 |
| 长期维护成本 | 交付后 30 天内定位符修复次数、隔离天数、误报和处理工时 | 和原有用例组用同一口径，单列环境中断 |

**负责人应坚持的底线**　扩大试点前，已知关键缺陷不能因修改测试预期消失，未决审批不能被恢复过程越过，空产出和全跳过不能作为验证通过。先满足这三项，再以实际人工分钟和维护成本决定继续投入的规模。

<a id="sec10"></a>

## 10　验证记录与复现

### 10.1　仓库自带检查

在临时副本执行，系统 Python 3.9.6，PyYAML 6.0.2。第二轮使用同一解释器的临时虚拟环境，仅令现有 PyYAML 在隔离模式可见。未下载依赖、安装插件或更改用户 Python 环境。以下命令以临时副本根为工作目录，`python` 代表该虚拟环境的解释器。

| 检查 | 第二轮结果 |
|---|---|
| `python tw/tools/gen_dispatchers.py --check` | 通过，8 个主阶段一致 |
| `python tw/workflows/record-driven/tools/gen_record_dispatchers.py --check` | 通过，5 个录制阶段一致 |
| `python tw/tools/validate_workflow.py --check-pack --strict` | 通过，4 个原始域包 |
| `python tw/tools/validate_workflow.py --check-profile-contract` | 通过，识别 20 个消费字段，预留字段仅提示 |
| `python tw/tools/validate_workflow.py --check-dump-contract` | 通过，检查协议引用及路径约束 |
| `python tw/workflows/record-driven/tools/validate_record_workflow.py --check-workflow --strict` | 通过，原始定义及引用一致 |
| `python -I tw/tools/check_test_style_selftest.py` | T1–T19 通过 |
| `python -I tw/tools/validate_workflow_selftest.py` | G1–G7 通过。第一轮用户目录依赖不可见，9 个断言失败，见 F17 |
| `python -I tw/packs/playwright-python/tools/check_code_boundary_selftest.py` | S1–S8 通过 |

上述九组验证的是工具自身和现有规范的一部分。主校验器的 G 组聚焦新项目回填与模板，录制定义自检不执行录制流程。仓库中未见把上述命令及两条完整状态链一起运行的 CI 配置，无法判断仓库外是否另有流水线。建议将以下反例按“当前实际结果”和“修复后的预期结果”分别登记，避免只测正常样例。

### 10.2　补充试验对照表

以下为主审补充执行的 **31 个输入组合**，不把其他评审重复执行的同类测试再相加。除标明普通模式的状态检查外，状态与定义用严格模式。退出码 0 表示工具接受输入，1 可能是预期拒绝或未处理异常，2 表示用法或输入错误。每个输入的正确性需结合预期判断。

| 编号 | 构造 | 实际结果 | 说明 |
|---|---|---|---|
| 01–02 | 两套原始模板各建一个正常运行中的任务 | 均 0 | 正常对照 |
| 03–04 | 前两阶段同时执行中，指针为 1 | 均 0 | F08 未检查唯一活跃阶段 |
| 05–06 | 全部完成，清单里的文件都存在但为空 | 均 0 | F04 内容未验证 |
| 07–08 | 阶段 1 完成却没有产出，普通模式 | 主线 0 加 3 个告警，录制 1 | 两种存量策略 |
| 09–10 | 首阶段对象误写为非空字符串 | 均 1，出现 AttributeError | F17 输入错误未干净退出 |
| 11–13 | 主线 5 失败指向 6，普通模式。另测回 4、重试 5 仍指向 4 | 依次 1、0、1 | F02 |
| 14–16 | 主线 3 待审进 4、审查跳过写入阶段跳过、录制 5 待审进 6 | 依次 0、1、0 | F03 |
| 17–18 | 录制回拨计数 2 和 3，后者普通模式 | 0、0 加告警 | 允许人工特许，停止依赖调用方 |
| 19–20 | 主线未知模式、缺开始时间 | 均 0 | F08 |
| 21–24 | 根包名错误、损坏 YAML、错误子系统注册、过低的 core 字段 | 依次 0、0、1、0 | F06、F12，有效反向对照 |
| 25 | 只有 implemented 标识的模拟 TypeScript 包 | 0 | F06 |
| 26–27 | 零计数看板、无任务和指针，分别运行两套校验 | 主线 1、录制 0 | F01，首次接入需单独语义 |
| 28 | 仅有 TypeScript 文件的目录交给风格工具 | 2 | F13，错误提示与参数不符 |
| 29 | Web 负面断言正例嵌入 PO 方法 | 1，S011、S003、S041 | F10 |
| 30–31 | 含非 UTF-8 字节的文件交给两套扫描器 | 均 1，出现 UnicodeDecodeError | F17 |

另做了三次录制定义单字段变异、初始化与二次创建、原样工程边界检查、无被测地址的冒烟执行、默认目录验证及 Vue 样例搜索，结果见 F01、F06、F09、F16。对原始的 34 个 Skill 核对了 frontmatter 名称和目录名，均相符。

### 10.3　复现新工程的规则冲突

在仓库根目录执行以下命令。生成物仅在新建的临时目录中，边界检查在当前版本预期返回 1。无需打开浏览器或安装业务应用。

```bash
sample_root="$(mktemp -d)"
python3 -IB tw/tools/init_project.py --target "$sample_root/demo" --pack playwright-python
python3 -IB tw/packs/playwright-python/tools/check_code_boundary.py --root "$sample_root/demo"
```

### 10.4　复现空产出和失败回拨

以下 Python 片段可在仓库根目录运行，需要当前解释器能导入 PyYAML。它只在系统临时目录创建模拟任务，调用仓库原有校验器，不操作真实测试项目。当前版本应输出两条空产出通过，以及一条失败后进入第 6 阶段被拒绝的结果。

```python
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

root = Path.cwd()
record = root / "tw/workflows/record-driven"
ts = "2026-12-23T09:00:00+08:00"


def run(recording=False, failed=False):
    template = (record / "templates/record_state.json" if recording
                else root / "tw/templates/_template/state.json")
    manifest = (record / "workflow.yaml" if recording
                else root / "tw/packs/playwright-python/pack.yaml")
    validator = (record / "tools/validate_record_workflow.py" if recording
                 else root / "tw/tools/validate_workflow.py")
    artifacts = yaml.safe_load(manifest.read_text(encoding="utf-8"))["artifacts"]
    raw = template.read_text(encoding="utf-8")
    state = json.loads(raw.replace("<feature_name>", "demo_case")
                       .replace("<ISO-8601>", ts))
    state["mode"] = "full-auto" if failed else "manual"
    state["current_stage"] = 6 if failed else len(state["stages"]) + 1
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        task = folder / "demo_case"
        task.mkdir()
        for n, stage in enumerate(state["stages"].values(), 1):
            if failed and n >= 5:
                if n <= 6:
                    stage.update(status="failed" if n == 5 else "in_progress",
                                 started_at=ts)
                continue
            stage.update(status="done", human_intervention=False,
                         started_at=ts, completed_at=ts)
            for name in artifacts[str(n)]:
                (task / name).touch()
        (task / template.name).write_text(json.dumps(state), encoding="utf-8")
        (folder / ".current").write_text(task.name, encoding="utf-8")
        done = int(not failed)
        summary = f"**{done} / 1 完成** | **{1-done} 进行中** | **0 未启动**"
        (folder / "dashboard.md").write_text(summary + "\ndemo_case", encoding="utf-8")
        args = [sys.executable, "-B", str(validator), "--workflows-dir", tmp]
        if not failed:
            args.append("--strict")
        result = subprocess.run(args, capture_output=True, text=True)
        print(template.name, result.returncode, result.stdout.strip())


run()
run(recording=True)
run(failed=True)
```

### 10.5　仍需真实试点回答的问题

1. 把同一条 5 步业务操作分别交给手动、半自动、全自动模式，在哪一步最容易丢失动作或改变预期？应保留原始操作、候选清单、最终代码和测试运行记录做独立比对。
2. 两个工程师各用一个工作副本并行开发同一模块时，反馈、看板和共享数据实际冲突多少次？只有出现稳定的高冲突模式，才值得进一步集中存储。
3. 在真实浏览器和设备上，先限定模型、依赖、应用版本与输入数据，再比较经验库全读和按需读取的差异。至少包含延迟渲染、短暂提示、跨日数据和同名组件。
4. 为各栈各选一个现有项目，从上一版进行中任务恢复。验证升级前后的命令、产出、审批和回退都一致。没有这一层证据前，不应宣称四栈均具备同一水平的生产可靠性。

**最终建议**　保留三层架构、两个工作流和既有命令。把首轮改造的成功标准设成一个别人能重复验证的结果——同一任务无论由谁接手、在哪个目录启动、从哪个审查点恢复，都能回答“批准了什么、实际测了什么、为什么允许继续”。
