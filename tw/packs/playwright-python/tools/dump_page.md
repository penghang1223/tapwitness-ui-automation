# dump-page 实现（playwright-python 域）

## 抓取方式（按现场条件选一）

### 落盘位置（所有方式通用，先读）

产物一律写 `page_cache/<slug>/`——**具体根目录与文件名以
`tw/protocols/dump-artifact-protocol.md` 为准**（本域：`dom.html` + `screenshot.png`
+ `a11y_tree.txt`）。下文示例统一用 `OUT` 变量指代该目录，**不要写裸文件名**
（裸名会落到当前工作目录，阶段 4/5 引用不到）。

```python
from pathlib import Path
OUT = Path(".claude/workflows/<feature>/page_cache/<slug>")   # 录制工作流换成
OUT.mkdir(parents=True, exist_ok=True)                        # .claude/record-workflows/
```

### 方式 0：Playwright MCP（首选，会话已接入时）

MCP 配置：`npx @playwright/mcp@latest`（用户级或项目 .mcp.json）。
优势：拿 **accessibility tree**（role/name 结构，天然对应 get_by_role 定位思路）。

```
browser_snapshot                  ← 页面 a11y 树（元素 role/name/层级）
browser_take_screenshot           ← 截图
browser_generate_locator          ← 对指定元素生成最佳实践定位符（阶段 4 直接用）
browser_console_messages          ← 控制台报错（调试用）
browser_storage_state             ← 登录态存取
```

登录态：先 browser_set_storage_state 注入项目 storage_state，或按 profile 项目
约定的验证码绕过方式登录（如 JWT 则 browser_evaluate 注入 token）。

### 方式 1：复用项目运行中的浏览器会话（MCP 缺失时）
若项目测试可暂停在有头模式：
```python
# 在调试断点/脚本中执行
(OUT / "dom.html").write_text(page.content(), encoding="utf-8")
page.screenshot(path=OUT / "screenshot.png", full_page=True)
```

### 方式 2：独立脚本直连被测环境
```python
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    # 视口取 profile.run.viewport（如 "1880,880"）——与录制/回放一致。
    # 勿写死数值、勿用 Playwright 默认 1280×720：dump 到的 DOM 须与录制/回放同视口，
    # 否则响应式布局下采集到的元素与用例实际命中的不是同一套
    w, h = (int(x) for x in "<profile.run.viewport>".split(","))
    page = browser.new_page(viewport={"width": w, "height": h})
    page.goto("<被测页面 URL，环境从 profile.run 取>")
    # 需要登录态：复用项目的 storage_state 文件或走项目的登录 PO
    page.wait_for_load_state("load")
    (OUT / "dom.html").write_text(page.content(), encoding="utf-8")
    page.screenshot(path=OUT / "screenshot.png", full_page=True)
```

### 方式 3：codegen 录制（探索交互路径时）
```bash
python -m playwright codegen <URL>
```

### 方式 4：分步快照（**状态驱动表单必用**）

**适用**：字段集合**随选择变化**的页面——Element UI 表单普遍如此（选完某字段后
展开出全新字段与子表格）。这类页面**只 dump 初始态会漏掉全部展开字段**，
不是抓取工具的问题，是快照时机的问题。

**做法**：按流程分支逐步驱动，每个关键状态单独落盘。

```python
from playwright.sync_api import sync_playwright

# 每选完一个"会改变表单结构"的字段就加一步
STEPS = [
    ("01_初始态", lambda p: None),
    ("02_选完发报渠道", lambda p: p.locator(".el-form-item")
                                   .filter(has_text="发报渠道")
                                   .get_by_placeholder("全部").click()),
]

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    w, h = (int(x) for x in "<profile.run.viewport>".split(","))
    page = browser.new_page(viewport={"width": w, "height": h})
    page.goto("<被测页面 URL>")
    page.wait_for_load_state("load")
    # 需要登录态：复用项目的 storage_state 文件或走项目的登录 PO

    for name, act in STEPS:
        act(page)
        page.wait_for_load_state("load")
        page.wait_for_timeout(500)   # 等展开动画结束，避免抓到半展开的 DOM
        state_dir = OUT / name       # 多状态：<slug>/<state>/，见落盘协议 §6
        state_dir.mkdir(parents=True, exist_ok=True)
        (state_dir / "dom.html").write_text(page.content(), encoding="utf-8")
        page.screenshot(path=state_dir / "screenshot.png", full_page=True)
```

**产出约定**：每个状态一份结构树 + 截图，落在 `<slug>/<state>/` 下（状态名带步号前缀，
与 `STEPS` 顺序一致），并在 manifest 该页条目的 `states` 数组按序列出；摘要里额外给出
**「字段 → 首次出现于第几步」对照表**，供阶段 3 的 plan 直接填同名那一列。

> ⚠️ 展开动画未结束时抓到的 DOM 是半展开的——`wait_for_timeout(500)` 不可省。
> 动画导致的"伪可见"问题另见 `references/element_ui_patterns.md` §4 P9c。

## iframe 场景
目标元素在 iframe 内时，dump 后同时给出 iframe 层级说明：
```python
for i, fr in enumerate(page.frames):
    print(i, fr.name, fr.url)
```

## 输出约定
- 产物落 `page_cache/<slug>/`（位置/文件名见 `tw/protocols/dump-artifact-protocol.md`），
  **不进 git**
- 给出摘要：页面标题、表单/按钮/表格元素清单（name/role/text）、iframe 层级；
  微前端项目（存在 `__qiankun_microapp_wrapper_for_*` 容器）在摘要中标注 wrapper 清单
