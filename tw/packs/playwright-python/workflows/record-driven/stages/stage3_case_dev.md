# 录制工作流阶段 3：开发用例（Playwright 域）

## 目标
把阶段 2 的用例清单落成 Page Object + 测试代码。先出 plan 审查，后写码。

## 前置输入
- `stage2_cases.md` / `stage2_cases.json`（**强制从磁盘重读**——用户可能改过）
- `stage1_record.md`（流程描述）
- 录制产物 `recorded/*.py`（**可作为 Page Object 的骨架素材**——定位符已在其中）
- `profile`「项目约定」（**可变点的依据**：定位符风格 / 用例结构 / 命名规范 / fixture 约定 /
  断言风格。**缺项或整节为空**（新项目 `greenfield: true`）→ 按 page_object_guide **§0 默认
  风格基线**兜底，plan 里逐条标「默认（§0）」。回填责任：项目同时用 8 阶段工作流 → 其阶段 8；
  只用录制工作流 → 本工作流阶段 5 的 Exit Gate（见 stage5_review.md 末））
- 域包 references/page_object_guide.md（Playwright POM 通用模式 + **文头三档风格优先级** +
  §0 默认风格基线。**硬规则不可被「项目约定」覆盖**：存量现状与硬规则冲突时，新代码按硬规则写，
  差异记进 profile「项目现状偏差」）
- 域包 references/element_ui_patterns.md（Element UI/Vue 项目：对话框/下拉/表格交互模式；
  **设计定位符前必读**）
- 域包 references/midscene_patterns.md（可选，视觉通道启用时）
- 域包 references/lean_code_ladder.md（**写实现面代码前必读**：辅助方法/基类/fixture/依赖的
  精简纪律 + 豁免清单）
- 域包 tools/check_code_boundary.py（3c 收尾**强制**机械自检：测试层不得穿透 Page Object；
  阶段 5 审核 ① 类 1.11~1.13 用的也是它）

## 步骤

### 3-pre. 页面 DOM 准备

**录制产物已是第一手 DOM 素材**——录制代码里的 locator 就是真实页面上抓到的。
但仍需确认页面无改动：

- **MCP 可用**（首选）：直接用 `browser_snapshot` 获取实时 a11y 树，定位符最准确
- **MCP 不可用**：用录制产物中的 locator 作为起点；阶段 2 若跑过 `/tw/dump-page`，
  读其 page_cache
- 两者皆无且定位符存疑 → 提示先运行 `/tw/dump-page`
- **微前端识别（qiankun 等）**：枚举 `page.frames` 并检查有无
  `[id^='__qiankun_microapp_wrapper_for_']` 容器——有则主应用与微应用 DOM 共存，
  跨容器同名 placeholder/label 高发（element_ui_patterns.md §4 P9d），
  **所有定位符必须 scope 到实际表单容器**（如 `.el-dialog.configure-dialog`）

**page_cache 消费顺序**（`tw/protocols/dump-artifact-protocol.md` §9）：
截图（视觉态）→ `a11y_tree.txt`（语义结构）→ `dom.html`（**仅兜底**——只在需要
CSS 类名/属性值时查，禁止全文 grep 做结构理解；实测体积差 100 倍而信息密度倒挂）。

在 3a plan 中，定位符设计**给出可核验证据三元组**——只写「来源: DOM 片段」不够，
那是**自证式声明**（写得出一个看似来自 DOM 的片段即可通过检查），假依据能获得与
真依据同等的外观。每条定位符必须有：

| 要素 | 内容 | 示例 |
|---|---|---|
| ① 证据位置 | 文件 + 行号 | `page_cache/<slug>/02_展开态/a11y_tree.txt:623` |
| ② 验证了什么 | 用该证据确认过的事实 | "role+name 已在 a11y 树确认" / "id 存在性已 grep 验证" |
| ③ 易失效项验证动作 | label 关联 / 动态 ID / 位置依赖 / 同名多命中 **必填** | "已 grep id 存在" / "已确认作用域收窄后唯一" |

