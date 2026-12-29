# Element UI (Vue) 组件交互模式手册

> **适用场景**：项目采用 Element UI（Vue 2）或 Element Plus（Vue 3）作为 UI 组件库。
> 本手册集中记录该组件库下高频出现的对话框/下拉/表格交互模式，
> 避免在 Stage 4 用例开发时重复踩坑。每条带编号（P#），在 `pitfalls.md` 中可反向引用。
>
> **判据**：换栈不复现、换项目仍复现 → 域级模式。
> 项目专属坑点记项目 profile；业务规则进 KB。

---

## §1 对话框 el-dialog

### P1 wrapper 遮挡指针事件

**现象**：点击对话框内的按钮/输入框报 `intercepts pointer events`；
定位器明明指向对话框内元素，却报元素被遮挡。

**根因**：Element UI 的 `<div class="el-dialog__wrapper">` 覆盖整个页面
（即使对话框内容可见，wrapper 本身也会拦截指针事件）。

**对策**：
- 操作对话框内元素时使用 `click(force=True)` 绕过指针拦截
- ⚠️ **禁止关闭/移除 `.el-dialog__wrapper`**——它可能就是正在填写的表单本身
- 如需点击对话框内的按钮：`dialog.locator('.el-button').click(force=True)`

```python
# 错误做法：尝试关闭 wrapper
page.locator('.el-dialog__wrapper').evaluate('el => el.remove()')  # ❌ 会丢失表单

# 正确做法：force 点击
dialog = page.locator('div.el-dialog:has-text("编辑规则")')
dialog.get_by_role('button', name='保存').click(force=True)       # ✅
```

### P2 模态框表单定位需 scoped

**现象**：表单字段定位超时，找不到元素。

**根因**：表单在模态对话框（`div.el-dialog`）中，不是页面跳转或 iframe；
若不加作用域，定位符可能命中错误的对话框（多弹窗场景）或页面背景元素。

**对策**：所有表单字段定位符一律 scoped 到对话框容器：
```python
dialog = page.locator('div.el-dialog:has-text("新增航班产品")')
name_input = dialog.get_by_placeholder('请输入名称')
status_select = dialog.get_by_role('textbox', name='状态')
```

### P3 保存确认流程

**现象**：点击"保存"后对话框不自动关闭；手动点击"取消"导致表单被丢弃。

**根因**：Element UI 对话框的"保存"按钮可能触发确认弹窗（"确定保存吗？"），
需先点确认才真正保存；"取消"会丢弃表单而非关闭对话框。

**对策**：
1. 点击"保存"后，等待确认弹窗出现
2. 点击确认弹窗的"确定"按钮
3. **禁止**用"取消"关闭对话框（表单数据会丢失）
4. 如保存按钮被遮挡，使用 `force=True`

```python
# 正确流程
dialog.get_by_role('button', name='保存').click(force=True)
confirm = page.locator('div.el-message-box:has-text("确定保存")')
confirm.get_by_role('button', name='确定').click()
page.wait_for_selector('div.el-dialog', state='hidden', timeout=5000)
```

---

## §2 下拉 el-select / el-dropdown

### 两类下拉判别表（**写取选项逻辑前必读**）

Element UI 有**两种外观相似但结构完全不同的下拉**，同一页面混用是常态
（实例：同一规则配置页，告警基准/操作节点/优先级用 `el-dropdown`，
起飞/到达/发报渠道/收报人用 `el-select`）。**两者不可共用一套取选项逻辑**——
共用必然在其中一类上失败（典型症状：`to_have_count` 超时取不到选项）。

