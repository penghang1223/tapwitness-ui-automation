# Test Style Protocol（测试代码规范扫描协议 v1.0）

> 唯一真相源：`/tw:ui-test-lint` 与 `tw/tools/check_test_style.py` 的规则码、判级、
> 修复分级都以此文件为准。脚本不改代码，只输出确定性证据；修复由命令按 A/B/C 分级执行。
>
> **与 PO 边界工具的关系**：本协议**不覆盖** C 类"测试层穿透 PO"（B1/B2），那由域包
> `auxiliary.code-boundary` 的工具判 error。命令先跑边界工具，再跑本协议的 style 脚本；
> 两套规则不搬家、不互相 import、不重复实现。
>
> **不接第三方 lint**：ruff / flake8 / black / isort 不在本协议范围（项目的通用 Python
> 风格交给项目自己的工具链）。

## 1. 适用范围

- 测试层：`conftest.py`、`test_*.py`、`*_test.py`，以及 `profile.paths.test_root` 下的 `.py`
- PO 层：`profile.paths.page_objects` 下的 `.py`，或文件名 `*_page.py`，或含 `*Page` 类
- 数据/工具层的普通模块不参与（除非被分类为测试/PO）

## 2. 规则码

级别：**E** = error，**W** = warning，**I** = info（info 永不导致失败）。
修复级：**A** = 行为等价自动改 + 重跑；**B** = 逐条 diff 确认；**C** = 只报告；**N** = 工具无法修。

### 2.1 断言类

| 码 | 规则 | 级别 | 修复 | 判据 |
|---|---|---|---|---|
| S001 | 测试方法无任何断言（假绿） | E（条件） | C | 函数体内无 `assert`、无配置的断言方法（前缀/白名单）、无 `pytest.raises/warns`。`profile` 断言风格未知时降 I 并提示补约定 |
| S002 | 测试层 `assert` 无失败信息 | E | B | `ast.Assert.msg is None` 或空字符串常量 |
| S003 | PO 方法体内 `assert` / `expect` / `assert_*` | E（条件） | B | 裸 `assert`、`expect(...)` 恒 E；`assert_*` 调用在 profile 明确「PO 只操作不断言」时 E，未知时 I |

### 2.2 等待类

| 码 | 规则 | 级别 | 修复 | 判据 |
|---|---|---|---|---|
| S010 | `time.sleep(...)`（含别名导入） | E | B | `time.sleep` / `from time import sleep [as x]` / `import time as t` |
| S011 | `page.wait_for_timeout(...)` | E | B | 任意 `.wait_for_timeout(`（测试层 + PO 层） |
| S020 | 即时查询 API 带 `timeout=` | E | B | `is_visible/is_hidden/is_enabled/is_checked/is_disabled` 调用含 `timeout=` 关键字 |
| S021 | `count()` 当轮询等待 | E | B | `while` 条件中出现 `.count()` 调用 |
| S022 | 负向 `count()==0` 无显式等待 | W | B | `assert ...count() == 0` 且函数内此前无 `wait_for` / `expect` |

### 2.3 PO 结构 / 文档

| 码 | 规则 | 级别 | 修复 | 判据 |
|---|---|---|---|---|
| S030 | PO 公开方法缺 docstring | W | A | 非 `_` 开头、非 `__init__` 的方法无 docstring |
| S031 | docstring 有参数但缺 Args/参数 | I | A | 方法有参数（去 self/cls）且 docstring 无 `Args`/`参数` |
| S032 | 有返回值但缺 Returns/返回 | I | A | 存在带值 `return` 且 docstring 无 `Returns`/`返回` |
| S040 | Locator 绑定为类属性 | E | B | 类体直接赋值且值为 locator 调用链（字符串表达式不报） |
| S041 | PO 方法体内定位符字面量 | E（基类 W） | B | 非 `__init__` 方法内 `.locator/.get_by_*` 且参数含字符串常量；变量/常量参数不报 |
| S042 | PO 方法体内 `self.x = locator(...)` | E（基类 W） | B | 非 `__init__` 方法内对 `self.attr` 赋 locator 调用 |
| S050 | PO 返回 Locator/元素对象 | W | B | `return` 值为 locator 链、`self.attr`（该 attr 在 `__init__` 绑定 locator），或返回注解含 `Locator/WebElement/MobileElement` |

