# Playwright 录制工具

> 基于 `playwright codegen` 的浏览器操作录制，生成 Python 测试代码骨架。
> 由元命令 `/tw:record` 委托调用，不直接触发。

## 前置检查

### 1. 依赖检查
确认项目根目录有 playwright 依赖：
```bash
# 检查 requirements.txt 或 pyproject.toml
grep -E "playwright|pytest-playwright" requirements.txt pyproject.toml 2>/dev/null
```
缺失 → 优先引导 **`/tw:env-setup`**（一键体检补齐：依赖、浏览器内核、pytest.ini、
conftest 钩子、base_url、Playwright MCP）；也可手动 `pip install playwright pytest-playwright`
→ **停止**（环境就绪后重新运行本命令，禁止缺依赖硬录）

### 2. Playwright 安装检查
```bash
playwright --version
```
失败 → 优先引导 **`/tw:env-setup`**（含 E2 浏览器内核检查与补装）；也可手动
`pip install --upgrade playwright && playwright install` → **停止**（就绪后重跑本命令）

### 3. URL 确认
若元命令未传入 `--url`：
- 读 `.claude/project_profile.md` 的 `run.base_url`（或 `run.test_command` 提取）
- 无 → 询问用户："请输入目标 URL："

### 4. 视口确认（录制与回放必须一致）
读 `.claude/project_profile.md` 的 `run.viewport`（格式 `"宽,高"`，如 `1880,880`）：
- 有 → 直接作为 `--viewport-size` 取值
- 无 → **询问用户**："请输入录制视口（宽,高），需与用例回放的
  `new_context(viewport=...)` 一致："，并读项目 conftest 的 `new_context(viewport=...)`
  作为默认建议
- **禁止静默沿用 Playwright 内置默认值 1280×720**（`browserContext.js`）：
  录制视口与回放视口不一致 → 响应式布局下定位符失效、折叠元素（如 Element UI
  表格操作列）漏录，产出跑不通的录制。详见 pitfalls.md「录制视口未对齐回放」条目

## 执行录制

### 构建 codegen 命令

> 参数取值经 `playwright codegen --help` 校验。两个易错点：
> - `--target` 的 Python pytest 取值是 **`python-pytest`**，写 `pytest` 会报
>   `Error: Unsupported language: 'pytest'`，浏览器根本不启动
> - `--viewport-size` 必须显式传，否则落到 Playwright 默认 1280×720

```bash
# 基础命令
playwright codegen <URL> \
  --target python-pytest \
  --viewport-size "<viewport>" \
  --output <output_path>/<output_name>.py

# 若 --storage-state
playwright codegen <URL> \
  --target python-pytest \
  --viewport-size "<viewport>" \
  --output <output_path>/<output_name>.py \
  --save-storage <output_path>/storage_state.json

# 若 --url 含认证（如 cookie）
playwright codegen <URL> \
  --target python-pytest \
  --viewport-size "<viewport>" \
  --output <output_path>/<output_name>.py \
  --load-storage <storage_state_file>
```

**参数说明**：
- `<URL>`：目标页面 URL
- `<viewport>`：`profile.run.viewport`（格式 `"宽,高"`），见「前置检查 §4 视口确认」
- `<output_path>`：
  - 有 `feature_name` → `.claude/workflows/<feature>/`
  - 无 → 当前目录 `.`
- `<output_name>`：用户指定（如 `login_flow.py`）
- `--save-storage` 产物 `storage_state.json` **含 auth token/cookie，严禁进 git**——
  gitignore 核实动作见「后处理 §3 Storage State 检查」与
  `tw/protocols/dump-artifact-protocol.md` §7

### 启动录制

1. 输出提示：
   ```
   🎬 启动浏览器录制...
   ━━━━━━━━━━━━━━━━━━━━━━
   目标 URL: <URL>
   输出文件: <output_path>/<output_name>.py
   录制模式: 操作浏览器，关闭后自动生成代码
   ━━━━━━━━━━━━━━━━━━━━━━
   提示：
     - 录制时操作要慢，等待页面加载完成
     - 避免无关点击（会生成冗余代码）
     - 滚动 / 悬停 / 拖拽 / iframe 内操作 / 文件上传下载**不会被录制**，
       遇到就在录制结束后口述补（见「后处理 §5 补充缺失操作」）
     - 完成后关闭浏览器窗口
   ```

