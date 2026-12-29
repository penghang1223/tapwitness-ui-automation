# dump 产物落盘协议（跨域包唯一真相源）

> **定位**：规定 `/tw:dump-page` 与各域包阶段 4 的 4-pre 采集**产物存哪里、叫什么名字**。
> 域包只决定**抓取方式**（uiautomator / `page.content()` / MCP）与**结构树文件格式**
> （HTML vs XML）；**存放位置一律以本文件为准，域包不得自行规定**。
>
> 消费方（改本文件前先核对这里，防漂移）：
> - 四域包 `tools/dump_page*.md`（抓取实现）
> - `skills/dump-page/SKILL.md`（批量模式 / 单页按需模式）
> - playwright `stages/stage4_case_dev.md`（4-pre 分级采集）、`stages/stage5_verify.md`（按需采集）
> - 录制驱动 `workflows/record-driven/stages/stage3_case_dev.md`（3-pre）
> - `skills/new-feature`、`skills/record-feature`（`.gitignore` 脚手架）
> - 校验：`tw/tools/validate_workflow.py --check-dump-contract`

## 1. 存放位置

page_cache 跟随**所属工作流**的 feature 根，两条工作流各自独立、**不共用缓存**：

| 工作流 | feature 根 | page_cache 位置 |
|---|---|---|
| 8 阶段工作流 | `.claude/workflows/<feature>/` | `.claude/workflows/<feature>/page_cache/` |
| 录制驱动工作流 | `.claude/record-workflows/<feature>/` | `.claude/record-workflows/<feature>/page_cache/` |

解析方式：读当前工作流的 `.current` 指针（`.claude/workflows/.current` 或
`.claude/record-workflows/.current`）确定 feature 名与根目录，再拼 `page_cache/`。
调用方必须显式传入 feature 名与根目录，**不靠猜**。

## 2. 目录结构

```
page_cache/
├── manifest.json              # 索引（schema 见 §4）
└── <slug>/                    # slug 规则见 §5
    ├── <结构树文件>            # 文件名按域包，见 §3
    ├── screenshot.png         # 全页 / 整屏截图
    ├── a11y_tree.txt          # 可选，仅 Web MCP 模式
    └── <state>/               # 可选，仅多状态页面，见 §6
        ├── <结构树文件>
        └── screenshot.png
```

## 3. 结构树文件名（按域包）

| 域包 | 结构树文件 | 截图 | a11y 树 |
|---|---|---|---|
| playwright-python | `dom.html`（`page.content()`） | `screenshot.png` | `a11y_tree.txt` |
| android-appium | `ui.xml`（uiautomator dump / `driver.page_source`） | `screenshot.png` | — |
| android-airtest | `ui.xml`（uiautomator dump / Poco hierarchy） | `screenshot.png` | — |
| ios-appium | `ui.xml`（`driver.page_source`） | `screenshot.png` | — |

**除结构树文件名外，四域包一律相同**。移动端另需在摘要里记域内上下文：
android 记 `current_activity`（Activity 链排查用），ios 记 PageSource 抓取时间点
（lazy 元素排查用）。

## 4. manifest.json schema

`files` 的 **key 固定**为 `dom` / `screenshot` / `a11y_tree`，**value 是实际相对路径**
——所以移动端填 `"dom": "login_page/ui.xml"` 合法，无需改 schema。

```json
{
  "version": 1,
  "feature": "<feature 名>",
  "workflow": "8-stage | record-driven",
  "created_at": "2026-09-05T10:00:00",
  "updated_at": "2026-09-05T10:30:00",
  "source": "stage1_business.md",
  "capture_mode": "mcp | script | reuse | codegen",
  "env": "SIT | UAT | <环境标识>",
  "pages": [
    {
      "name": "航后任务书页",
      "slug": "post_flight_task_book",
      "step": 1,
      "action": "填写航后任务书",
      "captured_at": "2026-09-05T10:05:00",
      "files": {
        "dom": "post_flight_task_book/dom.html",
        "screenshot": "post_flight_task_book/screenshot.png",
        "a11y_tree": "post_flight_task_book/a11y_tree.txt"
      },
      "states": ["01_正班任务书", "02_本场训练任务书"],
      "user_note": ""
    }
  ]
}
```

- `files` 中该域不产出的 key（如移动端的 `a11y_tree`）**省略不写**，不留空字符串
- `states` 可选，仅多状态页面填（见 §6），单状态页面省略
- `user_note` 记触发来源，如「阶段 5 第 2 轮按需采集」「来源 failure-scene」

## 5. slug 生成规则

优先使用页面 URL 路径片段或英文缩写，避免中文目录名（兼容性和命令行友好）：
- 从 URL 提取：`/taskbook/post-flight` → `taskbook_post_flight`
- 从英文名提取：`"Login Page"` → `login_page`
- 中文名转拼音/英文：`"航后任务书页"` → `post_flight_task_book`（或 `hanghou_renwushu`）
- 规则：全小写，空格/特殊字符转下划线，去掉无意义后缀（如"页"/"Page"）

