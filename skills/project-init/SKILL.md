---
name: project-init
description: >
  从空目录初始化 UI 自动化测试工程。触发：新建测试工程、从零搭建自动化项目、project init。
---

# /tw:project-init — 新建测试工程

> 先按插件 `docs/runtime-pilot.md` 用 `tw/runtime_cli.py route --entry project-init --project-root <宿主绝对路径>` 查询使用范围。 独立使用，收到 --pilot 时停下说明范围。 禁止推进阶段、改写任务状态或当前指针。

## 职责
为新工程创建可运行的测试骨架，再交给 `/tw:project-scan` 生成 TW 项目配置。现阶段仅提供 Playwright + Python 模板；iOS Appium、Android Appium 与 Airtest 尚无经验证的初始化模板。

## 步骤
1. 确认用户要创建的是**测试工程**、目标目录及目标技术栈；不得默认为当前非空项目或将业务应用当作测试工程。目标技术栈不受支持时说明限制，不假装初始化成功。
2. 目标应为不存在的目录或仅包含 `.git` 的空仓库；已有文件时停止并说明，禁止覆盖或清空。
3. 在目标目录的父目录执行 `python3 "<插件根>/tw/tools/init_project.py" --target "<目标目录>" --pack playwright-python`。路径必须作为独立参数传递，不得把用户输入直接拼入 shell 命令。
4. 阅读生成的 README，按用户确认的环境准备虚拟环境、依赖及浏览器；安装失败如实报告。被测地址通过环境变量 `TW_BASE_URL` 配置，禁止将账号、密码或 token 写入项目。
5. 在新工程内执行 `/tw:project-scan` 生成并核对 profile 和 TW 脚手架；再按需执行 `/tw:env-setup`、`/tw:new-feature <功能名>`。
6. 配置可访问的被测地址后运行 `python -m unittest discover -s tests -v`；没有地址时用例会明确跳过，不能将跳过报告为验证通过。

本 plugin 根目录相对本 SKILL.md 为 `../../`。
