# iOS Page Object 开发指南（域包 references，自 portal-ios-page v3.1 重构）

> 项目专属事实（App tab 结构、入口清单、账号）在 profile；本文件只留**栈通用模式与坑**。
>
> **风格优先级（三档，冲突时按此序）**：① **本指南硬规则不可覆盖**（定位优先级、坐标仅限
> 无名元素、滑动走基类、PO 无断言、手势 W3C 时序数值）——存量冲突时新代码按硬规则写，
> 差异记进 profile「项目现状偏差」；② profile「项目约定」只决定可变点（用例结构/命名/
> fixture/数据放置/截图策略）；③ **§0 默认风格基线兜底**（profile 缺项或 greenfield），
> 首个 feature 收尾（阶段 8）回填 profile。

## 0. 默认风格基线（profile「项目约定」缺项时的兜底）

| 维度 | 默认值 | 为什么是这个 | 什么情况改（改了就写进 profile） |
|---|---|---|---|
| 定位符 | `ACCESSIBILITY_ID` 唯一优先；XPATH 用 Cell 内相对路径；**坐标仅限无 name 元素**（取中心点） | name 是 XCUITest 最稳的绑定；坐标随滚动/分辨率全变 | 项目存量以坐标为主 → 新代码仍按本表，坐标用法记「项目现状偏差」 |
| PO 基类与滑动 | 继承项目基类，滑动只调基类封装（`swipe_screen` 等）；**不自己拼 `mobile: scroll`** | 基类已处理比率与 WebView 差异 | 项目无基类 → 建一个薄基类，别在 PO 里各写一遍 |
| 方法职责 | 只操作不断言；返回可断言值或页面特征 | 断言在测试层/断言工具类，报告才看得到 | 项目用断言工具类 → 用例层调它，PO 仍不断言 |
| 等待 | 显式等待页面特征（提交后**双验证**：先主页特征、失败再列表页特征）；禁 `sleep`（手势时序除非，数值见 §5） | 等状态才稳定，固定时长是猜 | 项目已有统一 wait 封装 → 沿用 |
| fixture | `<页面名>_page`（英文 snake_case），注册在 `<test_root>/conftest.py`；登录态复用放 session 级 | 登录耗时长，复用才跑得动 | 项目用 function 级登录 → 沿用（慢但不脏） |
| 用例结构 | `class Test<功能>` + `@allure.title("模块--功能")` + parametrize；数据 `XXX_DATA` 放文件顶部 | 报告可读、失败能定位到组 | 项目有数据层 → 从数据层取 |
| 命名 | 文件 `test_<模块>_<功能>.py`；PO `<页面>_page.py` / 类 `<页面>Page`；方法英文 snake_case，中文只进 allure.title | 跨平台/CI 稳 | 存量中文文件名 → 沿用（一致性优先） |
| 目录 | `<page_objects>/<模块>/<页面>_page.py` + `<test_root>/<模块>/test_*.py` | "改一处 UI 影响哪些用例"可查 | 项目按页面/迭代分目录 → 沿用 |
| 截图 | 失败现场由 conftest 钩子统一截 | 统一钩子不重复、不漏 | 项目要求每步截图 → 沿用并写进 profile |

## 1. 开发前强制动作
1. 阶段 1 的 DOM 分析已完成（页面源 XML → 结构图/定位草案/滑动方案）
2. 定位工具探索实际元素（name 值**复制粘贴**，不手打——空格差异是高频坑）
3. 确认滑动方案用基类封装方法，不自己拼 API

## 2. 定位优先级
```
1. ACCESSIBILITY_ID        (AppiumBy.ACCESSIBILITY_ID, "登录")
2. XPATH 结构关系          "//XCUIElementTypeButton[@name='提交']"；Cell 内用 .// 相对路径
3. IOS_PREDICATE 模糊      "type == 'XCUIElementTypeStaticText' AND name BEGINSWITH '航'"
4. 坐标（最后手段）         取元素**中心点**：x + width//2, y + height//2
```

### 特殊元素经验
- **无名按钮（如三个点菜单）**：坐标取中心；目标超出可视区先 scroll 再点
- **英文名按钮**：实际 name 可能与界面文案不同（如 "add monitoring"），以工具探测为准
- **WebView 内元素**：切上下文 `switch_to.context('WEBVIEW_1')` 或坐标
- **位置属性**：`get_attribute('y')` 返回 None（XCUITest 不支持）→ 用 `element.rect['y']`

## 3. 滚动/滑动 API 对照（踩过坑的）
| API | 判定 |
|---|---|
| 基类 swipe_screen()（比率） | ✅ 推荐 |
| driver.swipe(x1,y1,x2,y2,ms) | ✅ 可用 |
| swipe_from_element(locator,dx,dy) | ✅ 可用 |
| mobile: scroll {direction[, element]} | ⚠️ WebView 中行为不可预测 |
| mobile: swipe {direction} | ⚠️ 可用不推荐 |
| mobile: swipe {startX...} | ❌ BadParametersError（只接受 direction） |
| scrollIntoView() | ❌ WebView NotImplementedError |

**坐标去重陷阱**：滑动后所有元素坐标变化 → 坐标去重防重复点击必失效；
改用 DOM 稳定节点（Cell 索引/标题文本）。

## 4. 多屏表单填写模式（N 个检查项边滑边点）
```
cells = find_elements(CLASS_NAME, "XCUIElementTypeCell")
for idx, cell:
    不可见 → swipe_screen() + 重新 find_elements[idx]（防 stale）
    Cell 内 .//XCUIElementTypeButton[@name='符合'] 点击
    标题取 StaticText name 用于日志
```
要点：Cell 索引定位（DOM 稳定）/ Cell 内相对 XPATH / 滑动后重取引用 / 无需坐标去重。

## 5. 弹窗与登录特殊处理
- **调试类弹窗（Memory Leak 等）**：绘制手势/关键操作**前**循环关闭
- **手势密码 W3C 时序**：pointer_down 后 pause(1.0)；点间 pause(0.5)；release 前 pause(0.5)；
  perform 后等 2s（数值不可调，见 pitfalls）
- **键盘**：禁 hide_keyboard()（触发页面重排）→ driver.back() 或点空白；
  键盘遮挡先 swipe 到可见再输入

## 6. 业务导航模式
- 提交后双验证：先等主页特征，失败再等列表页特征（首次/非首次分支）
- 列表页→填写页：有历史数据时先点创建按钮（name 以探测为准）
- 下拉不打开：多为旧数据/残留 → 造**新**数据 + 等同步或重启 App

## 7. 审查清单
定位 ACCESSIBILITY 优先 / 名称无空格差 / 继承基类 / 每步截图 / 登录后环境切换 /
创建按钮处理 / 提交后双验证 / 特殊逻辑（签名/不满意原因等）/ 断言走工具类 /
Page Object 无断言
