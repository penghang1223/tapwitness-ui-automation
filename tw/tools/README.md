# 工具目录

本目录同时提供 8 阶段工作流工具和两条工作流共用的工具。脚本位于插件目录中，宿主项目调用时应使用插件根目录定位脚本，并以宿主项目根目录作为工作目录。

| 脚本 | 适用范围 | 作用 |
|---|---|---|
| `gen_dispatchers.py` | 8 阶段 | 生成阶段 Skill，`--check` 检查漂移 |
| `validate_workflow.py` | 8 阶段与域包 | 检查 8 阶段状态、域包和 profile / dump 契约 |
| `validate_artifacts.py` | 两条工作流 | 检查指定阶段的用例、断言和引用 |
| `validate_content.py` | 域包及已声明的录制阶段 | 报告阶段指令、参考文件和坑点表的质量提示 |
| `update_state.py` | 8 阶段 | 用摘要和独占锁更新阶段进入、模式、审查结果及阶段跳过 |
| `init_project.py` | 新建测试工程 | 在空目录创建 Playwright + Python 最小工程 |
| `gen_handoff.py` | 两条工作流 | 为宿主项目生成 HANDOFF 命令映射 |
| `gen_host_adapters.py` | 跨宿主 | 生成 AGENTS.md / GEMINI.md / 宿主清单 / 宿主矩阵，`--check` 检查漂移 |
| `gen_host_entry.py` | 跨宿主 | 为宿主项目写 AGENTS.md 与 CLAUDE.md 的 TW 标记区间 |
| `validate_hosts.py` | 跨宿主 | 校验宿主注册表、入口文件、插件清单与技能宿主中立性 |
| `install_host.py` | 跨宿主 | 把技能链接到宿主技能目录，并补 `../tw` 根链接以保留相对路径解析 |
| `host_common.py` | 跨宿主 | 生成器与校验器共用的渲染库 |
| `submit_feedback.py` | 两条工作流 | 预览、提交和核对域层反馈 |

录制驱动工作流的分发器生成器和状态校验器位于 [录制驱动工具目录](../workflows/record-driven/tools/)。两条工作流的状态校验器各自独立。

内容检查默认仅报告质量警告；`--strict` 将警告视为失败。长度和数量阈值只是审阅提示，不能证明可用性；录制能力声明与文件关系由录制校验器 `--check-workflow` 核对。

状态入口的使用和限制见 [8 阶段状态协议 §8](../protocols/state-protocol.md) 和[录制状态协议 §6](../workflows/record-driven/protocols/state-protocol.md)。录制侧入口是 `update_record_state.py`。两套入口各自独立；仅已迁移的操作参与加锁，其他旧写入仍可能与其竞争。每次状态更新后仍需按相应协议刷新看板。

示例中把 `<插件根>` 和 `<项目根>` 替换为实际路径。

```bash
python3 "<插件根>/tw/tools/validate_workflow.py" --workflows-dir "<项目根>/.claude/workflows"
python3 "<插件根>/tw/tools/validate_artifacts.py" --workflow 8-stage --feature-dir "<项目根>/.claude/workflows/<feature>" --stage 1
python3 "<插件根>/tw/tools/validate_artifacts.py" --workflow record-driven --feature-dir "<项目根>/.claude/record-workflows/<feature>" --stage 2
python3 "<插件根>/tw/tools/validate_content.py" --check-content
python3 "<插件根>/tw/tools/validate_content.py" --pack playwright-python --strict
python3 "<插件根>/tw/tools/gen_handoff.py" "<项目根>"
python3 "<插件根>/tw/tools/gen_host_entry.py" "<项目根>" --check
python3 "<插件根>/tw/tools/gen_host_adapters.py" --check
python3 "<插件根>/tw/tools/validate_hosts.py" --strict
python3 "<插件根>/tw/tools/install_host.py" --host codex,gemini --check
```
