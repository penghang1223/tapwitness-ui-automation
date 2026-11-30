# GitHub Copilot 指令

本项目使用 TapWitness（TW）工作流框架。完整入口与命令表见仓库根目录的 `AGENTS.md`。

- 有斜杠命令时执行 `/tw:<name>`。
- 无斜杠命令时，读取 `skills/<name>/SKILL.md` 并严格按步骤执行。
- 跨宿主规则见 `tw/protocols/host-protocol.md`。
