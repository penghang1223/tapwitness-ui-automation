---
name: project-scan
description: >
  [TW 元 skill] 探索项目（或多子系统仓库中的某个子系统）→ 识别技术栈 → 计分匹配
  已注册域包 → 生成 profile → 组装工作流脚手架。新项目/新子系统接入 TW 的主入口（空目录先 `/tw:project-init`）。
  用法：/tw:project-scan [subsystem]；多子系统仓库按需逐个扫描，不自动全扫。
  触发：接手这个项目 / 接手足系统 / 初始化工作流框架 / project scan。
---

# /tw:project-scan — 项目/子系统探索与工作流组装


> 先按插件 `docs/runtime-pilot.md` 用 `tw/runtime_cli.py route --entry project-scan --project-root <宿主绝对路径>` 查询使用范围。 独立使用，收到 --pilot 时停下说明范围。 禁止推进阶段、改写任务状态或当前指针。

> 分步可控：每步产出可见、可中止。全程只读探测，写文件前必须用户确认。
> 框架文件定位：本 plugin 根目录 `tw/`（相对本 SKILL.md `../../tw/`；
> 不确定就 Glob 搜 `**/tw/templates/subsystem_profile.template.md`）。

## profile 两级结构（多子系统仓库）

```
.claude/
├── project_profile.md      仓库级：kb / dashboard / external_sync + subsystem 注册表
│                           （顶层 pack 字段 = 默认/单栈仓库兼容位）
├── profiles/<sub>.md       子系统级：pack / paths / run / data_layer / 约定 / 坑点表
└── workflows/              仓库级共享（feature 带 subsystem 标签）
```

单栈仓库（如 iOS）只有 project_profile.md，无 profiles/——行为不变。

## 步骤 0：前置与参数

1. 参数 `[subsystem]` 可选。确认当前在项目根。若项目根为空（无文件或仅 `.git`），停止并引导
   运行 `/tw:project-init` 创建测试工程骨架；不要在空目录直接生成 profile。
2. 检测仓库形态：列出疑似子系统目录（`project/*/`、或根级 tests/pages 结构=单栈）。
3. 目标 profile 存在性检查：
   - 有参数 → 查 `.claude/profiles/<subsystem>.md`
   - 无参数且单栈 → 查 `.claude/project_profile.md`
   - 无参数且多子系统 → 展示各子系统目录 + 已知注册表（project_profile.md frontmatter
     的 `subsystems:` 映射），**请用户选扫哪个**
   - 已存在 → 询问：**增量重扫** / 仅校对 / 取消（不提供整体覆盖，防止冲掉人工
     资产）。增量重扫合并规则：检测类字段（pack / platforms / pack_by_platform /
     paths / greenfield 判定）按新检测结果刷新；人工确认字段（run.* / data_layer.* /
     kb.path / feedback_channel）与正文章节（「项目约定」「**项目现状偏差**」「项目坑点表」
     「业务术语速查」）**默认保留**——逐项展示新旧 diff，由用户挑选是否采用新值
4. 前端源码通道（可选）：探测目标子系统同级/父级目录下是否同时存在 `package.json` 与
   `src/router` 或 `src/views`。有候选 → 询问用户确认「源码根 / 框架 / 路由文件 / 组件根 /
   钩子属性 / 版本 ref」，确认后写入 profile 的 `frontend` 块（多子系统写 `profiles/<sub>.md`）。
   - `frontend.root` 必须存在且是目录；否则停止，不写 profile
   - `framework` 只接受 `vue2` / `vue3` / `react` / `other`
   - `route_file` 为 `none` 时必须填 `component_root`
   - 用户答复「没有前端源码」→ 整块不写，后续按 DOM 模式运行
   - 字段含义与可选值见 `tw/templates/subsystem_profile.template.md` 的 `frontend` 节；
     本 skill 只定确认项与停止条件，不重复字段 schema

## 形态迁移（单栈 → 多子系统）

步骤 0 检测发现仓库形态与现有 profile 不一致时触发（**须用户确认，不静默迁移**）：

- 现状为单栈 profile（顶层直接填了 pack/paths/run），但本次带 `[subsystem]` 参数
  扫描、或检测到新的子系统目录 → 提议迁移：
  1. 用 subsystem 模板生成 `profiles/<原栈子系统名>.md`，把顶层 paths / run /
     data_layer 与正文「项目约定」「**项目现状偏差**」「项目坑点表」「业务术语速查」
     **整体搬移**（人工确认字段一个不丢）；frontmatter 的 `greenfield` 标记一并搬过去
     （它属于子系统级事实，留在仓库级会让回填责任失去归属）
  2. `project_profile.md` 降级为仓库级：保留 project_id / kb / dashboard /
     feedback_channel / external_sync，顶层 pack 改作兜底默认；被搬移的字段删除，
     留一行注释指向 profiles/
  3. subsystems 注册表登记旧、新两条；运行 validate --profile 确认迁移健康
     （迁移后若报 `[greenfield]` warning，说明搬过去的子系统还没回填约定，属预期）