| | `el-select`（表单选择） | `el-dropdown`（菜单按钮） |
|---|---|---|
| 触发器 | **input**（`role=textbox`，常 readonly，P5） | **button**（`role=button`，文本随状态变化，P12） |
| 弹层容器 | `.el-select-dropdown` | `[id^='dropdown-menu-']`（ID 每次渲染变，P10） |
| 选项定位 | `li.el-select-dropdown__item` | 菜单内 `li`/`a`（结构随插槽内容而定） |
| 选中后收起 | **单选**（默认）：自动收起；**多选**（容器 class 含 `is-multiple`）：**不自动收起** | **不自动收起**，需点中性区域关闭（P6） |

**判别方法**：看触发器 role——`textbox`/input → `el-select`；`button` → `el-dropdown`。
不确定就用 `/tw:dump-page` 抓 a11y 树看触发器实际 role。
PO 中**各留一个取选项方法**，不要写"通用下拉选择器"。

⚠️ **el-select 的「选中后收起」单/多选不同**：单选（默认）选完自动收起；**多选**
（容器 class 含 `is-multiple`，如 `<div class="el-select-dropdown el-popper is-multiple">`）
选完**保持展开**（设计意图就是连续勾选多个）。取选项逻辑必须带这个分支：
单选取完等 `to_have_count(0)` 确认收起；**多选取完必须主动点中性区域关闭**（P6），
不能依赖自动收起——否则 `expect(".el-select-dropdown:visible").to_have_count(0)`
会一直等到超时（实测：等 8 秒、20 次轮询全 resolved to 1 element）。
**同一页面的多个 el-select 可能单多混用**（实例：发报渠道 / 默认发送类型 / 收报人
都是 `is-multiple`），判别看容器 class，不要按"这个页面大概是单选"想当然。

### P4 role 识别

**现象**：用 `get_by_role('combobox')` 定位下拉框触发器失败，返回 None。

**根因**：Element UI 的 select 组件在某些页面渲染为 `textbox` 类型，
不是标准的 `combobox` role。

**对策**：
- 优先尝试 `get_by_role('textbox', name='标签文本')`
- 如仍失败，用 `/tw:dump-page` 抓取 a11y 树，查看实际 role
- 备选：`.el-form-item` 作用域收窄 + `get_by_placeholder` 或 `locator('.el-select').first`
- ⚠️ `get_by_label('标签文本')` **用前必须先验证 for→id 关联成立**（P14）——
  Element UI 的 label 关联常常是断的，运行期必然失败

```python
# 常见失败
page.get_by_role('combobox').first  # ❌ 可能是 None

# 正确做法
trigger = page.get_by_role('textbox', name='状态')  # ✅
trigger.click()
```

### P5 readonly 输入框 fill() 失败

**现象**：`fill()` 报 `element is not editable`。

**根因**：Element UI 的 `el-select` 组件内部 textbox 是 `readonly` 属性，
用于展示选中值，不能直接 fill。

**对策**：
1. 点击触发器展开下拉
2. 如需键入（搜索型下拉）：定位实际输入框（通过 label 过滤），
   用 `press('CapsLock') + fill('') + press('CapsLock') + fill(value)` 清空并填入
3. 从 `.el-select-dropdown__item` 中选择：
   ```python
   page.locator('.el-select-dropdown__item').filter(has_text='目标值').click()
   ```

```python
# 非搜索型：直接选
trigger = page.get_by_role('textbox', name='状态')
trigger.click()
page.locator('.el-select-dropdown__item').filter(has_text='启用').click()

# 搜索型：键入后选
search_input = trigger.locator('..').get_by_role('textbox')  # 实际输入框
search_input.press('CapsLock')
search_input.fill('')
search_input.press('CapsLock')
search_input.fill('ALA-XIY')
page.wait_for_timeout(500)  # 等待远程搜索
page.locator('.el-select-dropdown__item').filter(has_text='ALA-XIY').first.click()
```

### P6 下拉残留遮挡后续字段

**现象**：选择下拉选项后，始发港字段无法点击，报被遮挡。

**根因**：下拉菜单未自动关闭，覆盖在后续字段上。

