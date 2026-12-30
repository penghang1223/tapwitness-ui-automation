# 录制工作流阶段 1：录制（Playwright 域）

## 目标
用 `playwright codegen` 录制**一条真实业务流程**，产出可直接运行的脚本骨架 + 登录态 +
定位符素材。这条录制是后续所有用例的种子。

## 前置输入
- `profile.run.base_url`（目标地址；无则询问用户）
- `profile.run.viewport`（录制视口，格式 `"宽,高"`；无则按 `tools/record.md` §4 询问
  用户，**禁用 Playwright 默认 1280×720**——须与用例回放的 `new_context(viewport=...)` 一致）
- `profile`「项目约定」（命名规范、目录结构）
- 域包 `tools/record.md`（**录制机制的执行权威**——本文件只管工作流侧的登记与收尾）

## 步骤

### 1-0. 依赖检查（缺一即停）
```bash
grep -E "playwright|pytest-playwright" requirements.txt pyproject.toml 2>/dev/null
playwright --version
```
- 缺依赖 / playwright 命令失败 → 优先引导 **`/tw:env-setup`**（一键体检补齐：
  依赖、浏览器内核、pytest.ini、conftest 钩子、base_url、Playwright MCP）；
  也可手动 `pip install playwright pytest-playwright` + `playwright install` → **停止**
  （纪律不变：环境补齐后重入本阶段，禁止缺依赖硬录）

### 1a. 确定录制目标

- **前置确认**：目标流程能手工跑通（账号/权限/前置数据/环境就绪）。
  对流程不熟 → 先在普通浏览器里走一遍再启动录制；本来就熟 → 直接录。
  **数据准备/清理不录进主流程**——录制只需要一条能跑通的业务正向流程；
  可重复构造的数据方案（前置清理、造数、后置清理）在阶段 2（2e 数据计划）设计。
  **录制窗口里的每次点击都会被 codegen 录进代码且不可撤销**——试错留在录制前，
  否则录出来的是"走不通的流程"+一堆冗余操作，污染阶段 2 的场景拆解
- URL：从 `profile.run.base_url` 读；无则询问
- **录制范围（关键）**：只录**一条完整的正向主流程**。
  一条录制串多个操作也没关系——阶段 2 会拆解；但**不要在一次录制里
  混入边界/异常操作**（那些由阶段 2 派生，不需要人工录）
- 录制命名：`output_name`（如 `goods_rule_flow`），输出到
  `.claude/record-workflows/<feature>/recorded/<output_name>.py`

输出提示：
```
🎬 启动浏览器录制...
━━━━━━━━━━━━━━━━━━━━━━━━━━
目标 URL: <URL>
输出文件: .claude/record-workflows/<feature>/recorded/<output_name>.py
录制视口: <profile.run.viewport>
━━━━━━━━━━━━━━━━━━━━━━━━━━
提示：
  - 走一条完整的正向主流程即可（异常/边界由阶段 2 派生，不用录）
  - 试错留在录制前：本窗口里的每次点击都会进代码，不可撤销
  - 操作要慢，等页面加载完成
  - 避免无关点击（会生成冗余代码）
  - 滚动 / 悬停 / 拖拽 / iframe 内操作 / 文件上传下载**不会被录制**，
    遇到就在录制结束后口述补（见 1c 第 4 项）
  - 完成后关闭浏览器窗口
━━━━━━━━━━━━━━━━━━━━━━━━━━
```

### 1b. 执行录制

```bash
playwright codegen <URL> --target python-pytest \
  --viewport-size "<profile.run.viewport>" \
  --output .claude/record-workflows/<feature>/recorded/<output_name>.py
```

**登录态**（二选一，按项目现状）：
- 需要保存：追加 `--save-storage <...>/recorded/storage_state.json`
- 已有可复用：追加 `--load-storage <storage_state 文件>`

**阻塞等待用户关闭浏览器**。录制完成后检查输出文件是否存在、非空。

### 1c. 后处理（调域包 tools/record.md，不重复其内容）

按 `tw/packs/playwright-python/tools/record.md` 的以下章节执行：

1. **基础后处理**：文件非空检查 + `python -m py_compile` + 修复 codegen 正则中的
   未转义引号/脆弱文本正则（pitfalls「CodeGen 正则含未转义引号」条目）
2. **Page Object 生成**：录制流程较复杂时生成 `<output_name>_page.py`
3. **复用已有登录方法（自动）**：检测录制中的登录操作，按
   `auth fixture > LoginPage.login() > api_login()` 优先级自动替换，无需人工确认
4. **补充缺失操作**：询问用户是否需要补充 codegen 录不到的操作
   （滚动 / 悬停 / 拖拽 / iframe 内操作 / 文件上传下载），按描述插入代码
5. **登录态文件 gitignore 核查**（用了 `--save-storage` 时）：确认
   `.claude/record-workflows/.gitignore` 含 `storage_state.json`（`/tw:record-feature`
   已预置；缺则追加）——该文件含 auth token/cookie，**不进 git**，
   见 `tw/protocols/dump-artifact-protocol.md` §7 与域包 record.md §3