### 2.4 命名 / 目录 / fixture

| 码 | 规则 | 级别 | 修复 | 判据 |
|---|---|---|---|---|
| S060 | 测试文件命名不符 | W（约定明确）/ I | C | 文件在 `test_root` 下但不是 `test_*.py`/`*_test.py`/`conftest.py` |
| S061 | PO 文件/类命名不符 | W（约定明确）/ I | C | 含 `*Page` 类的文件不是 `*_page.py`；`base_*` 跳过 |
| S062 | 测试类名不是 `Test*` | I | C | 含 `test_*` 方法的类名不以 `Test` 开头 |
| S063 | 方法名含中文 | I | C | 方法名含 CJK；profile 约定中文命名时跳过 |
| S064 | 文件不在 profile 目录 | I | C | profile 给出 `paths.test_root/page_objects` 且文件在两者之外（conftest 除外） |
| S070 | `*_page` fixture 未注册 | W | B | 测试参数匹配 fixture 模式，且同文件/祖先 conftest 无定义（pytest 内置 fixture 除外） |
| S071 | PO 无对应 fixture | I | B | 扫到 `xxx_page.py` 且 conftest 存在，但无 `xxx_page` fixture |
| S072 | 未找到 conftest，fixture 规则跳过 | I | N | 扫描范围内无 conftest 文件 |

### 2.5 卫生 / allure / parametrize

| 码 | 规则 | 级别 | 修复 | 判据 |
|---|---|---|---|---|
| S080 | 未使用 import | I | A | 仅 `--files` 模式；跳过 `__init__.py`、`import *`、`__all__`、`# noqa`、豁免标记 |
| S090 | 单用例断言数过多 | I | C | `assert` + 断言方法调用总数 > `--max-asserts`（默认 3） |
| S091 | 测试缺 `@allure.title` | W | B | 文件 import 了 allure 且测试方法无 `allure.title` 装饰器 |
| S092 | title 语言与约定不符 | I | B | profile 明确中文/英文时检查 |
| S093 | 测试类名不是 `Test*` | I | C | 类内含 `test_*` 方法 |
| S094 | parametrize 数据不是模块级常量 | I | C | 第二参数不是 `Name`，或该 `Name` 不是模块级赋值 |
| S095 | parametrize 数据定义在测试之后 | I | C | 数据赋值行号晚于首个测试定义 |
| S099 | 文件解析/读取失败，未扫描 | W | N | SyntaxError/OSError；提示解释器版本差异（同 boundary W3） |

### 2.6 进阶实践

| 码 | 规则 | 级别 | 修复 | 判据 |
|---|---|---|---|---|
| S100 | 导航方法未返回目标 PO | I | B | PO 方法名 `^(goto|open|navigate|enter|switch_to)_` 且无带值 return |

组件 PO、方法意图命名、用例拆分**不设机械码**，作为命令的 C 类人工清单。

## 3. 豁免语法

独立于 boundary，互不识别：

```python
# tw-style-exempt: <原因>                 # 豁免本行/上一行全部规则
# tw-style-exempt[S001]: <原因>           # 只豁免 S001
# tw-style-exempt[S002,S041]: <原因>      # 多码
```

- 文件级规则（S060/S061/S064/S099）查文件第 1/2 行。
- 原因 < 2 字符 → 标记无效：原 finding 保留，并计 `invalid_exemptions`。
- 已豁免项以 `ℹ [INFO]` 输出，不静默吞掉。

## 4. CLI 与输出契约

```bash
python -I tw/tools/check_test_style.py \
  (--files F [F ...] | --root D [--root D ...]) \
  [--profile P] [--subsystem NAME] \
  [--strict] [--format text|json] \
  [--assert-prefix P ...] [--assert-call NAME ...] \
  [--max-asserts N]
```

- `--files` / `--root` 至少一个，可同时使用并去重；`--root` 递归 `*.py`，沿用 SKIP_DIRS。
- `--profile`：子系统 profile 或仓库级 profile（配合 `--subsystem`）。
- `--strict`：warning 也导致退出码 1；info 永不失败。
- `--format json`：命令汇总与自测用；默认 text。
- 退出码：0 无 error；1 有 error 或 strict 有 warning；2 用法/IO 错误。
- **退出码 1 不是工作流失败**：命令不得因此改 `state.json`/dashboard，也不阻塞阶段推进。