2. 执行 codegen 命令（**阻塞**，等待用户关闭浏览器）

3. 录制完成后检查输出文件是否存在

## 后处理

### 1. 基础后处理（总是执行）

读取生成的 `<output_name>.py`，检查：
- 文件是否为空 → 提示"录制未生成代码（可能未操作或操作过快）"
- 是否有语法错误 → `python -m py_compile <output_name>.py`
- **定位符中未转义引号/脆弱文本正则**：codegen 生成的文本正则（`re.compile(r"^...")`）遇特殊字符（引号、中文标点）易产出语法错误或脆弱定位符 → 简化为通用定位符（如 `get_by_placeholder('请输入').nth(i)`）；见 pitfalls.md「CodeGen 正则含未转义引号」条目

### 2. Page Object 生成（若 `--page-object`）

**目标**：从录制的测试代码提取 Page Object 类。

**步骤**：
1. 读取 `<output_name>.py`
2. 提取所有 locator 定义（如 `page.locator("...")`、`page.get_by_role(...)`）
3. 提取操作方法（如 `.click()`、`.fill()`）
4. 生成 `<output_name>_page.py`：
   ```python
   from playwright.sync_api import Page
   
   class <ClassName>Page:
       def __init__(self, page: Page):
           self.page = page
           # 提取的 locator
           self.username_input = page.get_by_role("textbox", name="用户名")
           self.password_input = page.get_by_role("textbox", name="密码")
           self.login_button = page.get_by_role("button", name="登录")
       
       def login(self, username: str, password: str):
           self.username_input.fill(username)
           self.password_input.fill(password)
           self.login_button.click()
   ```
5. 修改 `<output_name>.py`：导入 Page Object 并使用

**命名规则**：
- 类名：`<output_name>` 转 PascalCase + `Page` 后缀（如 `login_flow` → `LoginFlowPage`）
- 方法名：从操作序列推断（如"填写用户名+密码+点击登录" → `login()`）

### 3. Storage State 检查（若 `--storage-state`）

检查 `<output_path>/storage_state.json` 是否存在：
- 存在 → 提示"登录态已保存到 storage_state.json"，并**核实该文件被 git 忽略**——
  storage_state.json 含 auth token/cookie，**提交进 git 即泄漏登录态**：
  - 录制工作流产物（`.claude/record-workflows/` 下）→ 确认 `.claude/record-workflows/.gitignore`
    含 `storage_state.json`（`/tw:record-feature` 已预置；缺则追加）
  - `/tw:record` 独立使用（产物在其他目录）→ 提示用户把该文件加入对应 `.gitignore`
  - 见 `tw/protocols/dump-artifact-protocol.md` §7
- 不存在 → 提示"未检测到登录操作，storage_state.json 未生成"

### 4. 复用已有登录方法（自动，无需人工确认）

**触发条件**：录制的代码中包含登录操作

#### Step 1: 检测登录操作

分析录制的代码，检测以下模式：
- 连续出现 `fill("...用户名...")` + `fill("...密码...")` + `click("...登录...")`
- locator 或 text 包含关键词：`login`、`登录`、`用户名`、`密码`、`username`、`password`

示例检测：
```python
# 录制的代码中包含：
page.get_by_role("textbox", name="用户名").fill("admin")
page.get_by_role("textbox", name="密码").fill("123456")
page.get_by_role("button", name="登录").click()

# 检测到登录操作 ✅
```

#### Step 2: 搜索项目已有登录方法

1. 读取 `profile.data_layer.entrypoints`，获取项目封装的登录类
2. 搜索项目中的登录相关代码：
   ```bash
   # 搜索登录相关文件
   find . -name "*login*.py" -o -name "*auth*.py"
   
   # 搜索登录方法定义
   grep -rn "class LoginPage" --include="*.py"
   grep -rn "def login(" --include="*.py"
   grep -rn "def auth" --include="conftest.py"
   ```

