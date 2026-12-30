# 阶段 4：用例开发（Playwright 域）【强制审查门】

> 通用阶段注册表 tw/protocols/stage-registry.md §6.3。按 dump-artifact-protocol.md 保留现场，明确记录定位依据。

## 目标
把 stage3 断言清单落成 Page Object + 测试代码。先 plan 审查，后写码。

## 前置输入
- **stage1_cases.json（用例清单，强制从磁盘重读——用户可能改过；用例数/场景/data_rows 以此为准）**
- stage3_assertions.md/.json（**强制从磁盘重读**——用户可能改过）
- stage1_business.md、stage2_data.md
- **page_cache/manifest.json**（页面 DOM 缓存，4-pre 检查存在性）
- **profile.frontend**（可选；存在时 `4-source` 按源码索引设计定位符。字段含义见
  `tw/templates/subsystem_profile.template.md` 的 `frontend` 节；缺失 → 整段跳过，按 DOM 模式运行）
- **tw/protocols/source-evidence-protocol.md**（源码证据优先级、来源标记、版本漂移判定；
  `4-source` / `4-pre` / `4a-0` 均引用本协议，不复述）
- `profile`「项目约定」（**可变点的依据**：定位符风格 / 用例结构 / 命名规范 / fixture 约定 /
  断言风格。**缺项或整节为空**（新项目 `greenfield: true`）→ 按 page_object_guide **§0 默认
  风格基线**兜底，plan 里逐条标「默认（§0）」，交阶段 8 回填 profile）
- references/page_object_guide.md（Playwright POM 通用模式 + **文头三档风格优先级** + §0 默认
  风格基线。**硬规则不可被「项目约定」覆盖**：存量现状与硬规则冲突时，新代码按硬规则写，
  把差异记进 profile「项目现状偏差」——差代码不因为"是主流"就变成规范）
- references/element_ui_patterns.md（Element UI/Vue 项目：对话框/下拉/表格交互模式；**设计定位符前必读**）
- references/midscene_patterns.md（可选，视觉通道启用时：DOM 定位符脆弱/Canvas/跨域 iframe/视觉断言场景）
- references/lean_code_ladder.md（**写实现面代码前必读**：辅助方法/基类/fixture/依赖的精简纪律 + 豁免清单）
- tools/check_code_boundary.py（4b 收尾**强制**机械自检：测试层不得穿透 Page Object；
  用法见「收尾：stage4_files.md」）

## 步骤

### 4-0. 重复性检查（写任何代码前，强制）
确认目标场景**没有存量用例已覆盖**——搜索必须双语并行：
- 按**测试文件名关键词**搜（中文业务名，如 `折扣规则`；很多项目用例名是纯中文编号制）
- 按 **PO 英文类名/文件名**搜（如 `discount_rule`）
- 两条线都查存量用例目录（`profile.paths.test_root`，路径只从 profile 读）全目录，命中任一即存在覆盖 → 与用户确认：补充场景 or 停止

> 教训来源：示例项目 dogfood（2026-08-19）只按 PO 英文名搜索，漏掉中文名用例 test_TC001，
> 导致写出重复用例 test_TC003 后删除。**中文名与英文名搜索缺一不可。**

### 4-source. 源码索引（可选）

> 仅当 `profile.frontend` 存在**且**域包声明 `auxiliary.source-index` 时执行。
> 规则见 `tw/protocols/source-evidence-protocol.md`；做法见域包 `tools/source_index.md`。
> 不满足条件 → 本节整段跳过，**不写「源码索引」节**，打印一行说明。

1. **路由 → 页面组件**：解析 `profile.frontend.route_file`；无路由时用
   `component_root` + stage1 页面流程表匹配。两者都不可用 → 停止并报错。