> ⚠️ **先看这条再选对策：`Escape` 会被外层容器截获**
>
> Element UI `el-dialog` / `el-drawer` 的 `close-on-press-escape` **默认为 `true`**。
> 在下拉里按 `Escape`，若页面上有对话框，**整个对话框会被一起关掉**——症状是
> 「对话框莫名消失、后续元素全找不到」，而不是报错，排查成本极高。
>
> 因此**对策按安全性排序，默认不用 `Escape`**：
> 1. **首选：点击中性区域**（标题栏/空白处）——对 click 触发的 el-select 与
>    hover 触发的 el-dropdown 都有效
> 2. **备选：`page.mouse.move(0, 0)`**——仅对 `trigger="hover"` 的 el-dropdown
>    有效（移开鼠标即触发 mouseleave）；**对 click 型下拉无效**，会留下遮挡，
>    等于没解决 P6
> 3. **最后手段：`Escape`**——仅当确认页面上**无** `el-dialog`/`el-drawer`，
>    或其显式设了 `:close-on-press-escape="false"` 时才用

```python
# 选择状态
status_trigger.click()
page.locator('.el-select-dropdown__item').filter(has_text='启用').click()

# ✅ 首选：点击中性区域关闭下拉（对话框内操作时点标题栏，勿点遮罩）
page.locator('.el-dialog__header').click()

# ✅ 备选：hover 型 el-dropdown 才可用
# page.mouse.move(0, 0)

# ⚠️ 仅在确认无 el-dialog / 已关 close-on-press-escape 时
# page.keyboard.press('Escape')

# 再选择下一字段
next_trigger.click()
```

### P7 搜索型下拉接受短关键词

**现象**：航线字段输入完整代码 `[示例项目][O3]ALA-XIY` 无法选中，下拉无匹配结果。

**根因**：Element UI 的 filterable/remote 搜索型下拉接受**短关键词**，
不是完整显示文本。

**对策**：
- 输入短关键词（如 `ALA-XIY`），不是完整代码（如 `[示例项目][O3]ALA-XIY`）
- 输入后等待选项出现，点击第一个含关键词的可见选项
- 若选项是异步加载，加 `wait_for_timeout` 或显式等待

```python
# 错误做法：输入完整显示文本
search_input.fill('[示例项目][O3]ALA-XIY')  # ❌ 无匹配

# 正确做法：输入短关键词
search_input.fill('ALA-XIY')            # ✅
page.wait_for_timeout(500)
page.locator('.el-select-dropdown__item').filter(has_text='ALA-XIY').first.click()
```

### P10 下拉菜单 ID 动态变化

**现象**：录制的 `#dropdown-menu-9677` 回放时报元素找不到。

**根因**：Element UI 的下拉菜单 ID 每次渲染都会重新生成（如 `#dropdown-menu-9677` → `#dropdown-menu-6383`）。

**对策**：
- 使用属性前缀匹配 `[id^='dropdown-menu-']`
- 结合 `:visible` 过滤当前可见的下拉菜单

```python
# 错误做法：硬编码动态 ID
page.locator('#dropdown-menu-9677')  # ❌ ID 会变

# 正确做法：前缀匹配 + 可见性过滤
visible_dropdown = page.locator("[id^='dropdown-menu-']:visible")
visible_dropdown.get_by_text('STD/ETD', exact=True).click()
```

---

## §3 表格 el-table

### P8 操作列按钮在"更多"菜单

**现象**：操作列的【停用】【作废】按钮找不到。

**根因**：Element UI 表格的操作列按钮可能收在"更多"下拉菜单中，
不是直接显示在表格行内。

**对策**：
1. 先尝试直接定位按钮：`row.get_by_role('button', name='停用')`
2. 如不可见，点击"更多"按钮展开菜单
3. 从菜单中定位目标按钮

```python
# 直接定位
row = page.locator('.el-table__body tr').filter(has_text='目标数据')
btn = row.get_by_role('button', name='停用')
if not btn.is_visible():
    row.get_by_role('button', name='更多').click()
    btn = page.locator('.el-dropdown-menu').get_by_role('button', name='停用')
btn.click()
```

