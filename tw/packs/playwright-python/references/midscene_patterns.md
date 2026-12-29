# Midscene 视觉通道手册（AI 视觉定位）

> **定位**：与 DOM 通道（MCP a11y 树 / page_cache）并列的**补充定位通道**。
> Midscene（MIT，字节 web-infra-dev，https://midscenejs.com）用多模态视觉模型"看截图"
> 像人一样定位元素、执行操作、做视觉断言——不写 selector，天然免疫动态 ID/动态文本类坑点。
>
> **判据**：DOM 通道定位符评估为**脆弱**（命中本手册 §2 特征）、Canvas/跨域 iframe 场景、
> 或需要**视觉断言**（颜色/高亮/布局）→ 走视觉通道。
> 普通稳定定位符**仍走 DOM 通道优先**（快、免费、可重复）——视觉通道每次调用都有模型延迟与 token 成本。
>
> **纪律不变**：视觉通道不豁免"禁止不看真实 DOM 猜定位符"——prompt 同样必须基于
> page_cache 截图 / MCP 实时画面 / 实际页面观察来写，禁止凭空想象页面长什么样。

---

## §0 前置条件（引入前逐条评估，缺一即停用本通道）

1. **模型端点**：内网可达的 OpenAI 兼容多模态端点（自部署 GLM-4.6V / UI-TARS / Qwen-VL，
   或公司模型网关）。四个环境变量 + 家族标识：

   ```bash
   MIDSCENE_MODEL_BASE_URL="https://<内网端点>/v1"
   MIDSCENE_MODEL_API_KEY="..."
   MIDSCENE_MODEL_NAME="glm-4.6v"     # 或 ui-tars / qwen3.x-plus 等
   MIDSCENE_MODEL_FAMILY="glm-v"      # 必须与模型匹配，配错直接影响定位适配
   ```

   连通性验证：`npx midscene model verify`
2. **Node.js 运行时**：执行机/CI 镜像需 Node ≥ 18 + 内网 npm registry（思路同 pip 离线 wheel 源，
   见 pitfalls.md「离线环境 pip install 失败」条目）。
3. **数据合规**：截图直发所配置的模型端点，无第三方中转。内网自部署模型 = 数据不出域；
   **禁止**将含敏感业务数据的页面截图发往外网模型 API。

## §1 调用方式（Python 项目三选一）

| 方式 | 用法 | 适用 |
|------|------|------|
| **YAML + CLI**（推荐，零 Node 工程） | 写 `xx.yaml`（`page:` + `tasks:` + `output: result.json`），跑 `npx @midscene/cli xx.yaml`；Python 侧 `subprocess` 调用后读 JSON | 用例内嵌视觉步骤、CI |
| **bridge 模式** | `npx @midscene/web --bridge` 连**已登录的桌面 Chrome**（扩展确认授权） | stage5 失败诊断、SSO/验证码系统、prompt 调试 |
| **JS SDK** | `new PlaywrightAgent(page)` + `aiTap/aiInput/aiAssert/aiQuery` | 项目本身有 Node 层时 |

YAML 最小示例（含登录态 cookie 注入与结果导出）：

```yaml
page:
  url: https://<内网系统>/rules
  cookie: ./cookies.json        # 可选；SSO 复杂时改用 bridge 模式
tasks:
  - name: 配置告警基准
    flow:
      - aiTap: 规则列表中单号包含 FWB 的那一行里的告警基准按钮
        deepLocate: true
      - aiTap: 当前可见下拉菜单中的 STD/ETD 选项
      - aiAssert: 该行告警基准按钮显示为 STD/ETD
        name: alert_base_set
output: midscene_result.json    # aiQuery/aiAssert 结果导出，供 Python 断言消费
```

## §2 P1~P14 → Midscene 等价映射表

豁免度：★★★ 坑点根源是 selector 概念，视觉通道下不存在；★★☆ 规划能力缓解但仍需设检查点；★☆☆ prompt 纪律仍要求。

