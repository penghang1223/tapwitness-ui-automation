---
# ============ TW 子系统 profile 模板（/tw:project-scan <subsystem> 生成）============
profile_schema: 1
subsystem: <子系统名>
pack: <默认域包——单端子系统唯一包；混合子系统的兜底默认>
stack: <规范栈标识（混合时填主栈）>
# greenfield: true                # 仅全新子系统定向接入时标注（无存量样本，项目约定留空）；
                                  # 阶段 4 回落域包默认风格基线（playwright-python:
                                  # references/page_object_guide.md §0），首个 feature 完成后
                                  # **由阶段 8 回填「项目约定」再删除本行或置 false**
                                  # （gate-protocol Step 4 末）；未回填期间
                                  # validate_workflow.py --profile 会报 [greenfield] warning
platforms: [<检测到的端，如 web, android-appium；单端就一个>]
pack_by_platform: {}                # 混合子系统必填，示例：
#  web: playwright-python
#  android-appium: android-appium

paths:                                            # TODO: 从检测填
  test_root: <测试目录>
  page_objects: <页面对象目录>
  utils: <工具目录>
  data: <数据目录，可选>
  screenshot_dir: <失败现场目录，默认 screenshots/；stage5 抓现场读取>

run:                                              # TODO: 人工确认
  base_url: "<被测系统入口地址；录制阶段1与 /tw:record 读取>"
  test_command: "<跑单个测试文件的命令，{test_path} 占位>"
  suite_command: "<模块/全量回归命令>"            # 可选
  env_switch: "<环境切换方式>"                    # 可选
  device: "<浏览器/设备载体描述>"
  viewport: "<宽,高>，如 1880,880"                # 录制与回放统一视口；须对齐 conftest 的
                                                  # new_context(viewport=...)；
                                                  # 缺省不得回落 Playwright 默认 1280×720

data_layer:                                       # TODO（无数据层可省略）
  tiers: [<分层>]
  entrypoints:
    <tier>: "<入口文件/类>"
  db_assert_channel: "<DB 断言通道：封装类/MCP/直连/无>"
  db_config:                                      # DB 配置三问（扫描时向用户确认）
    location: "<地址/账号配置文件路径>"
    password_scheme: "<密码加密方案，如 Fernet 密文存配置文件>"
    required_env: "<所需环境变量名，如 CRYPTO_KEY；无则 none>"
    # ⚠️ 安全红线：本文件进 git，禁写明文密码/密钥，只记位置与方案

frontend:                                         # 可选：源码证据通道；整块缺失 = 只用 DOM 证据
  root: "../waybill-web"                          # 必填：源码根，相对仓库根或绝对路径；只读
  framework: vue2                                 # 必填：vue2 | vue3 | react | other
  route_file: "src/router/index.js"               # 可选：相对 root；none = 无路由（需填 component_root）
  component_root: "src/views"                     # 可选：页面组件根，相对 root
  test_id_attr: "data-testid"                     # 可选，默认 data-testid
  version_ref: ""                                 # 可选：与部署版本对应的 tag/commit；空 = 未锁定
---

# 反馈由仓库级 project_profile.md 统一处理。以下为根配置示例。
# feedback_channel:
#   issue_repo: "penghang1223/tapwitness-ui-automation"
#   issue_url: ""
#   auto_submit: false

# 项目约定（阶段 4 生成代码时必须遵循）

<!-- 混合子系统按端分节：# 项目约定（web 端）/ # 项目约定（app 端）；单端保持平铺。
TODO: 从代码样本提炼，每条注明提取来源文件。**只放"要被新代码沿用的风格"**；违反域包
硬规则的存量写法放下一节「项目现状偏差」，不许写在这里（否则差代码被扫描洗白成规范）：
- 定位符风格：
- 用例结构：
- 命名规范：
- fixture 约定：
- 断言风格：
greenfield 子系统本节留空 → 阶段 4 按域包默认基线（playwright-python:
references/page_object_guide.md §0）写并在 plan 里标「默认（§0）」，阶段 8 回填本节 -->

# 项目现状偏差（存量写法与域包硬规则冲突；**新代码不沿用**）

<!-- TODO: 扫描时按质量过滤规则填（skills/project-scan/SKILL.md 步骤 3 第 4 条）：
计数占多数也不能升格为「项目约定」——多数決只定可变点，定不了硬规则。
例：| 基类公开 self.page（约 3700 处调用） | page_object_guide §1 页面句柄私有持有 |
新 PO 用 self._page，存量不重构 | base_page.py:19 | -->

| 偏差现象 | 违反的硬规则 | 新代码怎么写 | 依据文件 |
|---|---|---|---|

# 项目坑点表（坑点三层路由之项目层；Exit Gate 自动追加）

| 日期 | 阶段 | 现象 | 根因 | 对策 |
|------|------|------|------|------|

# 业务术语速查（可选）

<!-- 一行一词；详情在 KB -->