Text 输出：

```text
===== 测试代码规范扫描（check_test_style）=====
扫描：N 个文件（测试层 X / PO 层 Y / 其他 Z）
profile：<path>（约定：命名=ascii / fixture=default / 断言=raw_assert）
✗ [S002] path:line message
⚠ [S030] path:line message
ℹ [INFO] path:line 已豁免 S002（# tw-style-exempt: reason）
----- 汇总 -----
error n / warning m / info k / 已豁免 e（其中无效标记 v）
结果：FAIL（n error）
```

JSON 字段：`tool / version / scanned / profile{path,resolved,conventions,ambiguous} /
findings[{code,severity,path,line,message,exempted,exempt_reason}] /
summary{error,warning,info,exempted,invalid_exemptions} / exit`。

## 5. profile 约定解析（不新增字段）

只读两个 profile 模板已有的字段与正文「项目约定」的 5 行 bullet：

- `paths.test_root` / `paths.page_objects` → 文件分类与 S060/S061/S064
- `run.test_command` → 命令层修复后重跑（脚本本身不用）
- 正文 `- 命名规范：` → `ascii`（含「英文/snake/ascii」）或 `chinese`（含「中文」），否则 `unknown`
- 正文 `- 断言风格：` → `custom`（含 `assert_`/自定义断言）或 `raw_assert`（含「原生 assert/测试层断言」），否则 `unknown`；可提取 `assert_` 前缀与反引号内的断言方法名
- 正文 `- 用例结构：` → 是否要求 allure.title、title 语言
- `subsystems`：`--subsystem` 指定；只有一个子系统时自动使用；多个未指定 → `ambiguous=true`，
  约定相关规则降 I

**拿不准就 INFO，不瞎判**：profile 缺失、greenfield、多子系统歧义、约定写「中文」时，
命名/目录类规则一律不判 W/E。

## 6. 修复分级（由 `/tw:ui-test-lint` 执行，脚本不改代码）

| 修复级 | 允许的规则 | 前置条件 |
|---|---|---|
| **A** 自动改 + 重跑 | S030/S031/S032（docstring）、S080（仅 `from x import y` 形式的未用 import）、S040（构造器有 page 参数且无外部类属性引用时） | 目标文件 git 干净 + 能拿到 `profile.run.test_command` + 能解析出受影响测试；逐条应用、逐条重跑、失败逐条回滚 |
| **B** 逐条 diff 确认 | S002/S003/S010/S011/S020/S021/S022/S041/S042/S050/S070/S071/S091/S092/S094/S095/S100 | 用户逐条确认；每条应用后跑受影响测试；失败回滚该条 |
| **C** 只报告 | S001（补断言需设计）、S060~S064、S090、S093、组件 PO/方法意图命名/用例拆分/重命名 | 输出清单与建议方向，不自动改 |
| **N** 无法修 | S072、S099 | 说明原因并给出人工核查方向 |

**红线**：任何会删除/弱化断言、减少用例、绕过 PO 的修改，一律 C 类，永不自动应用。

## 7. 收敛与欠账

- 扫描结果写入 `.claude/style_debt.md`（进 git）：摘要计数 + 每码明细 + 与上次的差量。
- 存量按模块分批：先报告 → A 类 → B 类 → C 类 backlog，不阻塞日常开发。
- 新增用例仍由现有闸口（stage4c 自检、stage5 审核）兜底；本命令是补充入口。
- 同一 `file:line` 与 boundary 的 `wait_for_timeout` 重复时，命令层保留 boundary 的 B2、
  压制 style 的 S011（去重规则在命令侧，不写进脚本）。

## 8. 边界

- 脚本**只读**：不写文件、不改代码、不 git 操作。
- 脚本**不 import 域包**，不读 `tw/packs/*`；域包专属规则（B1/B2 等）由域包工具负责。
- 不新增 profile frontmatter 字段；不新增 `auxiliary` 能力键。
- 不替代人工审查：🟡/🔴 类规则（断言强度、定位符稳定性、组件抽象、命名语义）仍需人判。