- 反向（多子系统收敛回单栈）不自动支持——人工处理，防止误删其它子系统

## 步骤 1：检测（只读，范围=目标子系统目录，**逐端检测**）

混合子系统（同一子系统含 web+app 两端，如 demo_web/demo_mobile）必须分端出信号。
输出 `| 端 | 信号文件 | 命中内容 | 指向栈 |`：

- **信号源 = 已注册域包**：遍历 `tw/packs/*/pack.yaml` 的 `platforms` +
  `tech.signals`（deps / files_any_of / dirs_any_of / negative），按端归组逐项查。
  **本 SKILL 不重复维护具体信号清单**——新增/修改域包只改 pack.yaml，检测自动跟上
- 检测载体：子系统内依赖清单与 import 特征、根 requirements、框架配置
  （pytest.ini / capabilities 等）、目录特征——命中时记录信号文件路径与命中内容
- 另补**与栈无关的基础事实**（供步骤 3 填 profile）：语言、入口、fixture 模式
  （分端列）、设备/浏览器载体

## 步骤 2：匹配域包（计分制，**每端各自匹配**）

遍历 `tw/packs/*/pack.yaml` 的 tech.signals：deps×3 / 配置×2 / 目录×1 / negative×(-5)。
一个子系统可同时命中多个域包（web→playwright-python，app→android-appium/airtest）。
输出每端候选+命中明细，**用户确认**。单高分无 negative → 推荐仍须点头。

**判定规则（确定性，跨会话保持一致）**：
- 若根目录有 `.tw-scaffold` 标记 `playwright-python/v1`，且仅有初始化生成的 `pages/home_page.py` 和 `tests/test_smoke.py` 等模板、没有业务测试或既有约定，按 Web 新工程接入并设置 `greenfield: true`。模板依赖和冒烟测试不得充当存量业务证据。完成首个业务功能的约定回填后移除标记，后续扫描不再恢复 greenfield。
- 总分 < 3 → 不成候选；命中 negative 使总分 ≤ 0 → 直接排除
- 最高分唯一且 ≥ 3 → 推荐（仍须用户点头）
- 最高分并列 → 列出全部并列候选由用户选，**不随机代选**
- 所有候选 < 3 但仓库有实质源码 → 走「存量项目但栈未注册」分支（见文末）
- 信号全 0 且仓库近乎空（无依赖清单/无框架配置/无测试目录，或源码文件 ≤ 10 个）
  → 走 greenfield 分支（见文末）；判断不了空不空 → 问用户"新项目还是存量项目"

### 步骤 2.5：MCP 检测（委托域包文档，只读、不阻断 scan）

按匹配到的域包 **pack.yaml `auxiliary` 能力声明**执行检测；**具体命令/版本号以域包文档
为准**（知识单源，本 SKILL 不内联 npx 命令，防两处漂移）：

- 声明了 `mcp-setup-guide`（当前：android-airtest / android-appium）→ 读该文档的
  「安装」节：检测 `.mcp.json` 是否已配 mobile-mcp / appium-mcp；未配 → 按该文档给出
  推荐并引导 `/tw:setup-mcp`（其委托该包 `auxiliary.setup-mcp` 实现文档落盘）。
  暂不配置 → stage4 用手动 dump（adb 命令）
- 声明了 `setup-mcp` 但无 `mcp-setup-guide`（当前：ios-appium）→ 检测 `.mcp.json`
  是否已配 mobile-mcp / appium-mcp；未配 → 引导 `/tw:setup-mcp`（其委托该包
  `auxiliary.setup-mcp` 实现文档，内含模拟器/真机选型建议）。暂不配置 →
  按该包 `auxiliary.dump-page` 实现文档的非 MCP 方式降级（运行中会话直抓 / Appium Inspector）
- 声明了 `env-setup` 且实现文档含 Playwright MCP 体检节（当前：playwright-python 的 E7）→
  读该节：检测是否已配 Playwright MCP（`@playwright/mcp`）；未配 → 按该节提示块输出
  （一键添加命令 + 降级说明：三级定位符策略降为 page_cache/录制产物提取，可稍后
  `/tw:env-setup` 一并补齐）。ios-appium 的 mobile-mcp / appium-mcp 走上面的
  `setup-mcp` 分支，不重复处理
