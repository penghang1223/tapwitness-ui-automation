# Playwright Agent 工具链参考（域包 references）

> 来源：microsoft/playwright-mcp、microsoft/playwright-cli（官方 skills）、
> lackeyjb/playwright-skill v5、box/flaky。2026-08 吸收。
> 定位：浏览器操作的三个通道怎么选 + 官方测试生成工作流与 TW 阶段的映射。

## 1. 三个浏览器操作通道（按场景选）

| 通道 | 形态 | 优势 | 适用 |
|---|---|---|---|
| **Playwright MCP**（`npx @playwright/mcp`） | 会话内工具调用 | a11y 树 snapshot、generate_locator、verify_* | 交互式探索、dump-page、定位符设计 |
| **Playwright CLI+SKILLS**（`npx playwright-cli`，官方） | Bash 命令 | **token 高效**（不加载大 schema/a11y 树进上下文），官方推荐用于 coding agent | 高吞吐操作、脚本化验证、CI 风格驱动 |
| **脚本模式**（自写 python/js 脚本） | 文件+运行 | 可存档复用、可进仓库 | 复杂流程、登录态注入、回归脚本 |

选型尺子：要"看页面结构"→ MCP snapshot；要"批量/高效操作"→ CLI；要"留存复用"→ 脚本。
**MCP 与 CLI 都缺失时**回退脚本模式（TW 不绑架环境）。

## 2. 官方 plan → generate → heal 与 TW 阶段映射

| 官方工作流 | TW 对应 | 要点 |
|---|---|---|
| **plan**（探索应用→产出 spec 描述测什么） | 阶段 1/3 + 4a plan | spec = 我们的断言清单（stage3）的用义词 |
| **generate**（spec → 测试代码） | 阶段 4b | 官方机制：每个 cli 动作生成对应 Playwright 代码（getByRole 优先），直接进测试文件 |
| **heal**（失败测试诊断→修码→spec 与现实对齐） | 阶段 5 探查-修复循环 | 官方机制：`npx playwright test --debug=cli` 后台跑 + `playwright-cli attach` 交互驱动失败页 |

**吸收的规则**：
- 定位符官方默认 **role-based 优先**（getByRole > getByText > CSS）——与本页 pack 的优先级一致
- heal 时"spec 与现实对齐"= 我们的"阶段 3 断言清单如发现预期错了要正式修订"，不硬改断言迁就实现

## 3. lackeyjb/playwright-skill 的三条纪律（吸收）

1. **"不检查结果页就不许声称成功"** —— 任何浏览器操作后必须验证（snapshot/verify/截图），
   对应 TW 阶段 5 的"事实依据"纪律
2. **脚本优先、聚焦单一目标** —— 一次脚本只测一件事，产物路径要报告给用户
3. **路径解析先做** —— skill/工具可能装多处，先解析 SKILL_DIR 再执行（工程习惯）

## 4. flaky 治理机制（box/flaky + quarantine 模式，详见 stage6）

- 机制层：pytest 插件自动重跑 + flaky 统计（box/flaky、pytest-rerunfailures、pytest-retry）
- 治理层：识别→标记→隔离→台账→修复除标（quarantine 四步，写入 stage6_e2e.md）