**交叉引用**：表格单元格文本截断 → 见 `pitfalls.md`「表格断言值比页面显示的少」条目。

### P11 表格行文本含动态数据

**现象**：`get_by_role('row', name='FWB 16  STD  无 删除')` 匹配失败。

**根因**：行文本包含动态数据（数量"16"可能变化、空格数量不同、其他字段可能变化），硬编码完整文本无法稳定匹配。

**对策**：用正则匹配关键字段，允许其他字段变化。

```python
# 错误做法：硬编码完整行文本
page.get_by_role('row', name='FWB 16  STD  无 删除')  # ❌ 数据变化即失败

# 正确做法：正则匹配关键字段
import re
row = page.get_by_role('row', name=re.compile(r'FWB'))  # ✅
row.get_by_role('textbox').click()
```

---

## §4 严格模式

### P9 多元素冲突

**现象**：`get_by_text('TEST004')` 报 `resolved to 3 elements`。

**根因**：页面上有多个元素包含相同文本（表格单元格、下拉选项、其他区域）。

**对策**：
- 用 scope 容器收窄：对话框/表格行/下拉菜单内定位
- 用 `.filter(has_text=...)` 进一步过滤
- 用 `.first` / `.nth(i)` 取第一个或指定索引
- 用 `:visible` 过滤可见元素（多下拉菜单同时存在于 DOM 时）

```python
# 错误做法：全局搜索
page.get_by_text('TEST004')  # ❌ resolved to 3 elements

# 正确做法：scope 收窄
dialog.get_by_text('TEST004')  # ✅ 对话框内
row.filter(has_text='TEST004').first  # ✅ 表格行内
dropdown.filter(has_text='TEST004').first  # ✅ 下拉菜单内

# 多个下拉菜单同时存在 DOM，用 :visible 过滤
visible_dropdown = page.locator("[id^='dropdown-menu-']:visible")  # ✅
visible_dropdown.get_by_text('STD', exact=True).click()

# 备选：evaluate 强制点击（绕过可见性检查）
# ⚠️ JS 纪律：evaluate 只能落在 **Page Object 方法内**，且就近注释「为什么原生 API 不够」
#    （本例：动态菜单的可见性判定误判）。测试方法体里出现 evaluate = PO 边界穿透
#    （审核清单 1.13 判阻塞，tools/check_code_boundary.py 会报 W1/B2）。
#    **禁止用 evaluate 取值后回用例层断言**——改为 PO 的 get_xxx() 返回可断言值。
def force_click_std_menu(self):
    """强制点击 STD 菜单项。Returns: None"""
    # 原生 click 被动态菜单的可见性判定拦住（P9），只能 JS 触发
    self._page.locator("[id^='dropdown-menu-']").get_by_text('STD').first.evaluate('el => el.click()')
```

### P9b 不同字段同 placeholder（P9 的变体，**不可用 `.first` 修**）

**现象**：`page.get_by_placeholder("全部")` 报 `resolved to 2 elements`。

**根因**：两个**不同字段**（如「发报渠道」与「默认发送类型」）的 placeholder
**恰好同名**。注意这与 P9 的「同文本多元素」**不是一回事**：

| | 元素关系 | 正确修法 |
|---|---|---|
| P9 | 同一字段/同一语义的多个元素 | `.first` / `.nth(i)` 可用 |
| **P9b** | **不同字段，恰好同名** | **必须按字段作用域收窄** |

**判据**：问一句「这两个元素属于不同的 `el-form-item` 吗？」是 → P9b。
分属不同页面容器（筛选区 vs 对话框 vs 不同微应用）→ P9d。

**对策**：scoped 到 `.el-form-item` 再定位。

