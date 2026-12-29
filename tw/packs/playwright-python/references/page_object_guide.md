# Playwright Page Object 开发指南（域包参考）

> **风格优先级（三档，冲突时按此序，不许倒挂）**
>
> ① **L0 协议 + 本指南「硬规则」不可覆盖**：PO 边界（§4）、断言不得假绿
> （`tw/protocols/assertion-protocol.md` §8）、禁 `time.sleep` / `page.wait_for_timeout`（§3）、
> docstring 与英文方法名（§1）。存量项目现状与硬规则冲突时，**新代码按硬规则写，
> 把差异记进 profile「项目现状偏差」**（例：项目基类公开 `self.page` → 新 PO 仍写
> `self._page`，现状记进 profile，不要求全项目重构）。
> ② **profile「项目约定」只决定可变点**：定位符风格 A/B、`get_xxx()` vs `assert_xxx()`、
> fixture 命名与 scope、数据放置、目录与文件命名、allure.title 语言。
> ③ **§0 默认风格基线兜底**：profile 缺项或整节为空（新项目 greenfield）时按 §0 写，
> 并在首个 feature 收尾（阶段 8）把实际采用值回填 profile。
>
> 同一项目内**不混用风格**。要改默认值 → **先写进 profile 再改代码**，别反过来
> （先改代码会让下一次 project-scan 把两种写法都数成"主流"，从此没有真相源）。

## 0. 默认风格基线（profile「项目约定」缺项时的兜底）

profile 没写就是没写，**不要现场发挥**——按下表默认值写，并在阶段产出物里标注「默认」，
首个 feature 收尾由阶段 8 回填 profile。每行都可被 profile 覆盖（②档），但覆盖要写下来。

| 维度 | 默认值 | 为什么是这个 | 什么情况改（改了就写进 profile） |
|---|---|---|---|
| 定位符风格 | **风格 A**：Locator 对象作**实例属性**（`__init__` 里 `self.submit_btn = page.get_by_role("button", name="提交运单")`）。**不能写成类属性**——类体在 `page` 创建前求值会 `NameError`，即使项目有模块级全局 page 也会跨用例共享 | 风格 B（字符串表达式）依赖项目自带解析器；新项目没有，硬造等于自研小框架 | 项目已有字符串表达式基类/解析器 → 沿用 B（字符串可作类属性），两种不混用 |
| PO 基类与页面句柄 | 继承项目 `BasePage`（位置看 `profile.paths.page_objects`）；句柄存 **`self._page`** | 公开 `self.page` 等于给用例层开后门，§4 的边界形同虚设 | 存量基类已公开 `self.page` → 继承即可，现状记 profile，**别在新 PO 里再开一个** |
| 方法职责 | **只操作不断言**，返回可断言值（`get_xxx()`） | 断言留在测试层才管得到 assertion-protocol 的三维分类；封进 PO 的断言在报告里看不见 | 项目已用 `assert_xxx()` 业务方法 → 沿用，两种风格不混用 |
| 断言写法 | 测试层 `assert expected in po.get_xxx(), f"期望含 {expected}，实际 {实际值}"` | 失败信息必须含实际值，否则阶段 5 归因只能猜 | 项目有自定义断言 helper → 沿用 |
| fixture 约定 | `<页面名>_page`（snake_case），注册在 `<test_root>/conftest.py`，默认 function scope | 与 env-setup E4 生成的 conftest 骨架一致；function 级隔离最稳 | 项目用 class/session 级复用登录态 → 沿用并注明 |
| 用例结构 | `class Test<功能>` + `@allure.title("模块--功能")` + `@pytest.mark.parametrize`；数据 `XXX_DATA` 放文件顶部 | parametrize 让"一条用例多组数据"在报告里分行，失败能定位到组 | 项目有数据层（`profile.data_layer`）→ 数据从数据层取，不放文件顶部 |
| 命名规范 | 测试文件 `test_<模块>_<功能>.py`；PO 文件 `<页面>_page.py` / 类 `<页面>Page`；方法英文 snake_case，中文业务名只进 `allure.title` | 英文文件名在 Windows/Linux 混跑与 CI 上稳；中文业务名保留在报告层不丢可读性 | 项目存量用例是中文文件名 → **沿用中文**（一致性优先），记进 profile |
| 目录结构 | `<page_objects>/<模块>/<页面>_page.py` + `<test_root>/<模块>/test_*.py`，模块名与被测系统菜单对齐 | 按模块分目录，"改一处 UI 影响哪些用例"才可查 | 项目按页面/按迭代分目录 → 沿用 |
| 等待 | 显式 `locator.wait_for(state="visible", timeout=...)`；超时取断言的 `timeout_ms` | `time.sleep` / `wait_for_timeout` 都是猜时长（§3 禁止） | 有已记录坑点（如 iframe 数据刷新）→ 写注释 + 引坑点编号 |

## 1. Page Object 基本结构