2. **组件追踪**：从页面组件按 `import` 追依赖，深度 ≤ 2、单页文件 ≤ 20；超限停止追依赖并标注。
3. **钩子枚举**：扫 `test_id_attr`（默认 `data-testid`），记录钩子值、`相对路径:行号`、所属组件；
   同时记录 `v-if` / `v-show` / `v-for` 与动态 `:id` 拼接，标出「非唯一」「动态 id」「多实例」。
4. **约束提取**：提取 `required` / `maxlength` / `pattern` / 枚举，供 `4a-0` 的 D 类冲突；
   写入索引表「备注」列，格式 `约束: required; maxlength=100`（不新增列）。
5. **写回**：在 `stage4_plan.md` 创建或追加「源码索引」节：

```markdown
## 源码索引
> 前端根: ../waybill-web ｜ 版本: v3.2.1 ｜ 钩子属性: data-testid

| 页面 | 组件文件 | 钩子 / 元素 | 条件渲染 | 唯一性 | 备注 |
|---|---|---|---|---|---|
| 运单列表 | src/views/waybill/List.vue | `waybill.list.submit` @42 | 无 | 唯一 | — |
| 运单列表 | src/views/waybill/List.vue | `waybill.list.empty` @58 | v-if="total===0" | 唯一 | 空态分支 |
| 运单列表 | src/components/Table.vue | `:id="'row-'+item.id"` @17 | v-for | — | 动态 id，禁用作定位符 |
```

### 4-pre. 页面 DOM 分级采集（AI 自行采集，不等用户手动 dump；不全量硬采）

**第一步：算出页面集并分级**——页面集 = `stage1_business.md`「页面流程」表的页面 ∪
`stage3_assertions.json` 验证点涉及的页面，去重。逐页判定三档：

| 档 | 判定条件 | 动作 | 成本 |
|---|---|---|---|
| **A 免采** | page_cache 命中（未过期）**或** 存量 PO 已覆盖该页元素（4-0 查重命中，定位符生产验证过） | 直接复用缓存/存量 PO，不导航 | 0 |
| **B 主动采集** | 无缓存、无存量 PO，且 stage3 断言在该页挂了 **UI 验证点**（提示文案/选项集/控件存在性/状态文本） | 按下方通道逐页采集；若已有「源码索引」，逐条核实钩子（`count` / `is_visible` / `inner_text`）并回填索引表「备注」列 | 分钟级/页 |
| **C 延后标注** | 其余（过场页、只点菜单跳转的页面；或 B 类但被预算/环境卡住） | 不采集；定位符标「未经 DOM 核实，阶段 5 重点验证」 | 0 |

缓存过期判定：`captured_at` 超过 30 天（或项目约定）→ **一次性列出**全部过期页面询问
是否刷新（**不逐页问**）；未过期 → 静默复用。

**第二步：对 B 类页面按通道优先级采集**：

1. **MCP 可用**（首选）：AI **自动导航**——按 profile 登录方式注入登录态
   （auth fixture / storage_state，见域包 `tools/env_setup.md` E8）→ `browser_navigate`
   逐页到达 → `browser_snapshot` 取实时 a11y 树 → **写入 page_cache**（位置与文件名按
   `tw/protocols/dump-artifact-protocol.md` 落盘，供 4a 溯源与阶段 5 对比；
   不许只在对话里读快照、不落盘）
2. **MCP 不可用**：自动执行域包 `tools/dump_page.md` 的脚本方式（方式 2，
   storage_state 复用项目登录态）生成 page_cache——**由 AI 跑，不要求用户手动抓**

**预算纪律（防 4-pre 卡死在单页）**：到达某页需要的前置操作 **>2 步**（多步向导、
点击行+切 tab 等复杂组合）→ **不协商、不硬导航**，该页直接降为 C 类。

**源码不得替代断言页采集**：断言承载页即使源码钩子齐全，也必须至少采集一次运行时 DOM。
环境不可达时按 C 类进入审查门待确认（「仅源码候选，需阶段 5 运行时核实」），不得静默放行。