| # | 原坑点（DOM 通道） | DOM 通道对策 | Midscene 等价写法 | 豁免度 |
|---|---|---|---|---|
| P1 | dialog wrapper 拦截指针事件 | `click(force=True)` | `aiTap('对话框内的保存按钮')`——按视觉坐标点击，不受 pointer-events 拦截 | ★★★ |
| P2 | 模态表单需 scoped 防多弹窗误命中 | scope 到 `div.el-dialog` | prompt 带范围词：`aiTap('「编辑规则」对话框内的名称输入框')` | ★★★ |
| P3 | 保存后还有确认弹窗，误点取消丢表单 | 显式等确认弹窗再点确定 | `aiAct('点击保存，若出现确认弹窗则点击确定')`；步骤后 `aiAssert('对话框已关闭')` 设检查点 | ★★☆ |
| P4 | el-select role 非 combobox | 试 textbox；get_by_label 须先验证 for→id（P14） | 无 role 概念：`aiTap('状态字段的下拉框')` | ★★★ |
| P5 | readonly 输入框 fill 失败 | CapsLock 清空法 | 点选两步合一：`aiAct('点击状态下拉框，选择「启用」')` | ★★★ |
| P6 | 下拉残留遮挡后续字段 | 点中性区域关闭（**禁 Escape**——有 el-dialog 时会连带关掉对话框，见 P6） | aiAct 每步基于最新截图规划，可见残留菜单；显式写法：选完后 `aiTap` 目标字段前加 `aiWaitFor('下拉菜单已关闭')` | ★★☆ |
| P7 | 搜索型下拉要短关键词 | fill 短关键词再选 | **纪律不变**：`aiInput('航线搜索框', value='ALA-XIY')`（prompt 里就给短关键词，别给完整显示文本）→ `aiTap('下拉选项中的 ALA-XIY')` | ★☆☆ |
| P8 | 操作列按钮收在"更多"菜单 | 先直接定位，不可见再展开 | `aiAct('在单号包含 FWB 的行，点击操作列「更多」，再点击「停用」')` | ★★★ |
| P9 | 严格模式多元素冲突 | scope + filter + .first + :visible | 视觉描述消歧：`aiTap('对话框内的 TEST004 单元格')`；仍歧义加位置词（"第一行"/"右上角"） | ★★★ |
| P10 | 下拉菜单 ID 动态变化 | `[id^='dropdown-menu-']` + `:visible` | 无 ID 概念：`aiTap('当前展开的下拉菜单中的 STD/ETD 选项')` | ★★★ |
| P11 | 表格行文本含动态数据 | 正则匹配关键字段 | `aiTap('单号以 FWB 开头的那一行')`——prompt 只描述稳定字段 | ★★★ |
| P12 | 按钮文本随状态变化（未维护→已选值） | 正则 + 遍历回退 | 按位置/职责描述：`aiTap('该行中除「删除」外的第一个按钮')` 或 `aiAct('点击该行的告警基准按钮，无论其当前显示什么文本')` | ★★★ |
| P13 | 日期数字多处匹配（侧边栏 vs 日历） | scoped 到 `.el-picker-panel:visible` | `aiTap('日历面板中的 9 号日期', {deepLocate: true})`——视觉通道分得清"日历里的 9" | ★★★ |
| P9b/P9d | 不同字段同 placeholder（含微前端跨容器变体） | `.el-form-item` / 表单容器作用域收窄，禁 `.first` | 范围词消歧：`aiTap('「新增规则」对话框内的「起飞」输入框')`——prompt 里给容器名，不给"第一个" | ★★★ |
| P14 | label for→id 关联不成立，`get_by_label` 运行期失败 | 先验证 id 存在；改 `.el-form-item` scope + placeholder | 无 label 关联概念：`aiInput('「航班号」标签下方的输入框', 'CA1234')`——按视觉邻近描述 | ★★★ |
| §2 判别表 | el-select / el-dropdown 结构不同，取选项逻辑不可共用 | 按触发器 role 判别，PO 各留一个方法 | 视觉通道不区分组件实现：`aiAct('点击「起飞」下拉框，选择选项')`——但**断言/等待仍需按实际组件行为写**（收起与否） | ★★☆ |

## §3 prompt 编写纪律（决定视觉通道成败）