## 6. 多状态页面（状态驱动表单）

字段集合**随选择变化**的页面（Element UI 表单普遍如此），只 dump 初始态会漏掉
全部展开字段。此类页面按 `<slug>/<state>/` 分状态落盘：

```
page_cache/order_form/
├── 01_初始态/{dom.html, screenshot.png}
└── 02_选完发报渠道/{dom.html, screenshot.png}
```

配套约定：
- 状态名带步号前缀，与采集脚本的 STEPS 顺序一致
- manifest 该 page 条目的 `states` 数组按顺序列出状态名
- 摘要中额外给出**「字段 → 首次出现于第几步」对照表**，供阶段 3/4 的 plan 直接填同名列
- 抓每个状态前必须等展开动画结束（`wait_for_timeout(500)` 不可省），否则抓到半展开 DOM

## 7. 不进 git

page_cache 是过程产物，不进 git：

| 产物 | 由谁写入 `.gitignore` | 位置 |
|---|---|---|
| `page_cache/` | `/tw:new-feature`、`/tw:record-feature`（无则追加） | `.claude/workflows/.gitignore`、`.claude/record-workflows/.gitignore` |
| `page_cache/`（存量项目补） | `/tw:env-setup` 复检时顺带补（存量项目不会重跑 new-feature） | 同上 |
| `screenshots/` | `/tw:env-setup`（生成 conftest 钩子时；条目号随域包：playwright E4 / iOS E7） | **项目根** `.gitignore` |
| `storage_state.json`（录制登录态，**含 auth token/cookie**） | `/tw:record-feature` 预置；录制工作流阶段 1 后处理复查（缺则追加）；存量项目 `/tw:env-setup` 补 conftest 钩子时顺带补 | `.claude/record-workflows/.gitignore` |

`page_cache/` 与 `storage_state.json` 规则无内部斜杠，按 gitignore 语义匹配任意层级的
同名目录/文件，无需写成 `*/page_cache/` 或 `*/storage_state.json`。

> ⚠️ `storage_state.json` 是 `--save-storage` 产出的会话文件（cookie + localStorage，
> 含认证令牌），**提交进 git 即泄漏登录态**。`/tw:record` 独立使用（产物不在
> `.claude/record-workflows/` 下）时，由 record.md 的 Storage State 检查段提示用户
> 手动忽略产物目录下的该文件。

## 8. 与失败现场（`screenshots/`）的分工

| | page_cache | screenshots/ |
|---|---|---|
| 产生方式 | 主动采集（阶段 4 4-pre / 阶段 5 按需 / `/tw:dump-page`） | conftest 钩子在用例失败瞬间自动写 |
| 生命周期 | 跟 feature（随 feature 目录） | 跟项目，每次重跑覆盖同名文件 |
| 路径来源 | 本协议 §1（固定） | `profile.paths.screenshot_dir`，默认项目根 `screenshots/` |
| 用途 | 设计定位符、跨阶段复用 | 失败现场证据 |

**冲突时以失败现场为准**（含真实前置状态 + 真实数据）。阶段 5 按需采集优先读失败
现场 DOM（近乎免费且最准），命中则写回缓存并在 `user_note` 标 `来源 failure-scene`。

## 9. 消费顺序（读哪个先）

同一状态目录下三个产物**信息密度与阅读成本倒挂**（实测：`dom.html` 约 2 MB vs
`a11y_tree.txt` 约 20 KB，体积差 100 倍；a11y 树是 role/name 语义、正对应
`get_by_role` 定位思路，dom.html 含大量样式与无关节点）。消费一律按此顺序：

| 顺序 | 产物 | 用途 |
|---|---|---|
| 1 | `screenshot.png` | **视觉态**：布局/可见性/红字校验提示/遮挡——一眼看出，成本近乎 0 |
| 2 | `a11y_tree.txt` | **语义结构**：role/name/层级，定位符设计的主来源。MCP 可用时 `browser_snapshot` 是首选来源（原生、按需、可交互），脚本落盘的 a11y 树是 MCP 不可用时的兜底 |
| 3 | 结构树（`dom.html` / `ui.xml`） | **仅兜底**：需要 CSS 类名/属性值时查（如 `.el-select-dropdown`、`placeholder=`、`is-required`），**不要用它做结构理解、不要全文 grep 找表单字段** |

**结构树是兜底，不是首选**——全文 grep 大体积 HTML 是阶段净耗时的主要浪费源
（实证：同一信息 a11y 树可直接阅读，grep dom.html 需约 10 轮）。
各阶段指令（录制驱动 3-pre / 阶段 4 抓现场，8 阶段 4-pre / 阶段 5 按需采集）
引用本节，不另行规定顺序。
