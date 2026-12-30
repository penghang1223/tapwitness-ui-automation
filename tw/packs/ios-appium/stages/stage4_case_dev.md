# 阶段 4：用例开发（iOS Appium 域）【强制审查门，4a→4b】

> 通用阶段注册表 tw/protocols/stage-registry.md §6.3。按 dump-artifact-protocol.md 保留现场，明确记录定位依据。

## 目标
把 stage3 断言清单落成 Page Object + 测试代码。先大纲审查，后写码。

## 前置输入
- stage3_assertions.md/.json（**强制磁盘重读**；不一致以 json 为准）
- `profile`「项目约定」（目录/命名/fixture/数据入口。**缺项或 greenfield** → 按
  `references/page_object_guide.md` **§0 默认风格基线**，plan 里标「默认（§0）」；
  硬规则不可被约定覆盖，存量冲突记 profile「项目现状偏差」，新代码不沿用）
- references/page_object_guide.md（**文头三档优先级 + §0 默认风格基线**；定位/滑动/弹窗等 iOS 模式）
- tools/live_check.md（页面结构未知 / 定位符没把握时的**实时验证**通道，见 4-pre）

## 步骤
先核对既有实现和定位证据，再按批准的计划提交代码。

## 4-pre. 页面结构未知时的实时验证（可选，定位反复失败时强制）

KB 无该页 DOM / 定位符没把握 / 上一轮定位反复失败 → 先按 `tools/live_check.md` **附着到
已打开的 App** 逐个验证：用户手动导航到位，每个定位符**先数命中（==1 才操作）**，
操作后截图 + 回报页面变化。把验证过的定位符与操作序列写进 4a 的「关键实现决策」。

- **不得把未验证的定位符写成"已验证"**——4a 的依据要求可核验（位置/验证了什么/易失效项），
  自证式"我看过页面"不算证据
- 验证结论只作为 4a 的输入；**不写工作流产出、不生成正式代码**（那仍是 4b）
- 交互式从 App 中间页面开始时，**正式用例必须补全登录/导航**（否则换个起点就挂）

## 4a 用例大纲（stage4_plan.md）→ 暂停审查

大纲必含：
1. 测试文件清单（test/ + page_objects/）
2. 每 Case：Allure 装饰器栈（5 行，顺序固定）+ 步骤摘要 + 断言路由（逐条对 stage3 id）+ 数据依赖
3. Page Object 方法清单
4. **期望数据 JSON**（主从表字段 + 关联键映射完整）
5. 关键实现决策（定位符为何选 ACCESSIBILITY_ID/XPATH；等待策略；是否 parametrize）

审查门话术：请用户重点核 期望数据 JSON 字段完整性 / 主从关联键 / 断言逐条覆盖；
"OK"才进 4b；"改好了"→ 重读对比再等确认。**禁止自动进 4b。**

## 4b 代码实现 → stage4_files.md

### 用例层硬规范
- **Allure 装饰器栈（强制 5 行，顺序不可换）**：
  feature → story → title → description → severity
  （severity：BLOCKER 登录级 / CRITICAL 核心 / NORMAL 重要 / MINOR / TRIVIAL）
- 数据加载用项目 fixture（如 flight_data），**禁手写配置文件路径**
- 多数据场景 `@pytest.mark.parametrize`，禁复制粘贴测试方法
- 等待：智能等待工具（SmartWait/wait_element_*），**禁 time.sleep**
  （预设：PAGE_LOAD=30 / BUTTON_CLICKABLE=10 / ELEMENT_VISIBLE=10 / AJAX_SETTLE=15 / TOAST_DISPLAY=10）
- 断言走项目断言工具类，每条标 `# [路由: UI|DB|API]`
- 失败截图：conftest 钩子自动 attach，**不在 except 手写**
- 步骤用 `with allure.step("动词开头中文短语")`

### Page Object 层
- 方法只操作不断言；继承基类；定位符集中为实例属性（`__init__` 绑定，不能写成类属性）
- 细则见 references/page_object_guide.md

### PR 清单（stage4_files.md 自查）
文件位置/导入从项目根/Allure 5 行/fixture 加载/parametrize/无 sleep/
断言标路由/业务号在自动化范围（范围值读 profile）/teardown 幂等 try-except/可独立运行

## 常见反模式（回写积累）
- ❌ 手写配置路径 → ✅ fixture
- ❌ time.sleep(5) → ✅ SmartWait.for_button_clickable
- ❌ 裸 assert 查 UI → ✅ 断言工具类
- ❌ except 手动 attach 截图 → ✅ 钩子
- ❌ 复制 5 条相似测试 → ✅ parametrize
- ❌ Allure 缺行 → ✅ 5 行齐全

## 产出要求
stage4_plan.md（4a）+ 代码 + stage4_files.md（4b，含 PR 清单结果）。
state 更新时记录 plan_hash 与 review_acknowledged_at（审查留痕）。

## 审查门判据
4a 核对每一步与断言的落点，确认计划后再开发。

## Exit Gate 输入
- 产出物：stage4_plan.md + stage4_files.md
- 反模式回写检查：无新增也要显式标注