- 其余域包未声明上述能力键 → 跳过本步

## 步骤 3：生成 profile 草稿

- 多子系统 → 用 `tw/templates/subsystem_profile.template.md` 生成 `.claude/profiles/<sub>.md`
- 单栈 → 用 `tw/templates/project_profile.template.md` 生成 `.claude/project_profile.md`
- 自动可填：pack、paths（检测目录）、subsystem 名；**混合子系统填
  `platforms: [...]` + `pack_by_platform: {端: 域包}`**（单端只填 pack）
- TODO 待确认：**run.base_url（被测系统入口地址——录制阶段 1 与 /tw:record 的必要输入，
  新项目常缺，必须问）** / run.test_command / data_layer.entrypoints / 设备或浏览器载体 /
  **kb.path（知识库地址——每个项目不同，必须问用户；无则填 none）** /
  **DB 配置三问：① 断言通道类型（项目封装类/MCP/直连/无）② 地址与账号配置在哪个文件
  ③ 密码加密方案与所需环境变量（如 CRYPTO_KEY）。
  ⚠️ 安全红线：profile 只记"配置位置+加密方案+环境变量名"，禁写明文密码/密钥
  （profile 进 git；密码应密文存配置文件、密钥走环境变量）** /
  **feedback_channel** 由根 profile 管理，默认 `auto_submit: false`。核对 `issue_repo` 与
  `issue_url` 指向同一仓库。默认 GitHub 只做本地预览。按 `/tw:feedback` 的脱敏和回执规则处理。
- 「项目约定」从代码样本提炼，注明提取来源文件；**混合子系统按端分节写
  （`# 项目约定（web 端）` / `# 项目约定（app 端）`），单端保持平铺**
- 「项目约定」采样预算（防全库通读）：每个维度（定位符风格/用例结构/命名规范/
  fixture 约定/断言风格）最多读 2 个代表性文件——优先 base_page*.py、conftest.py、
  最近修改的存量用例与 Page Object；步骤 1 已读过的信号文件直接复用，不重复读。
  每条约定必须注明来源文件；样本间写法冲突时以较新/多数写法为准，并在条目中注明；
  禁止全目录扫描
- **「项目约定」防外推纪律**（采样预算只有 ≤2 个文件，极易把个例当主流——
  已发生过：profile 写「不继承 BasePage、__init__ 存 page/context/settings 三件套」，
  而代码库实际 21/23 个 Page Object 是 `class Foo(BasePage)` 且只存 page）：
  1. **先计数再下结论**：写"主流写法是 X"前，用 `grep -c` 一类**只计数不读内容**的
     命令核对全库分布（如 `grep -rc "class .*(BasePage)" pages/` 对比非继承数量），
     并把计数写进条目依据（`依据: 21/23 个 Page Object 继承 BasePage`）。
     计数命令不受上一条"禁止全目录扫描"约束——它不读内容
  2. **样本 < 3 个文件**支撑的条目，须在条目上标注 **「⚠️ 低置信，需人工确认」**，
     不得写成既成事实
  3. **推荐某个项目 API 前先验证它有效**：打开该方法的方法体，确认不是 `pass`、
     不是整段被注释、不是 `NotImplementedError` 占位。推荐一个空实现的 API，
     会让阶段 4 写出"调用成功但**不产生任何断言**"的假绿用例
  4. **质量过滤：计数通过 ≠ 可以升格为「项目约定」**。采样到的写法若违反**域包硬规则或 L0
     协议**（判据出处：域包 PO 指南文头的硬规则档 / `tw/protocols/assertion-protocol.md` §8 /
     域包 `auxiliary.code-boundary` 工具的 B1/B2 规则），**不得写成「项目约定」**——改写成
     「**项目现状偏差**（新代码不沿用）」条目，注明违反哪条硬规则。
     **即使 21/23 个存量文件都这么写也照此办理**：多数決只能定"可变点"（定位符风格 A/B、
     `get_xxx()` vs `assert_xxx()`、fixture 命名、目录与文件命名），定不了硬规则。
     没有这一条，差代码会被扫描"洗白"成规范，再由阶段 4 当作依据复制下去。
     - 机械判据（域包声明了 `auxiliary.code-boundary` 时**必跑**）：对采样的代表文件跑
       `python -I <plugin>/tw/packs/<pack>/tools/check_code_boundary.py --files <采样文件>`，
       error（B1/B2）命中的写法一律进「项目现状偏差」，不进「项目约定」；
       warning 中 W2（PO 暴露 `page`）若来自项目基类 → 记偏差并注明"新 PO 用 `self._page`"
     - 「项目现状偏差」是 profile 正文的独立小节（与「项目约定」并列），增量重扫时同样
       **默认保留**（人工资产）