来源类型与①的对应：
- 录制产物 → `recorded/<name>.py 第 N 行`（②写"回放已验证"或"未验证，3a 需核实"）
- MCP 模式 → `browser_snapshot 实时获取`（②写"实时树已确认 role/name"）
- page_cache → `page_cache/<slug>/a11y_tree.txt 第 N 行`
  （录制工作流的 page_cache 在 `.claude/record-workflows/<feature>/page_cache/`，
  见 `tw/protocols/dump-artifact-protocol.md` §1）

#### ⚠️ 表单类页面：DOM 是**状态驱动**的，禁止只 dump 初始态

Element UI 表单普遍**随选择变化字段集合**——选完某字段后会**展开**出全新字段与
子表格（实例：选「发报渠道 = SITA」后新增「默认发送类型」「自动发送」及
「发报渠道明细表」）。这些字段在**初始态快照与录制产物里都是残缺或缺失的**，
**静态 dump 同样抓不到**——不是 dump 工具的问题，是快照时机的问题。

因此表单类页面必须**分步驱动后再快照**：

1. 按流程分支逐个驱动到关键状态（每选完一个**会改变表单结构**的字段）
2. 每个状态分别快照，记录**该状态下才出现**的字段
3. 在 3a plan 的定位符表增加 **「首次出现于第几步」** 列——标出哪些定位符依赖
   前置操作，避免把它们写成"一进页面就能找到"

> dump 工具侧已提供分步快照模式，见 `tools/dump_page.md`「方式 4：分步快照」。

### 3a. 出计划（stage3_plan.md）→ 暂停审查

**定位符设计（三级策略，按可用性降级）**：

1. **MCP 可用**：`browser_snapshot` + `browser_generate_locator` 生成最佳实践定位符
2. **录制产物可用**：从 `recorded/*.py` 提取 locator，**按优先级重写**——
   codegen 常产出 CSS/XPath，应改为 `get_by_role` > `get_by_text(exact=True)` >
   `get_by_placeholder` > `get_by_label`（⚠️ 用前验证 for→id 关联成立，P14）> CSS
3. **都不可用**：停止，提示先运行 `/tw:dump-page`

**禁止不看真实 DOM 猜定位符**——没有录制产物 / MCP 实时数据 / page_cache 来源的
定位符不允许写进 plan。

**Element UI / Vue 项目特殊纪律**：设计定位符前先读 `references/element_ui_patterns.md`：
- 对话框 wrapper 遮挡 → `force=True`（P1）
- el-select readonly / role 非 combobox → 触发器 + CapsLock 清空法（P4/P5）；
  ⚠️ **`el-date-editor` 的 input 不是 readonly**（与 el-select 相反）——日期字段先查
  readonly，非 readonly 直接 `fill` + `Enter`（P13 前置判断）
- 下拉残留遮挡 → **点中性区域关闭**（P6）；⚠️ **禁用 `Escape`**——页面有
  `el-dialog`/`el-drawer` 时会被截获，**连带关掉整个对话框**
- 搜索型下拉 → 短关键词（P7）
- 操作列按钮 → "更多"菜单（P8）
- 动态 ID → `[id^='dropdown-menu-']` + `:visible`（P10）
- **不同字段同 placeholder** → 按 `.el-form-item` 作用域收窄（P9b）；
  **禁止 `.first`**——会静默选错字段
- **连续操作同类弹层**（日期面板/连续下拉）→ 三段式「先归零（`to_have_count(0)`）→
  再打开 → 再取（`to_have_count(1)`）」（P9c）；直接 `.first` 会抢到正在收起动画中的旧弹层，
  **只收敛到 1 也不够**——通过时那个可能就是"正在关闭的旧弹层"；连续弹层加有界重试
- **表单字段定位** → 优先 `.el-form-item` 作用域 + `get_by_placeholder`/`get_by_role`；
  `get_by_label` 必须**先验证 `<label for>` → id 关联真实成立**（grep DOM 核实 id 存在，
  P14）——Element UI 的 for/id 常不成立，运行期才暴露
- **两类下拉** el-select / el-dropdown → **不可共用取选项逻辑**，按触发器 role 判别
  （§2 判别表：input → el-select / button → el-dropdown）；同页混用是常态，
  PO 各留一个取选项方法