> **不执行 `--with-assertion` 段**（record.md 第 6 节「自动断言生成」）。断言设计归本工作流的阶段 2
> ——它包含依据收集与边界派生，比该段更强。`/tw:record` 独立使用时仍可用该段，互不影响。

### 1d. 登记 stage1_record.md

产出 `.claude/record-workflows/<feature>/stage1_record.md`：

```markdown
# <feature> 录制记录

## 录制目标
- URL: <URL>
- 录制文件: recorded/<output_name>.py
- 录制时间: <ISO-8601>

## 流程描述
<用一段话描述这条录制走了什么业务流程：从哪个页面开始、做了哪些操作、到哪结束>

## 识别到的操作序列
<导航 → 点击新增 → 填写名称 → 选择类型 → 保存 → 查询 → 删除>

## 登录态处理
<复用 auth fixture / 替换为 LoginPage.login() / 保留录制的登录代码 / 未涉及登录>

## 已补充的缺失操作
<滚动 / 悬停 / iframe 等；无则写"无">

## 已知限制
<codegen 无法录制的部分、需人工确认的地方>
```

**操作序列这一节是阶段 2 拆解的输入**，尽量写准确。

### 1e. 操作序列人工核对（不可跳过）

把 `stage1_record.md` 的「识别到的操作序列」**逐条**列给用户确认有无遗漏：

```
📋 操作序列核对
━━━━━━━━━━━━━━━━━━━━━━━━━━
[1] 导航到 <页面>
[2] 点击「新增」
[3] 填写「名称」= <值>
[4] 选择「类型」= <值>
...
━━━━━━━━━━━━━━━━━━━━━━━━━━
以上是否完整覆盖你刚才操作的流程？有无漏掉的动作？
（尤其注意下拉选择/勾选类——codegen 对同一组件的连续操作可能只录到最后一次点击）
```

- 用户指出遗漏 → 按 1c 第 4 项补代码，更新 `stage1_record.md` 后**重新核对**
- **为什么必须核对**：single 模式（`--single` 只开发录制的这条）下阶段 2 不拆解场景，
  `stage2_cases.json` 的 steps **直接照抄录制序列**——录制漏步骤不会在阶段 2 暴露，
  要到阶段 4 执行才发现，且表现极隐蔽（必填字段漏填 → 前端校验拦截：对话框不关、
  **无全局提示**、只在字段下方显示红字，极易被误判为定位符问题空转）
- full-auto（`record-auto --full`）无法暂停时：序列表照样输出并写入 stage1_record.md，
  在阶段条目记 `review_needed = true` 留痕（与被跳过的审查门同语义，见 gate-protocol §4），
  事后人工可核对

**分工（两道网各管一类，不可互替）**：

| 网 | 抓什么 | 抓不到什么 |
|---|---|---|
| 本节核对（阶段 1） | **录制漏了**——用户做过但 codegen 没录到 | 实现漏了（录制里有、写 PO 时丢了） |
| 阶段 5 审核 checklist 2.2/2.3 | **实现漏了**——steps/断言逐条对账 | 录制本身就漏的（清单里就没有） |

> ⚠️ bypass 阶段 5 审核 ≠ "反正后面会跑出来"——实现漏步骤的表现常是**断言少、步骤少**
> 而非跑失败，阶段 4 执行不一定暴露。跳过审核 = 这道网静默失效。

### 1f. 询问是否继续

输出：
```
✅ 录制完成
━━━━━━━━━━━━━━━━━━━━━━━━━━
生成文件：
  - recorded/<output_name>.py
  [- recorded/<output_name>_page.py]
  [- recorded/storage_state.json]
  - stage1_record.md
━━━━━━━━━━━━━━━━━━━━━━━━━━
下一步：/tw:record-casegen（从这条录制派生完整用例清单；
       只想开发录制的这条 → /tw:record-casegen --single）
```

## 产出要求
交付 stage1_record.md 和已检查的非空录制脚本。

## 审查门判据
1e 展示顺序和值，漏步先补录。单条模式需明确核对。

## 反模式
- ❌ 一次录制里混入正常流程 + 异常操作 → ✅ 只录正向主流程，异常由阶段 2 派生
- ❌ 录制时随手点无关按钮 → ✅ 冗余操作会污染拆解结果
- ❌ 录制完直接手写断言 → ✅ 断言交阶段 2（含依据收集，避免凭空设计）
- ❌ codegen 产物不 review 就用 → ✅ 至少过一遍 py_compile 与引号转义检查
- ❌ 跳过 1e 操作序列核对直接进 casegen → ✅ 逐条确认无遗漏（single 模式没有阶段 2 拆解兜底）

## Exit Gate 输入
- 产出物：stage1_record.md + recorded/*.py
- 坑点候选：录制中暴露的环境/登录态问题（路由建议：项目层）
- substeps：无