**只有全局性失败才停下来问用户**：环境不可达 / 登录态注入失败——停下时输出页面
采集状态表。单页导航失败**不逐页询问**：直接降 C 类，在 plan 展示时**一次性给出**
采集状态表（免采 X / 主动采集 Y / 延后 Z + 原因）。

**缺页纪律（C 类）**：
- 导航/过场元素（菜单、tab 入口）：可按 stage1 流程表菜单名 + 存量 PO 同款定位符写，
  逐个标「未经 DOM 核实，阶段 5 重点验证」
- **断言相关元素仍禁止凭 stage1 业务描述猜写**（"先写吧"不是合法路径——stage1 只有
  页面名，没有元素）。B 类页面被预算/环境卡住采不到时：涉及它的断言列入审查门
  待确认项，由用户裁决——人工补 dump / 接受延后到阶段 5 按需采集核实（涉及断言标注后实现）

**在 4a plan 中，定位符设计必须标注来源**：
- `来源: page_cache/<slug>/a11y_tree.txt 第 N 行`（page_cache 模式，含 A 类缓存复用）
- `来源: browser_snapshot 实时获取`（MCP 模式）
- `来源: 存量 PO <文件> 第 N 行`（A 类存量复用）
- `未经 DOM 核实，阶段 5 重点验证`（C 类延后）

### 4a. 出计划（stage4_plan.md）→ 暂停审查

**4a-0. DOM 冲突对照（先做，再设计定位符）**：拿 `stage3_assertions.json` 逐条对照
**已采集页面**（A 类缓存 + B 类主动采集）的真实 DOM，处理四类冲突：

**A. impl 冲突**（断言假设 vs DOM 实际）：
提示文案、按钮/字段存在性、控件类型、下拉选项集、状态文本实际值是否与断言假设一致：
- 一致 → 标注"已核实"
- 不一致 → 登记进 plan 的「DOM 冲突修订表」，**同步修订 `stage3_assertions.json`
  的 impl**（标注 `来源: DOM 核实`），`human_intervention` 记 true + note；
  选项集/字段约束变化影响边界、负面用例的 → 审查门中显式提出
- 涉及 **C 类（未采集）页面**的验证点 → 修订表记「页面未采集，留待阶段 5 核实」；
  阶段 5 修复循环归因为定位符/断言不符时按需采集该单页（见 stage5_verify.md
  探查-修复循环第 3 步 + 域包 `tools/dump_page.md`「单页按需模式」）再定稿
- **禁止静默按旧 impl 实现**——stage3 标注"待 stage4 DOM 核实"的断言在此**定稿或显式延后**，
  二选一，不许无声跳过

**B. 路由冲突**（与 `tw/protocols/assertion-protocol.md` §2 对齐）：
`route_provisional=true` 的断言，DOM 核实后发现原路由不可行：
- 例：stage3 设 `route=["UI"]`，但 DOM 显示该数据只走 API 返回，无 UI 元素 →
  改为 `["API"]` 或 `["API", "DB"]`；反之，stage3 设 `route=["DB"]` 但 DOM 显示
  前端有明确的成功提示 → 补充 `["UI", "DB"]` 双路由
- 路由修订登记进 plan 的「DOM 冲突修订表」，
  同步修订 `stage3_assertions.json` 的 `route` 字段，
  `route_provisional` 改为 `false`（路由已核实），
  `human_intervention` 记 true + note 说明原因
- **路由修订不得降低验证强度**：关键业务结果（任务书提交/安保检查单提交/状态流转）的
  UI+DB 双断言只能被补充（从单路由升级为多路由），不能被削减

**C. 覆盖度冲突（源码有、DOM 无）**：
- 该钩子在源码中位于 `v-if` / `v-show` 分支 → 补采对应状态（多状态页按
  `tw/protocols/dump-artifact-protocol.md` §6 的 `<state>/` 落盘）