- **el-select 单/多选收起不同** → 容器 class 含 `is-multiple` 时选完**不自动收起**
  （单选才自动收起），必须主动点中性区域关闭；同页可能单多混用，判别看 class
- **微前端（qiankun）跨容器同名 placeholder** → scope 到实际表单容器（P9d），
  3-pre 已识别的 wrapper 容器写进 plan

**视觉通道补充（可选，Midscene 可用时）**：定位符设计完成后逐条做脆弱性自查，
命中动态 ID / 动态文本 / 文本随状态变化 / 多处匹配 / Canvas / 跨域 iframe 时，
在 plan 中标注 Midscene prompt 备选（见 `references/midscene_patterns.md` §2 映射表）。
DOM 定位符仍是主实现；前置条件未满足时本节整体跳过。

**产出 `stage3_plan.md`**：
```markdown
# <feature> 用例开发计划

## 文件清单（新增/修改）
| 文件 | 类型 | 内容 |
（Page Object 文件、测试文件、conftest fixture 注册、数据文件）

## Page Object 方法设计
| 类 | 方法 | 定位符策略 | 证据①位置(文件:行) | 证据②验证了什么 | 证据③易失效项验证动作 | 首次出现于第几步 | 视觉备选（可选） | 返回 |
（证据三元组见 3-pre：③ 仅 label 关联/动态 ID/位置依赖/同名多命中类必填，其余写"—"。
  「首次出现于第几步」= 该定位符依赖的前置操作步号；表单类页面的展开字段
  必须标出，勿写成"一进页面就能找到"。见 3-pre「状态驱动」段）

## 用例 → 测试方法映射（stage2_cases.json 每条 → 落在哪个 test 方法）
| 用例 | 测试方法 | 覆盖的断言 # |

## 数据准备与清理（按 stage2_cases.json 的 data_plan）
| 用例 | 前置准备（含前置清理） | 后置清理 | 实现方式（fixture / setup-teardown） | 隔离键 |
（`data_plan` 标「待确认」的用例先在此裁决；无 `data_source` / `cleanup` 的用例不许进编码）

## steps → 方法覆盖表（机械核对，single 模式必填）
| 用例 | step 序号 | step 内容 | 归属 PO 方法（或"由方法 X 覆盖"） |
（`stage2_cases.json` 每条用例的 **steps[] 逐条**列出——**无归属的 step 即缺口**，
  必须在 plan 中补方法或显式声明由哪个已有方法覆盖。用例级映射在 single 模式下
  只有一条用例、必然退化为一行，**结构上不可能暴露"用例内部某几步没实现"**——
  只有 step 级逐条核对能拦住。full 模式多用例时同样按本表逐条对。
  ⚠️「归属 PO 方法」栏**只能填 PO 方法名**——填 `page.locator(...)`、内联 `evaluate`
  等于声明"这步在用例层做"，按**无归属**处理（PO 边界穿透，见
  `references/page_object_guide.md` §4）；需要页面数据做断言的 step → 归属填 PO 的
  `get_xxx()`，取值封在 PO 里）

## 新增抽象与依赖（阶梯自检，见域包 references/lean_code_ladder.md）
| 要新增的东西 | 阶梯停在第几级 | 为什么不能复用/用原生 |
（基类、helper、等待封装、新增第三方依赖——**每项都要写理由**；
 答不出"不能停在第 1/2 级"的理由 → 就是不该新增。
 录制产物的残留包装函数/未用 import 一并在此交代清理情况）

## 遵循的项目约定（从 profile 抄录，逐条对照；**缺项 → 填 page_object_guide §0 默认值并标「默认（§0）」**）
- 定位符风格：<profile 值 ｜ 默认（§0）：风格 A，Locator 对象作实例属性（`__init__` 绑定）>
- 用例结构：<profile 值 ｜ 默认（§0）：`Test<功能>` + allure.title + parametrize，数据在文件顶部>
- 命名规范：<profile 值 ｜ 默认（§0）：`test_<模块>_<功能>.py` / `<页面>_page.py` / 英文 snake_case>
- fixture 约定：<profile 值 ｜ 默认（§0）：`<页面名>_page`，注册在 `<test_root>/conftest.py`>
- 断言风格：<profile 值 ｜ 默认（§0）：PO 出 `get_xxx()`，断言在测试层且含实际值>
（**5 行都不许留空**：profile 是 `greenfield` 或该项缺失 → 填 §0 默认值并标「默认（§0）」。
 录制产物本身**不构成项目约定**——它是 codegen 输出，风格要按上面 5 行归一，不是照抄）
```