```python
# ❌ 错误：.first 按 DOM 顺序取——顺序一变就静默选错字段，断言仍然绿
page.get_by_placeholder("全部").first.fill("SITA")

# ✅ 正确：按字段作用域收窄
page.locator(".el-form-item").filter(has_text="发报渠道") \
    .get_by_placeholder("全部").fill("SITA")
page.locator(".el-form-item").filter(has_text="默认发送类型") \
    .get_by_placeholder("全部").select_option("自动")
```

**⚠️ 禁止用 `.first` / `.nth()` 蒙混**——它不报错、不失败，只是**悄悄操作了另一个
字段**，用例仍会绿，直到某次断言对不上才暴露，且现场已丢失。

### P9c 动画期间的伪可见（`.first` 抢到正在消失的弹层）

**现象**：`.first` 取到上一个正在收起动画中的弹层，报
`element is not stable` → 随后 `element is not visible` 超时。
日志里 `locator resolved to <td class="available">` 看着完全正常，极易误判为定位符写错。

**根因**：**Playwright 的 `:visible` 判定不含动画状态**——元素在 fade-out /
transform 过渡期间仍有非空 bounding box，故 `:visible` 为真；`.first` 按 DOM
顺序取到了**旧的那个**（新的还没插入或排在后面）。

高频场景：连续操作同类弹层——日期面板（选完开始日期切结束日期）、
连续设置多行的下拉菜单。

**对策：三段式「先归零 → 再打开 → 再取」**。只做 `to_have_count(1)` 收敛**不够**——
它只保证"数量是 1"，**不保证"是新的那个"**：检查通过时可见的可能正是**上一个正在关闭
的旧弹层**（新弹层尚未渲染进 DOM），等检查完成旧弹层已关闭，取到的选项随之不可见。
实测症状：`resolved` 到正确的 `<li>`，点击时 `2 × element is not stable` →
`29 × element is not visible`，间歇性失败，`--reruns` 重跑即过而被掩盖。

```python
# ❌ 错误 1：动画期间 :visible 同时命中新旧两个，.first 抢到旧的
page.locator(".el-picker-panel:visible").first.click()

# ❌ 错误 2：只收敛到 1——通过时那个可能就是"正在关闭的旧弹层"
expect(panels).to_have_count(1); panels.first.click()

# ✅ 正确：① 先归零（确认上一个已完全收起）→ ② 打开 → ③ 再收敛到 1 并取
panels = page.locator(".el-picker-panel:visible")
expect(panels).to_have_count(0)          # ① 开新弹层前：旧的已完全收起
trigger.click()                          # ② 打开
expect(panels).to_have_count(1)          # ③ 再收敛并取
panels.first.click()
expect(panels).to_have_count(0)          # 操作完确认收起，再进下一步
```

**连续同类弹层必须做有界重试**（动画时序在慢渲染/有头模式下窗口更大）：取选项失败时
**重开触发器再取**——仅重试"取"是无效的（弹层已经关了）；重试次数写进 PO 方法并注释原因。

### P9d 跨容器同名 placeholder（P9b 的微前端变体）

**现象**：`get_by_placeholder("起飞")` 报 `resolved to 2 elements`，两个命中元素
分属**不同容器**——列表页筛选区与新增对话框表单内存在同名 placeholder 输入框。

**根因**：被测系统是 **qiankun 等微前端**架构时，主应用与微应用、列表区与弹窗区
的 DOM 共存于同一 document，微应用 DOM 被包在 `__qiankun_microapp_wrapper_for_*`
容器内——**全局定位符必然多命中**，且命中集合随微应用挂载/卸载变化。

**判别**：P9b 问"两个元素属于不同 `el-form-item` 吗"；P9d 再往上一层问
"**两个元素属于不同页面容器（筛选区 vs 对话框 vs 不同微应用）吗**"。
阶段 3-pre 抓 DOM 时先枚举 `page.frames` 与 `[id^='__qiankun_microapp_wrapper_for_']`，
识别是否微前端。