- 无条件渲染且仍缺失 → 疑似版本漂移 → **停止并报用户**（要求确认部署版本或补
  `profile.frontend.version_ref`）；禁止自动改用语义定位符继续
- 钩子位于插槽 / 透传组件导致丢失 → 改用语义定位符，登记原因

**D. 约束冲突（源码约束 ≠ stage3 断言假设）**：
- 例：源码 `maxlength=100`，阶段 3 写 50。若 50 已获业务确认，保留 51 字反例并报告产品争议，禁止自动改为 101。仅当 50 是未确认的推断时，附来源差异并重新提交审查
- 登记进「DOM 冲突修订表」，同步修订 `stage3_assertions.json` 的 `impl`，
  标 `来源: 源码约束`，`human_intervention` 记 true + note

**定位符设计（按 4-pre 分级）**：

1. **A 类存量 PO 复用**：4-0 查重命中已有 Page Object → 直接复用其定位符
   （生产验证过，比重新采集更可靠），标注 `来源: 存量 PO <文件> 第 N 行`
2. **A 类缓存 / B 类已采集**：MCP 实时（`browser_snapshot` + `browser_generate_locator`）
   或读 `page_cache/<slug>/` 的 DOM/a11y_tree 设计，每个定位符标注来源
3. **C 类延后**（未采集）：导航元素按流程表菜单名 + 存量同款定位符写；断言元素按
   缺页纪律处理——标「未经 DOM 核实，阶段 5 重点验证」并列入待确认项

**源码候选的标注**（`4-source` 产出）：

- 已 DOM 核实 → `source+dom：来源: 源码 <相对路径>:<行号> data-testid="..." + DOM 核实 <page_cache 文件>:<行号>`
- 未运行时核实 → `source：来源: 源码 <相对路径>:<行号>（未运行时核实，阶段 5 重点验证）`，**仅限非断言元素**

**禁止无来源猜定位符**——每个定位符必须来自以下之一：A 类存量/缓存、B 类已采集（MCP 实时
或 page_cache）、C 类显式延后标注、`4-source` 源码候选（须带核实状态）。凭 stage1 业务描述
编出来的定位符不允许写进 plan
（C 类导航元素仅允许用流程表菜单名 + 存量同款定位符，且必须标注「未经 DOM 核实，阶段 5 重点验证」）。

**视觉通道补充（可选，Midscene 可用时，见 references/midscene_patterns.md）**：
定位符设计完成后逐条做**脆弱性自查**，命中以下任一特征时，在 plan 中为该定位符标注
Midscene prompt 备选（写法查 midscene_patterns.md §2 P1~P14 映射表）：
- 动态 ID / 动态文本 / 文本随状态变化（P10/P11/P12）
- 同文本多处匹配需层层收窄（P9/P13）
- Canvas 渲染、跨域 iframe、closed Shadow DOM（DOM 通道盲区）
- 验证点是视觉状态（颜色/高亮/布局），selector 断言脆弱

DOM 定位符仍是**主实现**（快、免费、可重复）；视觉 prompt 是降级备选与审查备注，
不是跳过"看真实 DOM"纪律的理由。Midscene 前置条件（模型端点/Node/合规）未满足时本节整体跳过。

（官方 CLI 通道等价做法：`playwright-cli snapshot` + 动作自动生成 getByRole 代码，
见 references/playwright_agent_tooling.md §2——role-based 优先是官方默认。）

**Element UI / Vue 项目特殊纪律**：设计定位符前先读 `references/element_ui_patterns.md`：
- 对话框 wrapper 遮挡 → force=True（P1）
- el-select readonly / role 非 combobox → 触发器+CapsLock 清空法（P4/P5）；
  ⚠️ **`el-date-editor` 的 input 不是 readonly**（与 el-select 相反）——日期字段先查
  readonly，非 readonly 直接 `fill` + `Enter`，别套用 P5 的点选路径（P13 前置判断）