3. 按优先级选择最佳登录方法（**自动选择，不询问用户**）：
   - **优先级 1**：`auth` fixture（conftest.py 中定义）— 最推荐，自动化程度最高
   - **优先级 2**：`LoginPage.login()` 方法 — 项目封装的登录类
   - **优先级 3**：`api_login()` 或其他登录工具函数
   - **优先级 4**：未找到 → 保留录制的登录代码

#### Step 3: 自动替换代码

根据检测结果自动执行替换：

- **找到 `auth` fixture**：
  - 删除录制的登录代码（fill + click）
  - 确保测试函数参数包含 `auth`
  - 添加注释：`# 使用 auth fixture 自动登录`

- **找到 `LoginPage` 类**：
  - 删除录制的登录代码
  - 替换为 `login_page.login("admin", "123456")`（账号密码从录制代码提取）
  - 添加导入语句：`from pages.login_page import LoginPage`

- **找到其他登录函数**：
  - 删除录制的登录代码
  - 替换为函数调用
  - 添加导入语句

- **未找到任何登录方法**：
  - 保留录制的登录代码原样
  - 输出提示：「未检测到项目已有登录方法，保留录制的登录代码。建议后续封装到 conftest.py 或 pages/login_page.py」

#### Step 4: 输出替换报告

```
🔐 自动复用登录方法
━━━━━━━━━━━━━━━━━━━━━━━━━━
检测到项目已有登录方法：auth fixture — conftest.py

已替换登录代码：
删除：
  - page.get_by_role("textbox", name="用户名").fill("admin")
  - page.get_by_role("textbox", name="密码").fill("123456")
  - page.get_by_role("button", name="登录").click()

替换为：
  - # 使用 auth fixture 自动登录（测试函数参数包含 auth）

✅ 无需人工干预，继续后续流程
━━━━━━━━━━━━━━━━━━━━━━━━━━
```

### 5. 补充缺失操作（若用户提供描述）

**触发条件**：元命令传入"用户描述的缺失操作"（非空）

**输入**：
- `recorded_file`：录制的代码文件路径
- `description`：用户的自然语言描述

#### Step 1: 解析描述

从用户描述中提取操作列表。每个操作包含：
- 操作类型（scroll/hover/drag/iframe/upload）
- 目标元素（描述中的定位信息）
- 参数（如滚动距离、文件路径）
- 上下文（在哪个操作之后/之前）

示例解析：
```
用户: "登录后需要向下滚动到页面底部，然后悬停在菜单上，再点击提交"

解析结果:
[
  {
    "type": "scroll",
    "target": "页面底部",
    "params": {"direction": "down", "distance": "large"},
    "context": "after: 登录操作"
  },
  {
    "type": "hover",
    "target": "菜单",
    "params": {},
    "context": "after: 滚动"
  },
  {
    "type": "click",
    "target": "提交按钮",
    "params": {},
    "context": "after: 悬停"
  }
]
```

#### Step 2: 定位插入点

读取录制代码，找到上下文对应的操作位置：
- "after: 登录操作" → 找到登录相关代码（如 `fill("用户名")` + `click("登录")`）
- 在其后插入新代码

#### Step 3: 生成代码

按操作类型生成 Playwright 代码：

| 操作类型 | 生成代码 |
|---|---|
| scroll（滚动） | `page.mouse.wheel(0, 500)` 或 `element.scroll_into_view_if_needed()` |
| hover（悬停） | `page.locator("...").hover()` |
| drag（拖拽） | `page.drag_and_drop(source, target)` |
| iframe | `page.frame_locator("iframe").locator("...")` |
| upload（上传） | `page.set_input_files("input[type=file]", files)` |

**Locator 生成规则**：
- 优先用 getByRole/getByText（从描述中提取）
- 若无明确信息，生成占位符 `# TODO: 补充 locator`

#### Step 4: 插入代码

将生成的代码插入到录制代码的对应位置。

#### Step 5: 输出补充报告

```
🤖 补充完成
━━━━━━━━━━━━━━━━━━━━━━━━━━
已补充 N 个操作：
  1. [scroll] page.mouse.wheel(0, 500)  # 向下滚动
     插入位置: 第 15 行（登录后）
  2. [hover] page.locator("菜单").hover()  # 悬停菜单
     插入位置: 第 16 行
  3. [click] page.locator("提交").click()  # 点击提交
     插入位置: 第 17 行
━━━━━━━━━━━━━━━━━━━━━━━━━━
```