**对策**：定位符**必须 scope 到实际表单容器**（如 `.el-dialog.configure-dialog`），
对话框内的字段先收敛到 dialog 再按 P9b 收敛到 `.el-form-item`：

```python
# ❌ 错误：全局定位，微前端下必然多命中
page.get_by_placeholder("起飞").fill("CA1234")

# ✅ 正确：先 scope 到对话框容器，再按字段收窄
dialog = page.locator(".el-dialog.configure-dialog")
dialog.locator(".el-form-item").filter(has_text="起飞") \
    .get_by_placeholder("起飞").fill("CA1234")
```

**⚠️ 数据层变体：微前端同样让「一个页面写多个库」**（定位符之外的第二类后果）：
主应用与微应用各有自己的后端与数据库，前端却把它们拼进**同一个对话框**
（肉眼 / a11y 树分不出后端归属）。因此**在一个库里检索不到表 ≠ 表不存在**——
**第一假设是"库选错了"**（DB 断言三步走见 stage3_assertion.md「DB 断言纪律」）。
排查：① 枚举 `page.frames` 与 `[id^='__qiankun_microapp_wrapper_for_']` 识别微应用 →
② 按微应用名去对应库检索 → ③ 兜底反推落点：新增记录后按 `create_by` + `gmt_create`
反查 `information_schema` 全库（或比对 `SHOW TABLE STATUS.Update_time`）。

---

## §5 动态元素与状态变化

### P12 按钮文本随状态变化

**现象**：`get_by_role('button', name='未维护')` 第二次调用时找不到按钮。

**根因**：按钮文本随状态变化——初始状态显示"未维护"，配置后显示已选值（如"STD/ETD"、"4"、"8"等）。

**对策**：
- 使用正则匹配 + 回退策略
- 遍历行内按钮，用文本内容过滤（跳过"删除"等无关按钮）

```python
# 策略 1：正则匹配初始文本
import re
from playwright.sync_api import TimeoutError as PWTimeout

btn = row.get_by_role('button', name=re.compile(r'未维护')).first
try:
    btn.wait_for(timeout=3000)
except PWTimeout:
    # 策略 2：回退——遍历行内按钮，跳过"删除"
    buttons = row.locator('button')
    for i in range(buttons.count()):
        candidate = buttons.nth(i)
        if '删除' not in (candidate.text_content() or ''):
            btn = candidate
            break
btn.click()
```

### P13 日期选择器数字多处匹配

**现象**：`get_by_text('9', exact=True)` 点击到侧边栏的"9"而非日历中的"9"。

**根因**：日期数字在多处出现（侧边栏月份列表、日历面板日期单元格、其他 UI 元素）。

**⚠️ 前置判断（先查 readonly，再决定要不要碰日历）**：
`el-date-editor` 的 `<input class="el-input__inner">` **通常没有 `readonly`** →
直接 `fill("2026-09-24")` + `Enter`（注意 `value-format` 与填入格式一致）即可，
**完全不必碰日历**——也天然规避跨月/跨年翻页与弹层残留遮挡（P6）。
只有该 input 确实 `readonly` 时才走下面的点日历路径。
（`el-select` 的内部 input 是 readonly，P5 的结论**不要外推到日期组件**。）

**对策**：
- 优先 scoped 到日历弹层面板（`.el-picker-panel`），而非输入框容器
- 备选：用 `nth()` 索引指定具体元素（脆弱，DOM 顺序变化即失效）

> ⚠️ Element UI 的日期弹层是挂到 `<body>` 下的 `.el-picker-panel` / `.el-date-picker`，**不是** `.el-date-editor`（后者只是输入框容器，内部没有日历数字）。scope 到 `.el-date-editor` 找不到日期。