1. **视觉描述 > 功能描述**：`aiTap('person avatar icon')` ✅，`aiTap('profile center')` ❌——
   模型不知道"个人中心"长什么样，但认得出头像图标。
2. **带位置信息消歧**："页面右上角"/"表格第二行"/"对话框底部"。
3. **小元素/易混元素开 `deepLocate: true`**（多轮定位，更准但多一次模型调用）。
4. **短关键词纪律（P7）在视觉通道照样适用**——往搜索框里输入什么，是业务规则不是定位问题。
5. **断言写可判定的视觉事实**：`aiAssert('按钮下方出现红色错误提示')` ✅，`aiAssert('功能正常')` ❌。
6. **中文界面优先国产模型**（Qwen3.x / Doubao-Seed / GLM-V）；GPT 系对中文小字识别弱（OpenAI 官方承认）。
7. **禁止一条 aiAct 塞长流程**：拆步骤，每步之间放 `aiWaitFor`/`aiAssert` 检查点——
   失败时才能定位到步骤级（对齐 stage5"事实依据"纪律）。
8. **CI 回归开缓存**：YAML `agent.cache: {id: <feature>}` 或 CLI 缓存，命中后免模型调用
   （官方实测 51s→28s）；缓存文件可提交仓库，miss 自动回退模型。

## §4 与 page_cache 协同

- **prompt 调试前置**：`page_cache/<slug>/screenshot.png` 直接作为调试素材——不开浏览器，
  在 Playground（Chrome 扩展）贴截图 + prompt 验证定位思路，把失败成本从"跑一轮测试"降到"一次模型调用"。
- **缓存同构管理**：Midscene 的 `midscene_run/cache/*.cache.yaml` 与 page_cache 理念同构
  （缓存 + 失效回退），可放入 `.claude/workflows/<feature>/` 同级管理，失效由用户确认（不做自动 hash 比对）。
- **stage4 plan 标注**：视觉通道的 prompt 写入 plan 时标注来源
  （`来源: page_cache/<slug>/screenshot.png 观察` 或 `来源: bridge 模式实机验证`）。

## §5 bridge 模式（内网登录态杀手锏）

- SSO/验证码系统：bridge 连接**用户已登录的桌面 Chrome**（复用全部 cookie/插件/会话），
  dump-page 与 stage5 的登录态处理问题归零。
- stage5 失败诊断：Claude 经 `npx @midscene/web --bridge` 实时复现失败步骤、截图取证，
  比读静态失败现场强一个量级。
- **安全**：默认仅监听 127.0.0.1；`allowRemoteAccess` 仅限可信内网开启并配防火墙。

## §6 边界与反模式

- ❌ aiAssert 替代关键 DB 断言 → ✅ 资金/状态流转类**必须保持 DB 双轨**（与 pitfalls DB 断言纪律一致，
  aiAssert 是概率性判定）
- ❌ 用 aiTap 全面替换已稳定的 DOM 定位符 → ✅ DOM 优先，视觉通道只投脆弱点（延迟/成本/非确定性）
- ❌ 回归用例裸跑 aiAct 不设限 → ✅ 开缓存 + `replanningCycleLimit`（默认 20）+ 步骤级检查点
- ❌ 关键路径依赖 aiAct 自主规划 → ✅ 关键路径用 instant action（aiTap/aiInput，确定性高）
- 原生 `<select>` 需 `forceChromeSelectRendering`（默认开，渲染样式会变）
- 仅 Chromium 完整支持（CDP 依赖）；Firefox/WebKit 部分能力报错
- 非确定性：同一 prompt 的 aiAct 每次规划路径可能不同——失败重跑前先读报告确认是模型波动还是真 bug

## 交叉引用

- Element UI DOM 通道对策全集 → `element_ui_patterns.md`（P1~P14 编号一致）
- 坑点登记 → `pitfalls.md`（视觉通道新坑按同格式追加，来源项目标注实际项目）
- stage4 定位符设计流程 → `stages/stage4_case_dev.md` 4a
- stage5 失败诊断 → `stages/stage5_verify.md` + `debug_playbook.md`
