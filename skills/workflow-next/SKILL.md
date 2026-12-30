---
name: workflow-next
description: >
  [TW 元命令] 根据 current_stage 提示下一步该调用的 /tw:* 命令并驱动执行；
  若 profile 配置了 external_sync 会兜底同步外部看板。
  触发：下一步做什么 / what's next / 接下来干什么。
---

# /tw:workflow-next — 驱动下一步

> 显式 `--pilot <任务名>` 先按插件 `docs/runtime-pilot.md` 执行 `tw/runtime_cli.py route --entry workflow-next --workflow 8-stage --feature <任务名> --project-root <宿主绝对路径>`。按返回动作处理，报错即停，禁止进入下方旧流程或读写其指针。旧入口发现 `_tw` 即停止写入。

## 执行

1. 读 `.claude/workflows/.current` → `<feature>/state.json`
   （缺失 → 提示先 `/tw:new-feature <name>`）
2. **外部同步兜底**：读 `.claude/project_profile.md` 的 `external_sync` 字段
   - 有配置且 enabled → 按其 tool/config 执行同步（如调对应脚本/MCP）；
     配置文件缺失或 feature 无映射 → 提示用户但不阻塞
   - 无配置 → 跳过（新框架项目默认无外部同步）
3. 按 current_stage 提示：

| current_stage | 应调用 |
|---|---|
| 1 | `/tw:business-context <module>` |
| 2 | `/tw:ui-test-data` |
| 3 | `/tw:ui-test-assertion` |
| 4 | `/tw:ui-test-case` |
| 5 | `/tw:verify <test_file>` |
| 6 | `/tw:ui-test-e2e` |
| 7 | `/tw:report` |
| 8 | `/tw:wiki-feedback` |
| 9 | 见下方"工作流完成检查" |

4. **工作流完成检查（current_stage == 9 时）**：
   - 读 `.claude/tw_feedback.md`，统计"状态=待提交"行数
   - 若行数 > 0：提示"✅ 工作流已完成。发现 N 条域层待提交反馈，建议运行 `/tw:feedback` 整理提交"
   - 若行数 == 0 或文件不存在：提示"✅ 工作流已完成"
   - 目的：在 workflow 自然结束时再次引导用户提交反馈

5. **stub 槽位检查**。在更新状态前执行 `python -I "<plugin>/tw/runtime_cli.py" resolve --project-root "<项目>" --workflow 8-stage --feature "<feature_name>" --legacy`。使用工具虚拟环境和绝对路径，以 `binding.pack` 选择清单，按 `sources.pack` 相对项目 `.claude/` 读取实际配置。歧义或配置错误时停止，不用根包兜底。
   Read 本 plugin `tw/packs/<pack>/pack.yaml`（相对本 SKILL.md `../../tw/`）→
   若目标阶段 `status: stub` → 显式告警："阶段 N 在当前域包中是骨架（stub），
   需先人工编写 <file> 才能实质推进"，停止
6. 输出：
   - pending：`下一步：阶段 <N> — <名称>，请调用 <命令>`
   - in_progress：`阶段 N 正在进行中，请继续完成`
   - failed：`阶段 N 失败。请先修复后重跑`（阶段 5 failed 提示在阶段 4 修复后 `/tw:verify`）

## 反模式

- ❌ 直接编辑 state.json 跳阶段 → ✅ 用 `/tw:workflow-bypass`（留审计）
- ❌ 阶段未完成就提示跳过 → ✅ 除非用户明确要求 bypass