```python
# 错误做法：全局搜索数字
page.get_by_text('9', exact=True)  # ❌ 匹配到侧边栏

# 正确做法 1（推荐）：scoped 到日历弹层面板
date_panel = page.locator('.el-picker-panel:visible')
date_panel.get_by_role('cell', name='9').click()  # ✅ 只命中日历单元格

# 正确做法 2（备选）：nth() 索引，依赖 DOM 顺序，较脆弱
page.get_by_text('9', exact=True).nth(1).click()  # ⚠️ nth(1) 视渲染顺序而定，不保证是日历
```

---

## §6 表单 label 关联

### P14 `get_by_label` 的 for→id 关联常不成立

**现象**：按"表单字段用 `get_by_label('标签文本')`"的通用建议写定位符，
**运行期失败**（元素找不到），而页面上标签肉眼可见。

**根因**：`get_by_label` 依赖 `<label for="xxx">` 与 `id="xxx"` 的**真实关联**。
Element UI 项目的 label 常常是手写模板，`for` 指向的 `id` **在 DOM 中根本不存在**
（实例：`for="flightNo"` / `for="remark"` / `for="msgChannel"` 对应的 `id` 全部查无此值）
——label 与 input 之间无关联，`get_by_label` 无从解析。

**对策**：
1. **优先**：`.el-form-item` 作用域收窄 + `get_by_placeholder` / `get_by_role`（P9b 模式）
2. `get_by_label` 降为**需先验证的备选**：用前必须在 DOM/a11y 树里核实
   `for` 指向的 `id` 确实存在（grep 验证），并把"已验证 id 存在"写进 plan 的证据列
3. 已验证关联成立的字段才可用 `get_by_label`

```python
# ❌ 错误：不验证直接用——for="flightNo" 的 id 在 DOM 里不存在，运行期必然失败
page.get_by_label("航班号").fill("CA1234")

# ✅ 正确：作用域收窄 + placeholder（无需依赖 label 关联）
page.locator(".el-form-item").filter(has_text="航班号") \
    .get_by_placeholder("请输入航班号").fill("CA1234")
```

> ⚠️ 这条对**一切"来源: DOM `<label for=...>`"的 plan 条目**都构成假依据风险——
> 标注了来源不等于验证过关联，见 `stage3_case_dev.md` 3-pre 的可核验三元组要求。

---

## 使用建议

- **Stage 4 用例开发**：设计定位符前先通读本手册，遇 fill 失败/遮挡/role 不符先查对应节
- **Stage 5 失败排查**：对照 `debug_playbook.md` + 本手册定位根因
- **Stage 3 断言设计**：表格截断、下拉选中值、对话框状态流转等场景，参考本手册确定断言方式

**反模式**：
- ❌ 只看代码不碰页面猜定位符 → ✅ 用 `/tw:dump-page` 抓 a11y 树
- ❌ 假设 Element UI 组件 role → ✅ 先 dump-page 确认实际 role
- ❌ 用"取消"关闭对话框 → ✅ 走保存确认流程（P3）
- ❌ 输入完整显示文本到搜索框 → ✅ 输入短关键词（P7）
- ❌ 用 `Escape` 关下拉 → ✅ 点中性区域（P6）；页面有 `el-dialog` 时 Escape 会**连带关掉对话框**
- ❌ 不同字段同 placeholder 时用 `.first` → ✅ 按 `.el-form-item` 作用域收窄（P9b），`.first` 会静默选错字段
- ❌ 连续操作同类弹层时直接 `.first` → ✅ 先 `expect(...).to_have_count(1)` 收敛再取（P9c）
- ❌ 不验证 for→id 就用 `get_by_label` → ✅ 先 grep DOM 核实 id 存在（P14）；优先 `.el-form-item` scope + placeholder/role
- ❌ el-select 与 el-dropdown 共用一套取选项逻辑 → ✅ 按触发器 role 判别，PO 各留一个方法（§2 判别表）
- ❌ 微前端页面用全局定位符 → ✅ scope 到实际表单容器，3-pre 先识别 qiankun wrapper（P9d）
