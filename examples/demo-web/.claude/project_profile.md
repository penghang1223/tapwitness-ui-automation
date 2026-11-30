---
project_id: demo-web
project_name: TapWitness Web 示例
pack: playwright-python
core_version: 1.4.0
subsystems: {}
paths:
  test_root: tests
  page_objects: none
  utils: none
  data: none
  screenshot_dir: screenshots
run:
  base_url: "file://<替换为示例目录绝对路径>/index.html"
  test_command: "python3 -m unittest discover -s tests"
  suite_command: "python3 -m unittest discover -s tests"
  env_switch: none
  device: chromium
  viewport: "1280,720"
data_layer:
  tiers: []
  entrypoints: {}
  db_assert_channel: 无
  db_config:
    location: none
    password_scheme: none
    required_env: []
kb:
  path: none
  writeback: manual
dashboard:
  path: .claude/workflows/dashboard.md
feedback_channel:
  issue_repo: "penghang1223/tapwitness-ui-automation"
  issue_url: "https://github.com/penghang1223/tapwitness-ui-automation/issues/new?template=tw-feedback.yml"
  issue_template: ".github/ISSUE_TEMPLATE/tw-feedback.yml"
  auto_submit: false
  maintainer:
    email: ""
external_sync: []
---

# 示例项目说明

该 profile 为手写示例。按 README 设置本机页面路径后再用于工作流。