- 下拉残留遮挡 → **点中性区域关闭**（P6）；⚠️ **禁用 `Escape`**——页面有
  `el-dialog`/`el-drawer` 时会被截获，连带关掉整个对话框
- 搜索型下拉 → 短关键词（P7）
- 操作列按钮 → "更多"菜单（P8）
- **el-select 单/多选收起不同** → 容器 class 含 `is-multiple` 时选完**不自动收起**，
  必须主动关闭（§2 判别表）；同页可能单多混用
- **不同字段同 placeholder** → 按 `.el-form-item` 作用域收窄（P9b）；禁止 `.first`
- **连续操作同类弹层** → 三段式「先归零（`to_have_count(0)`）→ 再打开 → 再取
  （`to_have_count(1)`）」（P9c）——只收敛到 1 会抢到"正在关闭的旧弹层"
```markdown
# <feature> 用例开发计划

## 文件清单（新增/修改）
| 文件 | 类型 | 内容 |
（Page Object 文件、测试文件、conftest fixture 注册、数据文件）

## Page Object 方法设计
| 类 | 方法 | 定位符策略 | 视觉备选（Midscene prompt，可选） | 返回 |

## 页面 DOM 采集状态表（4-pre 分级结果）
| 页面 | 档位（A 免采 / B 主动采集 / C 延后） | 依据（缓存时间 / 存量 PO 文件 / 延后原因） |

## DOM 冲突修订表（已采集页面真实 DOM vs stage3 断言，逐条对照）
| 断言 # | stage3 假设 | 实际 DOM | 修订动作 |
（无冲突也要显式写"逐条对照，无冲突"；C 类未采集页面写"留待阶段 5 核实"——
不许留空或省略本节）

## 断言实现映射（stage3.json 每条 → 落在哪个 test 方法）

## 测试方法 → PO 方法调用表（PO 边界，见 references/page_object_guide.md §4）
| 测试方法 | 按顺序调用的 PO 方法 | 断言数据来源（PO 的 get_xxx() 返回值 / assert_xxx()） |
（**每行只能填 PO 方法名**——出现 `page.` / 定位符 / `evaluate` / `wait_for_timeout`
  即视为边界穿透，plan 打回。需要页面数据做断言 → 在「Page Object 方法设计」里补一个
  `get_xxx()`，**不许下放到用例层取值**）

## 新增抽象与依赖（阶梯自检，见 references/lean_code_ladder.md）
| 要新增的东西 | 阶梯停在第几级 | 为什么不能复用/用原生 |
（基类、helper、等待封装、新增第三方依赖——**每项都要写理由**；
 答不出"不能停在第 1/2 级"的理由 → 就是不该新增）

## 遵循的项目约定（从 profile 抄录，逐条对照；**缺项 → 填 page_object_guide §0 默认值并标「默认（§0）」**）
- 定位符风格：<profile 值 ｜ 默认（§0）：风格 A，Locator 对象作实例属性（`__init__` 绑定）>
- 用例结构：<profile 值 ｜ 默认（§0）：`Test<功能>` + allure.title + parametrize，数据在文件顶部>
- 命名规范：<profile 值 ｜ 默认（§0）：`test_<模块>_<功能>.py` / `<页面>_page.py` / 英文 snake_case>
- fixture 约定：<profile 值 ｜ 默认（§0）：`<页面名>_page`，注册在 `<test_root>/conftest.py`>
- 断言风格：<profile 值 ｜ 默认（§0）：PO 出 `get_xxx()`，断言在测试层且含实际值>
（**5 行都不许留空**：profile 是 `greenfield` 或该项缺失 → 填 §0 默认值并标「默认（§0）」，
 阶段 8 据此回填 profile。抄不到又不写默认值 = 本阶段现场发挥，正是同项目风格分叉的起点）
```
**暂停等用户确认 plan**（human_intervention 判定点）。

