# 阶段 5：本地验证（Playwright 域）

> 通用阶段注册表 tw/protocols/stage-registry.md §6.4。从磁盘重读 stage3/stage4，核实本轮代码及断言。

## 目标
用例真跑通，不是"看起来能跑"。失败时走探查-修复循环，用事实（trace/截图/DOM）定位，不猜。

## 前置输入
- stage3_assertions.md/.json、stage4_plan.md（**强制从磁盘重读**）
- `profile.run.test_command`（测试命令）、`profile.paths`
- 域包 pitfalls.md + profile 项目坑点表（合并入上下文）
- references/debug_playbook.md（失败分类参考）
- tools/check_code_boundary.py（「4. 边界复检」用：测试层不得穿透 Page Object）

## 步骤

### 1. 首跑
- 命令从 profile.run.test_command 取（占位符替换为本次测试文件）
- 加 `-v` 详细输出；有 `--env` 参数的按 profile.run.env_switch 带上

### 2. 通过 → 记录产出
- 全绿：记录耗时、用例数，准备 Exit Gate

### 3. 失败 → 探查-修复循环（最多 7 轮）
每轮固定动作：
1. **抓现场**（事实依据，不猜原因）：
   - **优先读 conftest 自动保存的失败现场**（若项目已配置）：
     - **前置检查**：搜索项目 conftest 是否有 `pytest_runtest_makereport` hook 或 `screenshot` 关键词
     - **若已配置**：测试失败时 conftest 已自动保存：
       - `screenshots/<safe_name>.png` — 失败瞬间截图
       - `screenshots/<safe_name>.html` — 失败瞬间完整 DOM
       - `screenshots/` 路径：从 `profile.paths.screenshot_dir` 读取，默认为项目根目录下 `screenshots/`
       - 读取 `.html` 分析实际页面结构，`.png` 查看失败时视觉状态
       - **每轮重跑后必须重新读取文件**（conftest 会覆盖写入），禁止复用上一轮内容
     - **若未配置**：直接走兜底方案
   - **兜底**（无自动保存文件时）：
     - MCP 可用：`browser_snapshot`（a11y 树）+ `browser_take_screenshot`
     - MCP 缺失：`pytest --trace` 生成 trace.zip（Playwright Viewer 回放）
     - 必要时手动 `page.content()` 存 HTML
2. **分析**：对照 debug_playbook 五分类，结合 `stage3_assertions.json` 三维字段自动归因：

   每条失败断言按以下规则归因，不需要人工判断：

   | 失败类型 | 判定依据（来自 `stage3_assertions.json`） | 归因 | 下一步 |
   |---|---|---|---|
   | 超时（`wait_condition` 未达成） | `timeout_ms` 耗尽 + 元素未出现 | SCRIPT / ENV | 探查-修复循环 |
   | 断言值不对 | 元素出现但 actual ≠ expected | **PRODUCT**（大概率产品缺陷） | 报告，不修脚本 |
   | `route_provisional=true` + 值对 | 路由曾被阶段 4 修订过 | 路由修订验证 | 确认后关 provisional |
   | `assertion_type=negative` + 偶现失败 | 负面断言抖动 | FLAKY | 保留原断言与失败现场，排查时序。改变观察窗口或降级需重新裁决 |
   | `severity=C` + 失败 | C 类提示断言 | 告警 | **不触发**探查-修复循环 |

   > 五分类原文（与上述新字段对齐）：定位符问题 → 修 Page Object（注意 iframe 前缀、表达式引号）；
   > 等待时序 → 换显式等待；断言值不符 → 回 stage3 核对预期（可能是断言设计问题，不要硬改断言迁就实现）；
   > 数据问题 → 转阶段 2 逻辑修数据；环境/真实 bug → 停止修脚本，记录并报告
