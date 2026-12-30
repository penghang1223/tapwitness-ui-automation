# Web 执行层试点操作手册

目前覆盖[架构方案 A–I 的 Web 试点路径](./TW-Workflow-轻量级Python执行层与双工作流改进方案-2026-12-23.md#delivery)。适用单机 macOS/Linux、本地文件系统和标准 pytest 项目。单栈与混合仓都可选择 Web 端。先用宿主副本、专用测试账号和可清理的数据演练。

**新建任务先读[逐行执行证据](runtime-evidence.md)**。两条线的 `init` 均启用 `evidence_level=assertions`。主线阶段 2 增加 `stage2_data.json`，录制阶段 2 使用用例内的 `data_plan`。主线 4a、录制 3a 在原计划旁增加 `execution.json`，先用 `source-index` 检查前端配置，再绑定每行用例和 pytest 节点。实现时接入 `tw_evidence`，验收执行 `validate --require-assertions`。既有试点和迁入任务沿用文件级验证，`--require-assertions` 对这类任务返回 6。

**选择路径**　默认命令仍读写原任务。显式使用 `--pilot <任务名>` 才进入下表分支，任务名只传一次。试点任务保存在宿主 `.claude/tw-pilot/workflows/<任务名>/state.json` 或 `.claude/tw-pilot/record-workflows/<任务名>/record_state.json`。初次创建会在试点根目录增加忽略文件。两条线都按名称访问，不修改旧指针和看板。测试代码、浏览器会话和外部数据仍属于宿主，状态隔离不能代替环境隔离。

| 入口示例 | 试点操作 |
|---|---|
| `/tw:new-feature --pilot waybill` | `8-stage`，`init --mode manual` |
| `/tw:auto --pilot waybill` 或 `/tw:auto-full --pilot waybill` | 直接新建，分别传 `--mode semi-auto` 或 `--mode full-auto`。已存在时停止创建，改用续跑 |
| `/tw:continue --pilot waybill` | 主线自动任务调用 `plan`，按保存模式恢复 |
| `/tw:workflow-next --pilot waybill` | 手动主线执行至当前阶段结束或下个待决点 |
| `/tw:record-feature --pilot waybill` | `record-driven`，`init --mode manual`。单条加 `--single` |
| `/tw:record-auto --pilot waybill [--single] [--full]` | 先 `plan`。只有确认任务目录不存在才新建。默认半自动，`--full` 为全自动，`--single` 决定派生数量。恢复沿用原模式和数量，显式冲突时停止 |
| `/tw:workflow-status --pilot waybill` 或 `/tw:record-status --pilot waybill` | 只读 `plan` 和 `validate`，不执行返回的动作 |
| 13 个阶段命令加 `--pilot waybill` | 先 `plan`，只允许与返回的 `command` 相同的命令。处理本阶段，即使阶段成功也不自行执行下一阶段 |

## 从命令判断下一步

用下方工具环境运行 `tw/runtime_cli.py entries --project-root "$PROJECT"` 列出入口。把 Skill 的 `--pilot <任务名>` 转为 CLI 的 `--feature <任务名>`，`--entry` 仅传目录名。工作流命令可从名称确定所属线。关联辅助命令时显式给出 `--workflow`。每次只取一次路由，得到写入建议后重读 `plan` 的修订号、证据和门禁。

```sh
tw_pilot_task route --entry auto
tw_pilot_task route --entry continue
tw_pilot_task route --entry ui-test-diagnosis
tw_pilot_task knowledge --pack playwright-python --term iframe --limit 3
```

| 意图 | 入口与处理 |
|---|---|
| 新建 | new-feature、auto、auto-full、record-feature、record-auto。仅收到 init 建议后核对绑定、模式并显式创建。存在同名旧任务时先对照 |
| 恢复 | continue、workflow-next、record-auto 按保存模式恢复。两线状态查询只读，workflow-bypass 返回 stop。待审或运行中时先处理待决事项 |
| 追加 | ui-test-extend 先列影响和复测计划，业务预期变更重新审批。独立实现使用单独的任务和变更记录 |
| 录制 | record 独立使用。record-capture 属于具名录制任务，导入脚本必须重走脚本检查和录制核对 |
| 诊断 | ui-test-diagnosis、ui-test-lint 仅给出证据和候选。live-check、dump-page 关联时记录 workflow、feature、revision 与 attempt，缺少运行号时明确写“独立观察” |
| 工程及反馈 | project-init、project-scan 作为工程操作单独执行。env-setup、setup-mcp 先检查可用能力。feedback 先本地预览 |

两条线的阶段入口按清单核对阶段和命令。路由不会初始化工程、启动浏览器或提交结果。缺少具名任务、过期阶段、绑定冲突时停止，禁止自动切换旧任务。旧状态更新脚本遇到 `_tw` 或试点路径时拒绝写入。试点产物新增字段以 [执行证据](runtime-evidence.md) 为准。

插件经验查询按域包读取 `pitfalls.md` 表格，默认最多 5 条，可重复传 `--term` 取交集。返回来源路径、行号、内容 ID 和原文摘要，按需展开对应行。原文变更后重新查询，项目约定与当次失败现场仍需单独核验。

阶段 8 和录制审核发现可复用经验时，按 [反馈入口](../skills/feedback/SKILL.md) 用 `tw/tools/submit_feedback.py --project-root "$PROJECT" --enqueue "阶段" "现象" "根因" "对策" "平台" "$FEATURE"` 先写本地。传入前先脱敏。已确认的远端链接和结果未知的提交都进入台账，未知结果先核对远端再操作。默认关闭主动提交。框架发布后按已吸收标识核对版本，单独标注已吸收。

## 工具准备

按[安装说明](install.md)准备独立工具环境。`TW_PLUGIN` 为本插件根，`PROJECT` 为测试项目根，`TW_VENV` 为工具环境，`HOST_PYTHON` 为宿主项目已配置 pytest 的解释器。均用绝对路径。工具环境要求 Python 3.9+ 与 [PyYAML](../tw/runtime/requirements.txt)。宿主 `.claude/project_profile.md` 必须有合法的 YAML 头，选中的包须为 `playwright-python`。新建录制任务还要求所选配置提供有效的 HTTP 或 HTTPS `run.base_url`。

以下命令展示内部调用方式，用户通过 Skill 使用时由调用方组装参数。先确认插件和宿主根，禁止通过当前工作目录猜测任务。示例使用 Bash 或 zsh。

```sh
tw_pilot_task() {
  "$TW_VENV/bin/python" -I "$TW_PLUGIN/tw/runtime_cli.py" "$@" \
    --project-root "$PROJECT" --workflow "$WORKFLOW" --feature "$FEATURE"
}
WORKFLOW=8-stage
FEATURE=waybill
tw_pilot_task doctor
tw_pilot_task init --mode semi-auto
tw_pilot_task plan
```

录制示例使用 `WORKFLOW=record-driven` 和 `tw_pilot_task init --mode semi-auto --single`。`doctor` 仅检查本地工具、定义和配置，不启动浏览器、设备或宿主测试。`plan` 返回实际目录、修订号、模式、阶段、手册、候选文件、待审对象及动作。读取 `directory` 下的产物，不要把示例里的修订号当作默认值。

## 混合仓和版本检查

例如根配置使用下列 YAML 头。为避免选错项目，先运行 `resolve` 检查实际来源。这里根默认包为 iOS，录制明确选择 sales 的 Web 端。

```yaml
---
profile_schema: 1
pack: ios-appium
subsystems:
  sales: {pack: playwright-python, profile: profiles/sales.md}
  ops: {pack: ios-appium, profile: profiles/ops.md}
pilot_modes:
  8-stage: [manual, semi-auto]
  record-driven: [semi-auto]
---
```

对应 `.claude/profiles/sales.md` 的 YAML 头如下。另一个子系统 `profiles/ops.md` 需声明 `subsystem: ops` 与 `pack: ios-appium`。

```yaml
---
subsystem: sales
pack: playwright-python
platforms: [web, android-appium]
pack_by_platform: {web: playwright-python, android-appium: android-appium}
paths: {test_root: sales/tests}
run: {base_url: "https://sales.example.test"}
---
```

```sh
WORKFLOW=record-driven
FEATURE=sales_query
tw_pilot_task resolve --subsystem sales --platform web
tw_pilot_task init --subsystem sales --platform web --mode semi-auto
tw_pilot_task plan
```

在 Skill 入口可用 `/tw:record-auto --pilot sales_query --subsystem sales --platform web`。创建时将这两个选项传给 CLI。只有一个候选时自动选择，多个则让用户选择。移动端可通过主线 `resolve` 查看可用能力，不创建试点任务。禁止用默认包覆盖未知平台。已有原任务使用 `resolve --legacy`，已有试点使用 `plan`。两条线的旧校验脚本传入 `--profile` 后会逐任务选包。

- `binding` 展示子系统、平台和包。`sources` 中的文件名相对项目 `.claude/`。从选中配置读取运行、目录、数据层及前端配置，从根读取共享知识库、同步和反馈。多子系统试点必须声明 `paths.test_root`。命令行文件参数仍相对宿主根，测试与回归文件均须在该测试目录下，例如 `--test sales/tests/test_query.py`。
- `pilot_modes` 仅限制新建。未列出的工作流默认允许三种模式，设为空数组关闭该线试点新建，已有任务不回退旧版。遇到全自动未开放时不得悄悄改为手动。
- 状态保留插件、内核、工作流、域包和配置格式版本。内核兼容级别为 1.5.0，历史配置中的 `core_version` 单独展示。版本比较按三个数字段进行。任务绑定、有效配置或契约发生变化时停止，先恢复原组合或另建任务。其他子系统的修改不会改变本任务的绑定。
- 早期试点没有绑定字段，只允许在原单栈配置未变时续跑，版本显示未知。已有任务不得通过修改存档强行更换平台。

## Skill 执行约定

进入试点后停止使用原入口的状态写入步骤。每轮先调用 `plan`，读取 `tw/packs/playwright-python/` 下的 `handbook` 和清单声明的必读附件，保留业务证据、数据授权、人工录制、页面对象边界检查及独立审查要求。把手册中的任务目录替换为 `directory`，只对该目录生成候选产物。禁止模型手改状态、伪造决定或用旧日志替代本次运行。

提交、审批、预约、释放、运行、中断和重试都带 `--revision <plan 返回值> --op-id <唯一操作号>`。首次调用生成新操作号。只有响应丢失、参数完全相同时才重用原操作号。返回 `replay=true` 表示历史回执，重新 `plan` 获取最新动作。以下变量均从实际返回值或明确的用户决定取得。

```sh
tw_pilot_task submit --revision "$REV" --op-id "$OP"
tw_pilot_task decide --revision "$REV" --op-id "$OP" --digest "$DIGEST" --decision approve
tw_pilot_task reserve --revision "$REV" --op-id "$OP" --test tests/test_waybill.py --source pages/waybill.py
tw_pilot_task submit --revision "$REV" --op-id "$OP" --test tests/test_waybill.py --source pages/waybill.py
tw_pilot_task run --revision "$REV" --op-id "$OP" --python "$HOST_PYTHON"
tw_pilot_task run --revision "$REV" --op-id "$OP" --python "$HOST_PYTHON" --suite tests/test_search.py
tw_pilot_task submit --revision "$REV" --op-id "$OP" --reviewer "$REVIEWER" --conclusion needs_fix
tw_pilot_task retry --revision "$REV" --op-id "$OP" --reason "已核对环境并修复"
tw_pilot_task validate --require-pass
```

以上是各动作的独立例子。每个动作执行后重新读取 `plan`，不要整段顺序执行。自动入口在收到可执行动作时继续，遇到待审、阻塞、未结运行、错误或终态时停止。手动入口每次只处理当前阶段。试点不支持跳阶段，不要对试点任务调用旧版跳过命令。

| 返回动作 | 如何处理 |
|---|---|
| `submit` | 按阶段生成 `files` 后提交。主线第 1 阶段手动召回前先确认范围，录制 1 需要真实 `recorded/*.py`。用例、断言结构遵守现有手册。录制 5 须独立审核最终代码，提交审核报告并附 `--reviewer` 及 `--conclusion pass` 或 `needs_fix` |
| `plan_code` | 只写并提交计划，不写实现。手动和半自动先等审批 |
| `implement` | 读取已批准计划，先用 `reserve` 预约文件，成功后再开发并执行包内边界检查。逐项更新用例的 `implemented`，主线断言更新 `stage4_implemented`。用新的修订号和操作号提交与预约一致的清单，重复传 `--test`、`--source` 列全相关测试、PO、夹具等项目内 Python 文件 |
| `await_decision` | 展示 `pending_review.gate` 对应内容和差异。必须先收到用户决定，再用 `pending_review.digest` 提交 `approve` 或 `revise`。退出只停止。验证或最终审核需修用 `fix`。最终审核有阻断时禁止批准，人工放行须 `accept --reason ...`，质量检查仍不通过 |
| `run` | 仅经授权执行宿主测试。主线 5 和录制 4 使用已绑定的测试文件。主线 6 另用可重复的 `--suite` 明确回归文件。每次都产生独立 JUnit 报告及日志，缺报告、零执行、异常、失败或跳过都不能通过 |
| `blocked` | 停止循环，展示 `reason`、`run_result` 和日志。产品问题保留原反例，环境问题先修复。确实具备重试条件后调用 `retry --reason ...`。达回拨上限或录制全自动修复耗尽后停止自动处理 |
| `reconcile_run` | 上次运行未结。检查对应进程、`.runs/<操作号>/` 和外部数据，仍在运行就等待。仅在确认进程结束并核对副作用后执行 `interrupt --reason ...`，再决定是否重试。此操作也需要新操作号与当前修订号 |
| `finished` | 停止并显示结果。执行 `validate --require-pass` 复核当前产物及声明过的代码。带风险放行单列 |

主线半自动依次审 1、3、4a、5，手动审 1、3、4a。录制手动和半自动审 1e、2、3a、5。录制全自动仍要求真实录制，单条模式须核对 1e。证据降级时全自动不得继续。主线和录制全自动的常规人工审查可延期，不能因此伪造批准。状态或修订号没有进展时停止自动循环。

**失败处理**　首跑加 7 轮修复后，主线重开 4 并等待确认，录制手动与半自动回 3，全自动停止。录制执行失败与审核需修最多合计回拨两次。主线 6 的失败保守地重开 5，尚不能自动区分新测和存量失败。业务预期、强度、数据行或已提交的关键材料变动会阻止继续，先保存差异。仅候选内容变化可退修，已经冻结的业务基线有实质修改时，另建试点任务走新审批，禁止删除历史。

**返回码**　0 表示操作完成，仍需读取动作。2 为调用方式错误，3 为输入、配置或契约异常，4 为冲突，5 为文件或进程错误，6 为运行未通过或流程阻塞。6 可能已经保存失败状态，先 `plan`。`validate` 只检查一致性，质量判定用 `validate --require-pass`。

## 共享代码与看板

两条线按同一宿主根协调。开发前用相对路径声明文件，可包含尚未创建的 Python 文件。查看 `plan.reserved`，清单有变就重新预约完整集合。路径比较忽略大小写，拒绝符号链接及已有硬链接。兼容早期未预约任务，直接提交时也会检查并登记占用，但无法保护提交前的编辑。运行中的回归文件也参与冲突检查。返回 4 时先核对占用者，禁止绕过预约直接改文件。

完成后释放占用。阻塞任务若需长期搁置，核实进程已停且修改已保存后可执行 `tw_pilot_task release --revision "$REV" --op-id "$OP" --reason "暂停修复"`。释放后任务仍处于阻塞，返回 6，核对 `committed=true` 和 `reserved=[]`。重新 `retry` 时再次检查冲突。预约只约束使用同一试点工具的任务，不能阻止编辑器、旧入口或其他机器改代码。pytest 执行期间不持宿主锁。

每次提交后从本线试点状态重建 `dashboard.md`。看板只表示流程进度，带风险放行单列。出现 `dashboard_warning` 时状态已提交，先 `plan`。使用 `tw_pilot_task reconcile` 只读检查整条线，即使传入任务名也不会缩小范围。用 `tw_pilot_task reconcile --apply` 重建。本地手改看板会阻止覆盖，先把手改版另存并移出该路径。两条线均不依赖试点 `.current`。

## 备份与恢复试点状态

在稳定阶段执行 `tw_pilot_task backup --revision "$REV"`，保存返回的 `digest`。仅备份当前状态 JSON 到任务的 `.recovery/latest.json`，包含待审候选摘要、历史和操作回执。另行保留产物、宿主代码和运行证据。存在未结运行时不能备份。下次尝试写入新状态前，包括启动 pytest 前，旧备份即失效。继续推进后如需备份请重新执行。

仅在状态文件丢失或无法解析为 JSON 对象时，执行 `tw_pilot_task recover --digest "$BACKUP_DIGEST" --reason "已确认文件损坏"`。工具核对原路径、配置、摘要、当前产物及文件占用，保留损坏内容，再恢复原修订与回执。随后依次执行 `plan` 和 `validate`。若存在可读状态、证据已改或备份过期，停止并人工核对。禁止把历史快照复制为最新状态。

## 旧任务对照、退出和验证

`tw_pilot_task inspect` 只读同名原目录任务，检查结构、已完成产物及关联，列出疑点。没有运行回执时返回 `verification=unknown`。旧任务仍用本线原校验器核对看板与指针，增加 `--feature <任务名>` 确认命中目标。禁止把原状态复制到试点目录续跑。

选好原任务的 `WORKFLOW` 和 `FEATURE` 后运行 `tw_pilot_task migrate --dry-run`。命令不创建试点目录、不执行测试、不修改指针。原记录无法唯一选包时，可追加 `--subsystem` 和 `--platform` 帮助核对，无法覆盖已有绑定。已有实现时在预演与执行时重复传入相同的 `--test` 和 `--source` 文件列表。仅保存声明代码的摘要，代码本身需另行备份。

| 预演输出 | 如何解读 |
|---|---|
| `proposed_action`、`proposed_stage` | 建议先核对的动作和阶段。半自动缺审批时回看原审查点，主线验证失败时先诊断，不能直接进回归 |
| `pending_stages`、`deferred_stages` | 区分待裁决和全自动延期复核。录制单条模式的步骤核对仍需处理 |
| `manual_reconciliation` | 指针冲突、跳过记录、双活动阶段、录制计数超限、同名试点等需人工核对，不能自动选择 |
| `archive_unverified` | 保留历史完成事实，不能据此断言测试已通过 |
| `source_digest`、`evidence_files`、`issues` | 用于比对本次读到的旧状态、指针、配置及可读取产物。问题存在时返回 3，仍输出建议。外部操作一律标为未知 |
| `manifest`、`apply_blockers`、`resume_stage` | 清单含固定产物及草稿、录制脚本、旧指针与看板、配置指纹、版本及声明代码摘要。阻塞列表为空才可迁移。实际恢复位置最晚到开发计划，遇到缺乏新版审批证据的门先退回该阶段 |

每次预演均返回 `writes=[]` 及 `requires_manual_confirmation=true`。即使退出码为 0，也只代表未发现已检查范围内的问题。

1. 先暂停原任务所有写入，核对外部副作用和可用备份。失败、跳过、已结束或存在未解决冲突的任务保留只读。再次预演，核对清单，保存 `source_digest`。
2. 显式执行 `tw_pilot_task migrate --apply --source-digest "$SOURCE_DIGEST" --reason "已冻结原任务并核对外部动作"`，附上预演时的选择和清单。任何输入变化均需重新预演。工具先在临时目录备份并重载验证，再发布到同名试点目录。原目录保持只读，切勿并行使用两代入口。
3. 核对 `plan` 和 `validate`。任务的 `.legacy/` 保留原状态、阶段历史、干预说明、固定产物、录制脚本、原指针和看板副本。试点保留模式、创建时间、录制范围及回拨次数，只将开发及之前的产物复制到活动目录。逐项核对后重新提交待审材料，使用授权过的新运行取得验证结果。旧审批及旧测试结果不会自动转为通过。旧任务固定文件变化会阻止后续提交。
4. 若尚无试点提交、修订仍为 0 且文件和声明代码均未改变，可执行 `tw_pilot_task rollback --source-digest "$SOURCE_DIGEST" --reason "退出演练"`。试点目录移入 `.claude/tw-pilot/.rollback/`，旧任务仍在原处，旧共享看板和指针不回退。核对原任务后再恢复旧入口。若旧任务保持冻结且没有同名活动试点，可用 `tw_pilot_task restore --source-digest "$SOURCE_DIGEST" --reason "恢复演练"` 取回原试点，随后复查 `plan` 和 `validate`。已有试点写入时保留现场，先人工对账。

退出试点时先核对运行及外部副作用，保留试点目录供追溯。未迁移任务不传 `--pilot` 即继续原流程。已迁移任务必须先完成退出核对，避免两个入口同时推进。不会自动撤销已发生的代码、数据库或反馈变更。请勿把原始日志、备份、录制账号或会话数据提交到 Git。

## 回归与验收

```sh
TW_TEST_PYTHON="$HOST_PYTHON" "$TW_VENV/bin/python" -IB -m unittest discover -s "$TW_PLUGIN/tw/runtime_tests" -v
# 宿主已装 Playwright 与 Chromium 时，另跑本地页面和新工程冒烟测试
"$HOST_PYTHON" -B "$TW_PLUGIN/tw/runtime_tests/smoke_web.py"
```

测试用临时项目运行。未设置 `TW_TEST_PYTHON` 时涉及真实 pytest 进程的测试会跳过。真实宿主放量前，另用脱敏项目副本分别演练两条线。记录预演摘要、原任务与另一条线文件摘要、迁移后的下一动作、回滚和再恢复结果。确认旧指针与旧看板未被覆盖，预约冲突只有一个提交成功，审批记录和运行次数符合预期。模板夹具不能代替这项验收。

**运行证据**　试点使用宿主根目录作为 pytest 的 rootdir，按 JUnit legacy 格式采集每个测试节点的来源文件。即使进程返回 0，指定文件没有任何用例进入报告时，仍返回 `unverified` 并列出 `missing_files`。已通过的原始报告也会校验摘要，任务完成后不要提前清理 `.runs/`。

如阶段运行报告在运行前已有未知内容或被手改，工具返回冲突。运行期间检测到此类修改时保留文件，本次不能通过。先核对 `.runs/`、进程和外部数据，将手改报告移出固定路径并保存，再决定是否重试。

**当前边界**　CLI 核验声明文件、pytest 阶段与试点回调结果，不能证明自然语言预期与任意测试实现等价，也不能独立认证审批者身份。新任务由宿主解释器加载随插件提供的 pytest 适配器，使用标准文件选择，不解释项目的任意 shell 命令。移动端 `resolve` 只报告 `execution=contract_only` 和 `device_verified=false`。需要特殊运行参数、移动设备或旧任务写入时继续使用原路径。外部反馈去重、跨机锁和自动撤销外部动作均未提供。
