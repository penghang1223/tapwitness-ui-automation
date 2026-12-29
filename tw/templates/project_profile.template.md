---
# ============ TW 仓库级 profile 模板（/tw:project-scan 生成）============
# 多子系统仓库：共享配置 + subsystem 注册表；子系统详情在 profiles/<sub>.md
# 单栈仓库：顶层 pack/paths/run 等直接填（无 profiles/ 目录）
project_id: <仓库目录名>
project_name: <人类可读名>
pack: <默认域包——单栈仓库的唯一包；多子系统仓库的兜底默认>
profile_schema: 1
core_version: 1.5.0                # 接入时内核声明。实际兼容性由插件执行层和域包所需最低版本判定
# pilot_modes:                    # 可选，只限制显式 --pilot 的新建模式，不改变原任务
#   8-stage: [manual, semi-auto]  # 空数组表示关闭该流程新建，未声明的流程保持原行为
#   record-driven: []
# greenfield: true                # 仅全新项目定向接入时标注（无存量样本，项目约定留空）；
                                  # 阶段 4 回落域包默认风格基线（playwright-python:
                                  # references/page_object_guide.md §0），首个 feature 完成后
                                  # **由阶段 8 回填「项目约定」再删除本行或置 false**
                                  # （gate-protocol Step 4 末）；未回填期间
                                  # validate_workflow.py --profile 会报 [greenfield] warning

# 单栈仓库须在顶层直接补 paths/run/data_layer（多子系统仓库这些放 profiles/<sub>.md）：
# paths: { test_root, page_objects, utils, data, screenshot_dir }
# run:   { base_url, test_command, suite_command, env_switch, device, viewport }
# data_layer: { tiers, entrypoints, db_assert_channel, db_config }
# frontend:（可选；单栈仓库直接写，多子系统仓库放 profiles/<sub>.md）
#   root: "../waybill-web"          # 必填：源码根；只读
#   framework: vue2                 # 必填：vue2 | vue3 | react | other
#   route_file: "src/router/index.js"
#   component_root: "src/views"
#   test_id_attr: "data-testid"
#   version_ref: ""
# （字段含义见 subsystem_profile.template.md；base_url 为录制阶段1必要输入）

subsystems: {}                    # 多子系统注册表——YAML 为唯一真相源，勿另建 markdown 表格。示例：
#  demo:  { pack: playwright-python, profile: profiles/demo.md,  since: 2026-08-19 }
#  demo_mobile: { pack: android-airtest,   profile: profiles/demo_mobile.md, since: 2026-08-21 }

kb:
  path: "<知识库根目录；无则 none>"
  writeback: auto                 # auto | manual | off

dashboard:
  path: .claude/workflows/dashboard.md

feedback_channel:                 # 域层反馈提交通道（可选覆盖；不配则自动用框架默认 GitHub 仓库）
  issue_url: ""                   # 留空=用框架默认 tw/protocols/feedback_channel.json；仅本仓库有独立反馈地址时才填
  issue_platform: auto            # auto | gitlab | github | bitbucket
                                  # auto 按 URL 识别（含 /-/issues/new → gitlab）
  auto_submit: false              # 手动确认；gitlab + token_env 有值 → 直接调 API 建 Issue（不开浏览器）
                                  # 需要退回浏览器预填流程时设 false
  token_env: GITLAB_TOKEN         # PAT 所在环境变量名（需该仓库 api 权限）
  api_url: ""                     # 可选；留空时由 issue_url 自动推导 GitLab API 端点
  issue_template: ".issue_templates/feedback.md"  # 框架源码仓库内模板路径
  maintainer:
    dingtalk: "<可选：维护者钉钉号>"
    email: "<可选：维护者邮箱>"

external_sync: []                 # 可选外部看板同步配置
---

# 仓库级说明（可选）

<!-- 跨子系统共享的事实：统一账号体系、共享 common_utils、CI 约定等 -->

<!-- ↓↓↓ 单栈仓库：以下三节必填（多子系统仓库把它们放 profiles/<sub>.md，此处可删） ↓↓↓ -->

# 项目约定（阶段 4 生成代码时必须遵循）

<!-- TODO: 从代码样本提炼，每条注明提取来源文件。**只放"要被新代码沿用的风格"**；
违反域包硬规则的存量写法放下一节「项目现状偏差」，不许写在这里（否则差代码被洗白成规范）：
- 定位符风格：
- 用例结构：
- 命名规范：
- fixture 约定：
- 断言风格：
greenfield 项目本节留空 → 阶段 4 按域包默认基线（page_object_guide §0）写，阶段 8 回填 -->

# 项目现状偏差（存量写法与域包硬规则冲突；**新代码不沿用**）

<!-- TODO: 扫描时按质量过滤规则填（skills/project-scan/SKILL.md 步骤 3 第 4 条）。
每条：| 偏差现象 | 违反哪条硬规则 | 新代码怎么写 | 依据文件 |
例：| 基类公开 self.page（约 3700 处调用） | page_object_guide §1 页面句柄私有持有 |
新 PO 用 self._page，存量不重构 | base_page.py:19 | -->

| 偏差现象 | 违反的硬规则 | 新代码怎么写 | 依据文件 |
|---|---|---|---|

# 项目坑点表（坑点三层路由之项目层；Exit Gate 自动追加）

| 日期 | 阶段 | 现象 | 根因 | 对策 |
|------|------|------|------|------|

# 业务术语速查（可选）

<!-- 一行一词；详情在 KB -->