- 「坑点表」空表头（Exit Gate 追加）

## 步骤 4：组装仓库级脚手架 + 注册表

1. 仓库级（首次接入才做，已存在跳过）：
   - `.claude/workflows/`（_template/.gitignore/dashboard/HANDOFF via gen_handoff.py）
   - CLAUDE.md 工作流章节（多子系统版：注明 profiles/ 目录与 subsystem 标签机制）
   - `.claude/project_profile.md` 仓库级骨架（kb/dashboard/external_sync + 注册表；
     单栈仓库则顶层 pack 直接填选中包）
2. 更新注册表：`project_profile.md` frontmatter 的 `subsystems:` 映射追加/更新
   `<sub>: { pack: <域包>, profile: profiles/<sub>.md, since: <YYYY-MM-DD> }`
   （YAML 为**唯一真相源**，勿在正文另建 markdown 表格——双格式必漂移；
   `validate --profile` 会校验注册表 ↔ profiles/ 文件一致性）
3. 运行 validate 确认脚手架健康（--profile 传仓库级 profile）。greenfield 接入会报
   `[greenfield]`「项目约定」为空 warning——**属预期**：回填责任在首个 feature 的阶段 8
   （gate-protocol Step 4 末）。**不要为了让它变绿而手写几条假约定**（那等于把没有样本
   支撑的猜测写成规范，比留空更糟）
4. 环境健康快检（**只读，不安装不落盘**）：按域包信号查运行环境元素——
   依赖（playwright/pytest 等）、浏览器/设备载体、pytest.ini、conftest
   （失败现场钩子/登录 fixture）、paths 目录、run.base_url。输出缺失项清单；
   有缺失 → 引导"运行 `/tw:env-setup` 逐项体检补齐（它会复检并回写 profile）"
5. 输出接手完成清单：本子系统可用命令 + 环境健康结果 + 下一步
   （环境齐 → `/tw:new-feature` 或 `/tw:record-feature`，多子系统时会问归属；
   有缺失 → 先 `/tw:env-setup`）

## 无匹配分支 / 失败保护（同前）

- 无匹配域包 → 先区分两种情况：
  - **存量项目但栈未注册**（有代码、无一域包信号命中）→ 列已注册域包，停止
    （不生成骨架）
  - **全新项目（greenfield）**：信号全 0 且仓库近乎空（判据见步骤 2 判定规则）→
    **定向接入**：询问用户目标技术栈，列出已注册域包供选定，按选定 pack 继续
    步骤 3。profile frontmatter 加 `greenfield: true`（两个模板均有注释位）；
    「项目约定」留空并**原样写入下面这段兜底指引**（它是阶段 4 在无样本时的唯一依据，
    少了它每个 feature 会各选一套风格）：

    > 新项目无存量样本。阶段 4 按**域包默认风格基线**（该包 references 的 **§0** 节，含
    > 定位符 / PO 基类与句柄 / 方法职责 / 断言写法 / fixture / 用例结构 / 命名规范 / 目录 /
    > 等待 九项默认值），并在 `stage4_plan.md` 的「遵循的项目约定」5 行里逐条标
    > 「默认（§0）」——**不许留空、不许现场发挥**。
    > 基线位置：playwright-python / ios-appium → `references/page_object_guide.md` §0；
    > android-appium / android-airtest → `references/app_page_guide.md` §0。
    > 首个 feature 完成后由**阶段 8 回填**「项目约定」并摘掉本标记（职责见
    > `tw/protocols/gate-protocol.md` Step 4 末）。不回填的后果：下个 feature（很可能是
    > 另一个会话）会再选一套 → 同项目风格分叉，且下次增量重扫的"先计数再下结论"会把
    > 两种写法都数成主流。回填前 `validate_workflow.py --profile <profile>` 会持续报
    > `[greenfield]` warning，属预期，**处置方式是回填而不是删标记**。

    「项目坑点表」照常留空表头。环境缺口交给步骤 4 快检 + `/tw:env-setup`
    （greenfield 项目**建议直接跑** `/tw:env-setup`：pytest.ini 与 conftest 骨架是它落盘的，
    那是新项目唯一自带默认模板的一层；代码风格层靠上面的 §0 基线）
- 全程不改域包；先展示后落盘；重扫一律走步骤 0 的增量合并规则（不提供整体覆盖，
  坑点表/项目约定/**项目现状偏差**/人工确认字段默认保留）