**可选：录制测试步骤生成骨架**
若用例步骤复杂（多页面跳转、复杂表单），可使用 `/tw:record <feature> test_flow --page-object` 录制生成 Page Object + 测试代码骨架，再按 plan 调整。录制产物需人工 review（locator 优化、断言补充）。

### 4b. 写代码（审查通过后）
- Page Object：按 plan 写；**方法只操作不断言**（断言在测试层）。这是 page_object_guide 的
  **硬规则（文头 ①档，profile「项目约定」不可覆盖）**：项目现状用 `assert_xxx()` 封装 →
  沿用其风格但定位与取值仍须封在 PO 内；现状与硬规则真冲突（如基类公开 `self.page`）→
  **新代码仍按硬规则写，差异记进 profile「项目现状偏差」**，不因为"存量都这么写"就照抄
- 测试用例：按 `stage1_cases.json` 逐条实现（用例数、场景、`data_rows` 以清单为准）；
  实现一条把 `cases[].implemented` 置 true。断言按 `stage3_assertions.json` 的 `case_id`
  挂到对应用例，实现一条把 `stage4_implemented` 置 true
- fixture：新 Page Object 按 profile 的 fixture 约定注册（缺项 → §0 默认：`<页面名>_page`，
  注册在 `<test_root>/conftest.py`）
- **写实现面代码前先爬「精简代码阶梯」**（见 `references/lean_code_ladder.md`）：
  新增辅助方法/基类/等待封装/依赖前逐级自检——**不需要存在就不写** → 已有就复用 →
  Playwright/标准库能做就用原生 → 已装依赖能做就用它 → 一行能表达就一行 →
  最后才写最小可用版本。**卡在第 1/2 级是最常见的结局**。
  **豁免清单不可减**：用例条数、断言条数、PO 边界、断言失败信息、显式等待、数据清理、
  负向用例的数据未变更校验。判据一句话：**这段代码的删除会降低"发现 bug 的能力"吗？**
  会 → 不可减（那是覆盖，不是冗余）；只降低好看程度 → 可以减。
  > 注意：阶梯只覆盖"**多写**"，不覆盖"**写错**"——正确性仍由断言设计与验收负责。
- 代码规范（通用底线）：
  - **测试方法体内不得出现页面句柄与页面 API**（`page` / `po.page` / `.locator(` /
    `.get_by_*(` / `.evaluate(` / `.wait_for_timeout(` / `.all_inner_texts(`）——一律经
    Page Object 方法；**把定位取值提到 `assert` 之前同样违规**
    （`tw/protocols/assertion-protocol.md` §8.3：拆两步不改变边界穿透的事实）
  - **新写 PO 私有持有页面句柄**（`self._page`，不要再新写 `self.page`——公开属性等于给
    用例层开后门）；存量基类已公开 `self.page` 的项目**不强制重构**（改动面是全项目），
    记进 profile「项目现状偏差」即可（**不是「项目约定」**——它不许被新代码沿袭）；
    `evaluate`（内联 JS）只出现在 PO 方法内，且就近注释
    「为什么原生 API 不够」，**禁止用 JS 取值后回用例层断言**
  - `@allure.title()` 中文业务标题（或按 profile 约定）
  - parametrize 数据放文件顶部（或按 profile 数据层约定）
  - 显式等待优先，禁无依据 `time.sleep` **与 `page.wait_for_timeout`**（两者同罪）
  - 断言信息含实际值/期望值
  - **自清理型用例自带前置清理**。先核对业务键和归属，只清理已确认归属的残留。归属不明时停止。确认隔离后再走“新增→验证→清理”。
    只在末尾清理会让用例不幂等，且失败原因被残留数据掩盖；判据「失败一次后还能原样再跑一次吗？」

### 收尾：stage4_files.md
记录实际产出的文件清单 + stage3.json 实现状态（全部 true 才可进阶段 5）。

