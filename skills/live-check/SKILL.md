---
name: live-check
description: >
  [TW 辅助] 在**已被人为打开、停在目标页面**的 App/浏览器上，实时验证一步操作或一个
  定位符是否可行——附着当前会话、先数命中再操作、操作前后留证据。不生成正式代码、
  不写工作流产出。执行协议由激活域包提供（目前 ios-appium：tools/live_check.md）。
  触发：我在 xx 页面帮我验证点击 xx / 这个定位符对不对 / 试试这个按钮能点吗 /
  dump 一下当前页面 / 实时验证 / live check。
---

# /tw:live-check — 实时验证操作/定位符（免工作流）

> 先按插件 `docs/runtime-pilot.md` 用 `tw/runtime_cli.py route --entry live-check --project-root <宿主绝对路径>` 查询使用范围。 关联 --pilot 时同时传 --workflow 和 --feature，记录具名任务和尝试号。 禁止推进阶段、改写任务状态或当前指针。

> 与 `/tw:dump-page` 的关系：dump-page 抓**页面结构**（静态观察），live-check 做**动作验证**
> （动态确认——点了/输入了是否生效）。定位符没把握时先 dump 拿真实 name，再 live-check 验命中。

## 定位与边界

| | live-check（本命令） | `/tw:ui-test-case`（阶段 4） |
|--|--|--|
| 目的 | 临时验证操作/定位符可行性 | 正式开发用例（plan 审查 → 写码） |
| 工作流 | **不走 8 阶段、无 Gate Check** | 阶段 4，有强制审查门 |
| 产出 | 验证结论 + 截图 + 元素 dump | stage4_plan.md + stage4_files.md + 代码 |
| 落盘 | 不写 `.claude/workflows/` 任何文件 | 写工作流目录 |

- ✅ 临时验证：某一步操作能不能做、某个定位符命中几个、输入/点击是否生效
- ❌ 不生成正式测试代码、不写工作流产出
- ❌ **不写导航/登录逻辑**：用户手动打开目标界面，AI 只验证目标操作（导航受页面状态影响，
  用户比脚本更清楚当前在哪）
- ✅ 用户说"这个流程要写成正式用例" → 切 `/tw:ui-test-case`（走 Gate Check），把已验证的
  定位符与操作序列写进 4a 的「关键实现决策」

## 执行

1. 读 `.claude/project_profile.md`（缺失 → 引导 `/tw:project-scan`）；
   多子系统仓库先确定目标子系统，读 `.claude/profiles/<子系统>.md`
2. 读激活域包 `pack.yaml` 的 **`auxiliary.live-check.file`** → Read 该实现文件并按其执行
   （目前 `ios-appium` 已声明；执行协议含附着脚本模板、AI 运行硬约束、结论格式）
3. 域包**未声明** `live-check` 时不要编造附着脚本：
   - Web（playwright-python）：用 Playwright MCP（`browser_snapshot` / 点击类工具）或
     在已打开页面上 `locator.count()` 验证命中，不另起会话
   - 其它 App 域包：明确告知"该域包暂未提供 live-check 实现"，降级为 `/tw:dump-page`
     抓结构 + 人工确认
4. 按域包规定的结论格式输出：目标 / 定位符 / 命中数（**==1 才操作**）/ 执行结果 /
   证据路径 / 结论

## 与 8 阶段工作流的关系

- 域包 stage4 的 **4-pre** 在"页面结构未知 / 定位反复失败"时调用同一份域包实现——
  本命令是它的**免工作流入口**，两边共用一套协议，不重复维护
- 验证结果不替代 4a 的可核验依据：把定位符写进 plan 时仍要写"位置 / 验证了什么 / 易失效项"