#### 常见问题

**Q: 用户描述模糊怎么办？**
A: 生成占位符代码 `# TODO: 补充 locator`，让用户后续手动调整。

**Q: 插入位置不准确怎么办？**
A: 输出报告中标注插入位置，让用户 review 后可手动调整。

### 6. 自动断言生成（可选，录制后自动生成断言建议）

**触发条件**：元命令传入 `--with-assertion` 参数

**目标**：从录制代码中提取操作序列，推断验证点，生成断言代码建议 + 断言清单，交给人工审查。

#### Step 1: 提取操作序列

分析录制代码，提取关键操作：
- **导航**：`page.goto(...)`
- **点击**：`.click()` 按钮/链接/菜单项
- **填写**：`.fill(...)` 输入框/搜索框
- **选择**：下拉框选项选择
- **提交**：表单提交按钮点击
- **等待**：`wait_for(...)` / `wait_for_load_state(...)`

示例提取：
```python
# 录制代码
page.goto("http://example.com/rules")
page.get_by_role("button", name="新增").click()
page.get_by_placeholder("规则名称").fill("测试规则")
page.get_by_role("button", name="保存").click()
# 提取结果：导航 → 点击新增 → 填写名称 → 保存
```

#### Step 2: 推断操作类型与验证点

根据操作序列推断操作类型（参考 stage3 覆盖模型）：

| 操作序列特征 | 推断操作类型 | 必验项 |
|---|---|---|
| 点击"新增" → 填写 → 保存 | **创建** | 提交成功提示（UI）+ 列表可查（UI）+ DB 落库（DB） |
| 输入搜索条件 → 点击查询 | **读取/查询** | 条件命中（UI）+ 结果数量（UI） |
| 点击"编辑" → 修改 → 保存 | **更新** | 修改后回显（UI）+ DB 字段变更（DB） |
| 点击"删除" → 确认 | **删除** | 列表消失（UI）+ DB 软删标记（DB） |
| 点击"启用/停用" | **状态流转** | 状态字段变更（UI+DB）+ 非法流转拦截（UI） |

#### Step 3: 生成断言代码建议

根据推断的验证点，生成 Playwright 断言代码：

```python
# 创建操作断言示例
# 验证点 1：提交成功提示（UI）
success_msg = page.locator('.el-message:has-text("保存成功")')
success_msg.wait_for(state="visible", timeout=5000)

# 验证点 2：列表可查（UI）
page.get_by_placeholder("规则名称").fill("测试规则")
page.get_by_role("button", name="查询").click()
result_row = page.locator('.el-table__body tr').filter(has_text="测试规则")
result_row.wait_for(state="visible", timeout=5000)

# 验证点 3：DB 落库（DB，需项目封装 db_assert_channel）
# db.assert_row_exists("rule_config", {"name": "测试规则"})
```

**断言生成规则**：
- 优先生成 UI 断言（用户可见的反馈）
- DB 断言生成注释占位符（需项目封装 db_assert_channel）
- 每个断言加注释说明验证点
- 遵循 profile 项目约定的断言风格

#### Step 4: 生成断言清单（markdown + json）

**断言清单（record_assertions.md）**：
```markdown
# <feature> 自动断言清单（待人工审查）

> ⚠️ 依据声明：以下断言由操作类型**推断**生成，未经三路依据（KB > DOM 反推 >
> 存量查重）核实，仅为建议级。正式用例的依据化断言请走 `/tw:record-feature`
> 阶段 2；若将其直接转正，须先人工逐条核实依据。

## 操作序列推断
- 导航 → 点击新增 → 填写名称 → 保存
- 推断操作类型：创建

## 断言清单
| # | 验证点 | 路由 | 断言方式 | 数据来源 | 状态 |
|---|--------|------|----------|----------|------|
| A1 | 提交成功提示 | UI | 等待 .el-message 可见 | UI 文本 | ⚠️ 待审查 |
| A2 | 列表可查 | UI | 断言结果表格包含新记录 | UI 文本 | ⚠️ 待审查 |
| A3 | DB 落库 | DB | 断言 rule_config 表存在记录 | DB | ⚠️ 待审查 |

## 人工审查要点
- [ ] 覆盖是否完整？是否需要补充边界/负面断言？
- [ ] 路由是否合理？DB 断言是否需要？
- [ ] 断言方式是否稳定？是否需要调整 locator？
```