**暂停等用户确认 plan**（human_intervention 判定点）。

### 3b. 写代码（审查通过后）

- **Page Object**：按 plan 写；**方法只操作不断言**（断言在测试层）
  - 录制产物可作为起点：提取 locator 与操作序列，重写为 PO 方法
  - 定位符全部集中定义为**实例属性**（`__init__` 里绑定；Locator 绑定具体 Page 实例，
    不能写成类属性），便于阶段 5 审核与后续维护
- **测试用例**：`stage2_cases.json` 逐条实现，实现一条把该条的 `implemented` 置 `true`
  - 每条用例的断言按其 `assertions[]` 逐条落地
- **数据准备/清理**：按 `stage2_cases.json` 的 `data_plan` 实现；自清理型用例必须
  **前置清理 + 后置清理**（判据：失败一次后还能原样再跑一次），隔离键用于并发/重跑防污染
  - 数据方案优先复用 `conftest` 已有 fixture；没有才新增，新增按 lean_code_ladder 台阶自检
- **fixture**：新 Page Object 按 profile 的 fixture 约定注册
- **写实现面代码前先爬「精简代码阶梯」**（见域包 `references/lean_code_ladder.md`）：
  新增辅助方法/基类/等待封装/依赖前逐级自检——**不需要存在就不写** → 已有就复用 →
  Playwright/标准库能做就用原生 → 已装依赖能做就用它 → 一行能表达就一行 →
  最后才写最小可用版本。**卡在第 1/2 级是最常见的结局**。
  **豁免清单不可减**：用例条数、断言条数、PO 边界、断言失败信息、显式等待、数据清理、
  负向用例的数据未变更校验。判据一句话：**这段代码的删除会降低"发现 bug 的能力"吗？**
  会 → 不可减（那是覆盖，不是冗余）；只降低好看程度 → 可以减。
  > 录制产物尤其容易诱发过度设计（codegen 会带出未用的 import、包装函数、通用 helper），
  > 提取骨架时一并按阶梯清理。
  > 注意：阶梯只覆盖"**多写**"，不覆盖"**写错**"——正确性仍由用例断言负责。
- **代码规范（通用底线）**：
  - **测试方法体内不得出现页面句柄与页面 API**（`page` / `po.page` / `.locator(` /
    `.get_by_*(` / `.evaluate(` / `.wait_for_timeout(` / `.all_inner_texts(`）——一律经
    Page Object 方法；**把定位取值提到 `assert` 之前同样违规**
    （`tw/protocols/assertion-protocol.md` §8.3）
    > ⚠️ **录制产物天生就是"用例层穿透"形态**——codegen 输出的是 test 函数里一串
    > `page.locator(...).click()`。把它当骨架时，**locator 与操作序列必须整体搬进 PO 方法**，
    > 测试方法只留 PO 调用 + 断言；直接改名交差 = 阶段 5 的 1.11 必然判阻塞
  - **新写 PO 私有持有页面句柄**（`self._page`，不要再新写 `self.page`——公开属性等于给
    用例层开后门）；存量基类已公开 `self.page` 的项目**不强制重构**（改动面是全项目），
    记进 profile「项目现状偏差」即可（不是「项目约定」）；`evaluate`（内联 JS）只出现在
    PO 方法内且就近注释
    「为什么原生 API 不够」，**禁止用 JS 取值后回用例层断言**
  - `@allure.title()` 中文业务标题（或按 profile 约定）
  - parametrize 数据放文件顶部（或按 profile 数据层约定）
  - 显式等待优先，**禁无依据 `time.sleep` 与 `page.wait_for_timeout`**（两者同罪）
  - 断言信息含实际值/期望值