```python
from <项目基类模块> import BasePage   # 基类位置看 profile.paths

class XxxPage(BasePage):
    def __init__(self, page):
        super().__init__(page)
        self._page = page          # 页面句柄私有持有（见下方硬规则）
        # ---- 定位符：实例属性集中绑定（不散落在方法里）----
        # 风格 A（缺省，§0）：Locator 对象绑在实例上
        self.menu = page.get_by_text("菜单名")
        # 风格 B（项目自带字符串解析器时）：存字符串表达式，运行时解析
        # self.menu = 'get_by_text("菜单名")'
        # 具体用哪种 → profile 项目约定；缺项 → §0 默认（风格 A）
        # ⚠️ 风格 A 的 Locator **不能写成类属性**：类体在 page 创建前求值 → NameError；
        #    即使项目有模块级全局 page，也会跨用例共享（隔离性丢失）。只有风格 B 的字符串可放类属性。

    def goto_xxx(self):
        """进入页面。Returns: None"""
        ...

    def search_xxx(self, keyword=""):
        """查询。Args: keyword 查询词。Returns: 结果文本（供测试断言）"""
        ...
```

**硬规则**（所有风格通用；文头 **①档——profile「项目约定」不可覆盖**，现状冲突时新代码
按硬规则写、把差异记进 profile「项目现状偏差」）：
- 方法默认**只操作、不断言**（断言在测试层）；返回测试可断言的数据。
  项目现状若用 `assert_xxx()` 业务方法封装断言（见 `tw/protocols/assertion-protocol.md` §8.1）
  → 按 profile「项目约定」沿用（缺项 → §0 默认：只操作不断言），**两种风格不混用**；
  但无论哪种，定位与取值都必须封在 PO 内（§4）
- 每个方法有 docstring（Args/Returns）
- 方法名英文 snake_case；中文业务名用于 allure.title
- 定位符全部**实例属性**集中（`__init__` 绑定），不在方法里散落；**不能写成类属性**
  （Locator 绑定具体 Page 实例，类体求值时 page 还不存在）
- **页面句柄私有持有**：新写 PO 用 `self._page = page`，**不要再新写 `self.page = page`**——
  公开属性等于给用例层开后门（`po.page.locator(...)` 一路畅通，§4 的边界就形同虚设）。
  **存量基类已公开 `self.page` 的项目不强制重构**（实测某项目约 3700 处 `self.page` 调用，
  改不动也不该在这里改）——把现状记进 profile「**项目现状偏差**」（不是「项目约定」：
  它不是要被新代码沿用的风格，见文头 ①档），实际穿透由 §4 的测试层禁令拦
- **内联 JS（`evaluate`）只允许出现在 PO 方法内**，且就近注释「为什么原生 API 不够」；
  **禁止把 JS 当作取值/断言通道**（`evaluate` 里 `querySelectorAll` 取值再回用例层断言
  = 绕过 Playwright 的等待与可见性语义，是假绿来源）。JS 是最后手段，不是省一个 PO 方法的捷径

## 2. 定位符优先级

```
get_by_test_id("waybill.list.submit")     首选：项目有稳定且唯一的测试钩子（4-source 已核实）
get_by_role("button", name="查询")         次选：语义稳定
get_by_text("查询", exact=True)            文本稳定时用 exact 防误匹配
get_by_placeholder / .el-form-item scope   表单元素（首选组合）
get_by_label                               表单元素，⚠️ 用前必须验证 <label for> → id
                                           关联真实成立（Element UI 常断链，运行期才暴露；
                                           见 element_ui_patterns.md §6 P14）
locator(".el-table__body")                 无语义选择器时的 CSS
动态 id（:id="xxx_123"）                   禁用：每次构建都变
```

- 多匹配时用 `.first` / `.last` / `.filter(has_text=...)` 收窄
- iframe 内元素：`locator("iframe").content_frame.<内层定位>`（多 iframe 时精确指定 iframe）
- 字符串表达式风格下，引号嵌套要特别注意（表达式会被运行时解析）
- 钩子非唯一（`v-for` 或多处复用）→ 先 `.filter` / `.nth` / `.first` 收窄，**不得裸用** `get_by_test_id`
- `profile.frontend.test_id_attr` 不是 `data-testid` → 项目 conftest 必须调用
  `playwright.selectors.set_test_id_attribute("<attr>")`

## 3. 等待策略

```python
# 首选：显式等待状态
locator.wait_for(state="visible", timeout=10000)

# 导航后等加载态
page.wait_for_load_state("load")   # 或 "networkidle"（慎用，长连接页面会卡）

# 禁止：无依据的 time.sleep 与 page.wait_for_timeout（两者同罪——都是"猜一个时长"）；
# 例外仅限已记录的坑点场景（如 iframe 数据刷新，写注释+引坑点编号）
```

## 4. 测试用例层模式