- **消费顺序**（消费方按此读，见协议 §9）：截图（视觉态）→ `a11y_tree.txt`（语义结构，
  MCP 可用时 `browser_snapshot` 首选）→ `dom.html`（**仅兜底**——查 CSS 类名/属性值用，
  不要全文 grep 做结构理解）
- 供阶段 4 写定位符、阶段 5 对比 DOM 变化使用

---

## 批量抓取模式（从 stage1 页面流程表提取）

### 触发条件
当调用方传入 feature 名或 `--batch` 参数时，进入批量模式。

### 流程
1. 读取 `.claude/workflows/<feature>/stage1_business.md`，解析「页面流程」表格
2. 提取不重复的页面清单（同一页面可能多个步骤访问，按页面名去重）
3. 初始化/加载 `.claude/workflows/<feature>/page_cache/manifest.json`
4. 检查缓存：对已有缓存的页面，逐页询问用户：
   ```
   页面「<页面名>」已有缓存（抓取时间：<captured_at>）。最近改过吗？[y/n/skip]
   y = 重新抓取覆盖  n = 跳过用缓存  skip = 跳过此页继续
   ```
5. 对每个需要抓取的页面（无缓存或用户选 y），执行「单页抓取循环」：

   **通道 A（默认，MCP 可用）：AI 自动导航抓取，无需逐页人工到位**
   a. 确认登录态（见下方「登录态处理」）
   b. `browser_navigate` 到达该页面——导航路径取自 stage1 页面流程表的
      步骤/操作列；需前置操作才能到达的页面（如"点击行进入详情"）由 AI
      依流程表自行操作到达
   c. `browser_snapshot` + `browser_take_screenshot`，保存到 `page_cache/<slug>/`，
      更新 manifest.json 该页条目
   d. 输出本页摘要（元素清单、iframe 层级）
   e. 自动导航失败（页面不可达/需要验证码/流程表不足以到达）→ 该页降级通道 B

   **通道 B（兜底，MCP 不可用或自动导航失败）：人工导航 + AI 抓取**
   a. 提示用户导航到目标页面：
      ```
      [步骤 N/总数] 请导航到「<页面名>」（步骤 <step>：<操作>）
      到达正确页面后回复 'ok'，回复 'skip' 跳过此页
      ```
   b. 等待用户确认
   c. 用当前最佳方式抓取（MCP 优先，见上方 4 种方式）
   d. 保存到 `page_cache/<slug>/` 下
   e. 更新 manifest.json 中该 page 条目
   f. 输出本页摘要

   **汇总时区分两通道**：自动抓取 N 页 / 人工协助 M 页 / 失败待补 K 页（含原因）。

6. 全部完成后，输出汇总：
   ```
   已抓取 N 个页面（自动 X / 人工协助 Y）：[页面列表]
   跳过 M 个页面（使用缓存）：[页面列表]
   失败待补 K 个页面：[页面列表 + 原因]
   缓存位置：.claude/workflows/<feature>/page_cache/
   ```

### 登录态处理
批量抓取前，先确认登录态有效：
- MCP 模式：检查 browser_storage_state 是否可用，不可用则按 profile 方式登录
- 脚本模式：启动时注入 storage_state
- 若批量过程中登录态失效（页面跳转到登录页），提示用户重新登录后从当前页继续

---

## 单页按需模式（阶段 5 探查-修复循环触发）

### 触发条件
调用方传入**单个页面**（页面名/slug，可带导航路径与 feature 名）。典型场景：阶段 4
分级采集时该页被判为 C 类延后，阶段 5 修复循环归因为定位符/断言不符，需要当场补事实。

### 流程
1. 缓存识别：`.claude/workflows/<feature>/page_cache/<slug>/`
   - 已存在且含目标元素 → 直接返回该缓存，不重复采集
2. 按优先级取事实：
   a. **读 conftest 失败现场 DOM**（近乎免费且最准）：`screenshots/<safe_name>.html`
      即失败瞬间完整 DOM——含目标元素就用它作事实来源，无需再开浏览器；
      写回缓存时在 `user_note` 标注来源 failure-scene
   b. **MCP 实时**：`browser_navigate` 到该页（登录态/前置操作按批量模式规则处理，
      前置 >2 步同样不硬导航）→ `browser_snapshot` + `browser_take_screenshot`
   c. **脚本单页**：方式 2，只导航该页
3. 写回缓存：存入 `page_cache/<slug>/`，更新 manifest.json 对应条目
   （`captured_at`；`user_note` 记触发来源，如"阶段 5 第 2 轮按需采集"）
4. 输出该页简要摘要（元素清单 / iframe 层级）

### 与批量模式的差异
- **不询问用户 y/n**——按需采集由失败触发，事实是当下就要用的
- 只处理一个页面；页面必须人工导航才能到达（向导/验证码）→ 用 a 的失败现场 DOM，
  仍不行 → 请用户人工导航协助一轮（通道 B），再不行 → 报告该页事实缺口，不循环空转

---

## 缓存目录协议

**唯一真相源已上移到框架层：`tw/protocols/dump-artifact-protocol.md`**——
存放位置（含录制工作流的 `.claude/record-workflows/` 根）、目录结构、
manifest.json schema、slug 生成规则、多状态页面、`.gitignore` 规则全在那里。
本文件只保留本域差异：

| 本域 | 值 |
|---|---|
| 结构树文件 | `dom.html`（`page.content()`） |
| 截图 | `screenshot.png`（`full_page=True`） |
| a11y 树 | `a11y_tree.txt`（仅 MCP 模式产出） |

改落盘位置或 manifest 字段 → 改协议文件，**不要改回这里**（复制会漂移，
`--check-dump-contract` 会拦）。