**断言清单（JSON，机器读）**：
```json
{
  "feature": "<feature>",
  "source": "record_auto_generated",
  "assertions": [
    { "id": "A1", "point": "提交成功提示", "route": "UI",
      "impl": "等待 .el-message:has-text('保存成功') 可见", "status": "pending_review" },
    { "id": "A2", "point": "列表可查", "route": "UI",
      "impl": "断言结果表格包含新记录", "status": "pending_review" }
  ]
}
```

#### Step 5: 插入断言代码到录制文件

将生成的断言代码插入到录制文件的对应位置：
- 在关键操作后插入断言（如保存后插入成功提示断言）
- 每个断言加注释 `# Auto-generated assertion: <验证点>`
- 保留原有操作代码不变

#### Step 6: 输出断言生成报告

```
🔍 自动断言生成完成
━━━━━━━━━━━━━━━━━━━━━━━━━━
推断操作类型：创建
生成断言：3 条（2 UI + 1 DB）

产出文件：
  - <output_path>/record_assertions.md（断言清单，待人工审查）
  - <output_path>/record_assertions.json（机器读）
  - 断言代码已插入 <output_name>.py

⚠️ 请人工审查断言清单，确认覆盖完整、路由合理、断言稳定
⚠️ 以上断言为推断级建议（未经三路依据核实）——正式用例请走
   /tw:record-feature 阶段 2（依据收集：KB > DOM 反推 > 存量查重）
━━━━━━━━━━━━━━━━━━━━━━━━━━
```

## 输出汇总

录制完成后输出：
```
✅ 录制完成
━━━━━━━━━━━━━━━━━━━━━━━━━━
生成文件：
  - <output_path>/<output_name>.py
  [- <output_path>/<output_name>_page.py]
  [- <output_path>/storage_state.json]
  [- <output_path>/record_assertions.md]（若 --with-assertion）
  [- <output_path>/record_assertions.json]（若 --with-assertion）
━━━━━━━━━━━━━━━━━━━━━━━━━━
后续建议：
  1. 人工 review 生成代码（codegen 产物不一定最优）
  2. 调整 locator（优先用 getByRole/getByTestId，避免 XPath/CSS）
  3. 若使用 --with-assertion：审查自动生成的断言清单（推断级建议），补充边界/负面断言
  4. 想派生正式用例集 → /tw:record-feature（录制驱动工作流，本次录制可作为其阶段 1 输入）
  5. 仅想完善单条用例 → /tw:ui-test-case
```

## 常见问题

### Q1: 录制生成的代码质量差怎么办？
**A**: codegen 生成的代码是起点，不是终点。建议：
- 提取重复 locator 到 Page Object
- 用 `getByRole`/`getByTestId` 替换脆弱的 CSS 选择器
- 补充断言（`expect(...).to_be_visible()` 等）

### Q2: 录制时页面有动态内容（如弹窗、iframe）怎么办？
**A**: 
- 弹窗：录制前先处理（如关闭广告弹窗）
- iframe：codegen 不自动处理 iframe，需手动添加 `page.frame_locator("...")`
- 动态加载：操作前加 `page.wait_for_load_state("networkidle")`

### Q3: 录制的代码如何融入工作流？
**A**: 
- 阶段 2（数据构造）：录制数据准备操作，生成 `data_setup.py`，在 fixture 中调用
- 阶段 4（用例开发）：录制测试步骤，生成 Page Object + 测试用例骨架，再用 `/tw:ui-test-case` 完善

## 限制

- **不支持**：多标签页录制、iframe 内操作录制、文件上传/下载
- **不会录制、需录制后口述补**：滚动（wheel）、悬停（hover）、拖拽（drag）——
  codegen 只记 click/fill 一类动作；补齐方式见「后处理 §5 补充缺失操作」代码对照表
- **需人工调整**：复杂交互（画布操作）、动态内容处理
- **自动断言生成**（`--with-assertion`）：基于操作序列推断验证点，需人工审查覆盖完整性；DB 断言需项目已封装 db_assert_channel