```python
import allure, pytest

XXX_DATA = [("描述", "输入", "期望"), ...]      # 数据在文件顶部（或按 profile 数据层约定）

class TestXxx:
    @allure.title("模块--功能描述")
    @pytest.mark.parametrize("desc, input_val, expected", XXX_DATA)
    def test_xxx(self, xxx_page, desc, input_val, expected):
        xxx_page.goto_xxx()
        result = xxx_page.search_xxx(input_val)
        assert expected in result, f"期望包含 {expected}，实际 {result}"
```

**硬规则**：
- 用例相互独立，无先后依赖
- **测试方法体内不得出现页面句柄与页面 API**——必须经 Page Object 方法。
  机械判据：`test_*` 方法体内不出现 `page` / `po.page` / `.locator(` / `.get_by_*(` /
  `.evaluate(` / `.wait_for_timeout(` / `.click(` / `.fill(` / `.all_inner_texts(` 等
  Playwright 原生调用（完整清单见 `tools/check_code_boundary.py` 的 `BANNED_CALLS`）
- **拆成两步也不行**：把定位取值提到 `assert` 之前，与裸写 locator 断言同罪
  （见 `tw/protocols/assertion-protocol.md` §8.3）
- 需要页面数据做断言 → PO 提供 `get_xxx()` 返回可断言值（或 PO 的 `assert_xxx()` 业务方法）
- fixture 名与 conftest 注册一致；新 PO 按 profile fixture 约定注册
  （缺项 → §0 默认：`<页面名>_page`，注册在 `<test_root>/conftest.py`）
- 断言信息含实际值与期望值

```python
# ❌ 用例层自己定位取值，再把 assert 拆成两步
options = po.page.locator(".el-select-dropdown__item:visible").all_inner_texts()
assert "已安检" in options

# ✅ 取值封在 PO，用例层只断言返回值
assert "已安检" in security_check_page.get_status_options()

# ❌ 用例层内联 JS 操作页面
po.page.evaluate("() => document.querySelectorAll('.el-select')[0].click()")

# ✅ JS 落在 PO 方法内 + 就近注释「为什么原生 API 不够」
def force_open_status_select(self):
    """强制展开安检状态下拉。Returns: None"""
    # 遮挡层截获原生 click（element_ui_patterns P1），只能 JS 触发
    self._page.locator(".el-select").first.evaluate("el => el.click()")
```

**机械校验（写完代码就跑，别靠自觉）**：
```bash
python -I <plugin>/tw/packs/playwright-python/tools/check_code_boundary.py \
    --files <本次新增/修改的测试文件与 PO 文件>
```
退出码非 0 → 边界被穿透（error = B1/B2：测试层出现页面句柄或页面 API），修完再进下一阶段
（8 阶段：阶段 5；录制工作流：阶段 4）。
warning（W1 PO 内 JS 缺就近注释 / W2 PO 暴露 page / W3 文件解析失败致**未校验**）不阻断，
但要逐条交代：补注释、或把"继承自存量基类"的现状记进 profile「**项目现状偏差**」；
W3 要分清是"项目用 Python 3.12+ 语法而校验器解释器更旧"（工具侧限制，写明即可）
还是真语法错误（修掉——阶段 5 pytest 也会拦，别留到那时）。
确有原生 API 做不到的场景（如虚拟滚动容器）→ 在违规行或其上一行写
`# tw-boundary-exempt: <原因>`，并在阶段产出物（`stage4_files.md` / `stage3_files.md`）
里留痕；**豁免不是静默放过**，审核报告要能看到它。

## 5. 审查检查清单（stage 4 审查门用）

- [ ] 定位符风格与 profile 约定一致（profile 缺项 → 与 §0 默认基线一致）？
- [ ] 定位符集中为**实例属性**（`__init__` 绑定）、无动态 id？
- [ ] 方法只操作不断言、有 docstring、返回可断言值？
- [ ] **测试方法体内无页面句柄与页面 API**（`page` / `po.page` / `.locator(` / `.get_by_*(` /
      `.evaluate(` / `.wait_for_timeout(`）？——跑 `tools/check_code_boundary.py --files <文件>`
      取机械证据，别只靠眼睛扫
- [ ] **新增 PO 未对外暴露 page**（`self._page`，不是 `self.page`；继承存量基类的不算）？
- [ ] **`evaluate` 只出现在 PO 内、就近注明「为什么原生 API 不够」**，且没有"JS 取值 →
      用例层断言"的写法？
- [ ] 显式等待到位、无裸 sleep（`time.sleep` 与 `page.wait_for_timeout` 同罪）？
- [ ] parametrize 数据在顶部、用例独立？
- [ ] allure.title 有业务语义？
- [ ] 新 PO 已按约定注册 fixture？
- [ ] 文件命名符合 profile 命名规范（缺项 → §0 默认：英文 snake_case，中文业务名进 allure.title）？
- [ ] profile 标了 `greenfield: true` 且「项目约定」为空 → 本次实际采用的 5 维风格
      （定位符/用例结构/命名/fixture/断言）已写进 `stage4_plan.md` 并标注「默认（§0）」，
      交由阶段 8 回填 profile？