**PO 边界机械自检（强制，结果写进 stage4_files.md）**：
```bash
python -I <plugin>/tw/packs/playwright-python/tools/check_code_boundary.py \
    --files <本次新增/修改的测试文件与 PO 文件>
```
把输出（error / warning / 已豁免 计数 + 明细行）贴进 `stage4_files.md` 的
「PO 边界自检」小节：
- **error > 0 → 修完重跑，否则不得进阶段 5**。这类问题阶段 5 跑不出来（用例照样绿），
  留到后面就是"改一处 UI 改 N 个用例"的欠账
- warning 逐条交代：W1（PO 内 JS 缺就近注释）→ 补注释或说明为何保留；
  W2（PO 暴露 page）→ 本次新增 PO 自己写的就改成 `self._page`，
  继承自存量基类的记进 profile「项目现状偏差」（不要求全项目重构，但也**不许**写成
  要被沿用的「项目约定」）；
  W3（解析失败，该文件**未校验**）→ 先分清是哪种：项目用 Python 3.12+ 语法（PEP 701
  f-string 嵌套引号）而校验器跑在更旧解释器上 = 工具侧限制，写明即可；
  真语法错误则修掉（阶段 5 pytest 也会拦，但别留到那时）
- 确有原生 API 做不到的场景 → 代码里写 `# tw-boundary-exempt: <原因>`，
  并在小节里逐条交代原因（**豁免要留痕，不是静默放过**）
- 只扫本次新增/修改的文件（`--files`），不为存量历史欠账卡住本 feature

## 产出要求
- stage4_plan.md（4a）
- Page Object / 测试代码（项目 `profile.paths` 对应目录）
- stage4_files.md（4b 收尾）

## 审查门判据（强制，在 4a）
- plan 与 stage3 断言清单逐条对得上
- **「测试方法 → PO 方法调用表」每行只有 PO 方法**——出现 `page.` / 定位符 / `evaluate` /
  `wait_for_timeout` → 打回；缺 `get_xxx()` 就补进「Page Object 方法设计」表，
  **不许下放到用例层取值**（PO 边界，见 references/page_object_guide.md §4）
- **采集状态表已展示**（A 免采 / B 主动采集 / C 延后分级清楚；B 类被延后的页面已列入
  待确认项由用户裁决）
- **DOM 冲突修订表已逐条对照**（"无冲突"或有修订清单，C 类页面显式写"留待阶段 5 核实"；
  不许静默按未核实的旧 impl 实现）
- 文件清单符合项目目录结构
- 项目约定逐条有对照（profile 缺项处已填 §0 默认值并标「默认（§0）」，**没有留空**）
- 「新增抽象与依赖」每项都写得出理由（答不出 → 打回，按阶梯删掉）
- **每条定位符有来源标记**；断言元素必须为 `source+dom` / `dom` / `po-existing`，
  裸 `source` 或 `unverified` → 打回；C 类例外的条件与记录要求见
  `tw/protocols/source-evidence-protocol.md` §3 规则 2
- **覆盖度结论完整（4-source 启用时）**：每页每个钩子在索引表「备注」列写核实/冲突/延后，冲突另见修订表；C 类冲突未裁决 → 打回
- **版本漂移已排除（4-source 启用时）**：`version_ref` 为空时，C 类冲突必须先排除漂移才能裁决
- **未搬运源码**：plan 中来自前端仓库的单段代码块超过 5 行 → 打回

## Exit Gate 输入
- 产出物：stage4_plan.md + stage4_files.md + 代码文件
- 坑点候选：开发中发现的项目约定偏差（路由建议：项目层）
- **profile 标了 `greenfield: true`**：plan 里那 5 行「默认（§0）」值移交阶段 8 回填
  「项目约定」并摘掉标记（回填前 `validate_workflow.py --profile <profile>` 会持续报
  `[greenfield]` warning，属预期，不是故障）