3. **按需 DOM 采集**（归因为定位符/断言不符时触发——阶段 4 分级采集把 C 类页面的事实延后到了这里）：
   - 现场已有事实（conftest 失败 DOM html 含目标元素 / page_cache 命中）→ 直接用，**不重复采集**
   - 否则按域包 `tools/dump_page.md`「单页按需模式」当场采集该页（MCP `browser_snapshot`
     实时首选，脚本单页兜底）→ **写回 page_cache**（更新 manifest，`user_note` 记触发来源）
     ——后续轮次与之后的 feature 复用，同一页不采第二次
   - 失败瞬间 DOM 与旧缓存冲突 → **以失败现场为准**（真实前置状态 + 真实数据）
   - stage4「DOM 冲突修订表」记过"留待阶段 5 核实"的断言 → 拿到事实后定稿预期：
     断言假设错了走 stage3 正式修订（不放宽断言迁就实现）
4. **修**：改 Page Object / 用例代码
   - **修复手段不得穿透 PO 边界**：把定位符下放到用例层、内联 `evaluate`、
     `wait_for_timeout` 硬等——这三样是"让它先绿"的最短路径，也是欠账的最短路径
     （用例照样绿，代价留给后续维护）。要取值就补 PO 的 `get_xxx()`
5. **重跑**：只跑失败用例（快速反馈），通过后跑整个文件

**7 轮仍失败** → stage 5 置 failed，current_stage 回拨 4，提示 `/tw:ui-test-diagnosis` 深度诊断，附 7 轮现场证据。

### 4. 边界复检（全绿后强制）

修复循环改过的代码复检一次 PO 边界——阶段 4b 的自检只管当时写的那批文件，
循环内的救火改动是新风险面：

```bash
python -I <plugin>/tw/packs/playwright-python/tools/check_code_boundary.py \
    --files <循环内改过的测试文件与 PO 文件>
```

输出追加进 `stage5_verify.log`（`[边界复检] error N / warning M / 已豁免 K` + 明细）。
**error > 0 → 补 PO 方法把定位/取值收回去，再跑一次确认仍绿**；不许带着穿透进阶段 6。
无失败轮次（首跑即全绿）时本步跳过，在 log 里写 `[边界复检] 跳过（无循环内改动）`。

## 审查门判据
逐项核对覆盖与执行证据，缺结果时阻止进入后续阶段。

## 反模式
- ❌ 盲改定位符跑完整测试 → ✅ 先抓现场分析再改
- ❌ 不看 trace/截图猜原因 → ✅ 事实依据
- ❌ 缺 DOM 事实就猜着改定位符/断言再重跑 → ✅ 先走第 3 步按需采集单页（失败现场 DOM 已有则近乎免费）再改
- ❌ 同一问题无上限地试改法 → ✅ 7 轮不过停下升级
- ❌ 放宽断言让测试通过 → ✅ 断言问题回阶段 3 走正式修订
- ❌ 用例层直接 `po.page.locator(...)` / 内联 `evaluate` 救火 → ✅ 补 PO 方法（`check_code_boundary.py` 会拦，见「4. 边界复检」）
- ❌ 用 `wait_for_timeout(1200)` 掩盖竞态 → ✅ 换成对具体状态的显式等待

## 产出要求（stage5_verify.log）
```
[<时间>] 首跑：<结果>（耗时/用例数）
[Round N] 失败现象 → 失败断言 id（来自 stage3_assertions.json）→ 归因（按三维字段自动判定）→ 现场文件 → 根因 → 修复 → 重跑结果
[边界复检] error N / warning M / 已豁免 K（+ 明细行；无循环内改动时写"跳过"）
最终结论：PASS/FAILED（失败时附诊断建议 + 失败断言归因汇总表）
```

## Exit Gate 输入
- 产出物：stage5_verify.log
- 通过 → stage 5 done；失败 → failed + 回拨
- 坑点候选：循环中确认的坑（域级/项目级，标注路由）
- substeps：无（本项目无 runner 注册机制时跳过；pack.yaml substeps 声明则执行）