### 3c. 收尾：stage3_files.md

记录：
- 实际产出的文件清单（新增/修改）——**清单所列文件逐一核对存在于磁盘**
  （写进清单不等于写进磁盘；阶段 5 子代理会按清单从磁盘读代码审核）
- `stage2_cases.json` 的 `implemented` 实现状态核对——**全部 `true` 才能进入阶段 4**
- **PO 边界机械自检结果（强制）**：跑
  ```bash
  python -I <plugin>/tw/packs/playwright-python/tools/check_code_boundary.py \
      --files <本次新增/修改的测试文件与 PO 文件>
  ```
  把输出（error / warning / 已豁免 计数 + 明细行）贴进 `stage3_files.md` 的
  「PO 边界自检」小节。**error > 0 不得进阶段 4**——阶段 4 把它跑绿了也还是欠账，
  且阶段 5 的 1.11~1.13 会判阻塞回拨，等于白跑一整轮。
  warning 逐条交代：W1（PO 内 JS 缺就近注释）→ 补注释；W2（PO 暴露 page）→ 本次新增的
  改成 `self._page`，继承自存量基类的记进 profile「项目现状偏差」；W3（解析失败，该文件**未校验**）
  → 录制产物常见于 codegen 转写残留（未转义引号等），修掉重跑；若确认是项目用 Python 3.12+
  语法而校验器解释器更旧，写明即可，不阻断。
  确有原生 API 做不到的场景 → 代码里写 `# tw-boundary-exempt: <原因>` 并在小节里逐条交代；
  只扫本次新增/修改的文件（`--files`），不为存量历史欠账卡住本 feature
- 与 plan 的偏差说明（若有）

## 产出要求
- `stage3_plan.md`（3a）
- Page Object / 测试代码（项目 `profile.paths` 对应目录）
- `stage3_files.md`（3c 收尾）

## 审查门判据（在 3a，由 review_gate: substep 触发）
- plan 与 `stage2_cases.json` 用例清单逐条对得上，且**「steps → 方法覆盖表」无未归属
  step**（每条 steps[] 有归属方法或显式"由 X 覆盖"）
- **「steps → 方法覆盖表」的归属栏全是 PO 方法名**——出现 `page.` / 定位符 / `evaluate` /
  `wait_for_timeout` → 打回（PO 边界）；需要页面数据做断言 → 补 PO 的 `get_xxx()`，
  不许下放到用例层取值
- 每个定位符的证据是**可核验三元组**（①位置 ②验证了什么 ③易失效项验证动作），
  审查时按三元组**逐条抽查**——答不出②③的视为**假依据打回**（"我看了 DOM"是
  不可证伪的声明，不算证据）
- 文件清单符合项目目录结构
- 项目约定逐条有对照（profile 缺项处已填 §0 默认值并标「默认（§0）」，**没有留空**）
- **每条用例的 `data_plan` 都有对应实现方案（fixture/setup-teardown），「待确认」项已裁决**
- 「新增抽象与依赖」每项都写得出理由（答不出 → 打回，按阶梯删掉）

## 回拨处理

本阶段会被阶段 4（执行失败）或阶段 5（审核不通过）回拨重入。
重入时：
- 读 `stage4_run.log` 的失败现场 / `stage5_review.md` 的阻塞项列表
- **只改被指出的问题**，不顺手重构无关代码（会引入新问题、让审核失去焦点）
- 修完更新 `stage3_files.md` 的修订记录
- `3_case.rework_round` 会递增（阶段 5「需修」与阶段 4 失败**共用同一计数**；
  阶段 4 内部的 7 轮探查-修复循环不计入）；**> 2 → 停止推进，报警提示人工介入**

## Exit Gate 输入
- 产出物：stage3_plan.md + stage3_files.md + 代码文件
- 坑点候选：开发中发现的项目约定偏差（路由建议：项目层）；
  新的 Element UI 交互模式（路由建议：域层）
- substeps：无
