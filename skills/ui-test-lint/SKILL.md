---
name: ui-test-lint
description: >
  [TW 辅助] 扫描并**分级修复**测试代码的框架自有规范问题（PO 边界之外的 PO 结构/等待/
  断言/命名/fixture/allure/parametrize）：先跑域包 code-boundary，再跑 L0 style 脚本；
  A 类机械安全项自动改并重跑受影响测试，B 类逐条 diff 确认，C 类只报告；结果落
  .claude/style_debt.md 追踪收敛。不接入强制闸口、不写工作流产出。
  触发：测试代码规范扫描 / 规范治理 / 存量补扫 / lint / 代码规范问题 / PO 规范检查。
---

# /tw:ui-test-lint — 测试代码规范扫描与分级修复

> 先按插件 `docs/runtime-pilot.md` 用 `tw/runtime_cli.py route --entry ui-test-lint --project-root <宿主绝对路径>` 查询使用范围。 关联 --pilot 时同时传 --workflow 和 --feature，记录具名任务和尝试号。 禁止推进阶段、改写任务状态或当前指针。

> 规则真相源：`tw/protocols/test-style-protocol.md`（S 系列规则码、判级、修复分级）。
> 边界规则（B1/B2 测试层穿透 PO）仍归域包 `auxiliary.code-boundary`——本命令**先调它**，
> 不重复实现、不搬到 L0。

## 定位与边界

| | 本命令 | stage4c 自检 / stage5 审核（现有闸口） | `/tw:ui-test-diagnosis` |
|--|--|--|--|
| 目的 | 存量补扫 + 新增随时复查 + 分级修复 | 新增用例的强制闸口 | 失败原因诊断 |
| 范围 | 存量（按模块）与指定文件 | 本次新增/改动文件 | 当前失败用例 |
| 产出 | 扫描报告 + `.claude/style_debt.md` + 修复 | 阶段产出物里的自检记录 | 诊断报告 |

- **不接入强制闸口**：本命令失败不写 `state.json`、不改 dashboard、不阻塞 `/tw:workflow-next`。
- **不接第三方 lint**（ruff/flake8/black）：项目通用 Python 风格交给项目自己的工具链。
- **红线**：任何会删除/弱化断言、减少用例、绕过 PO 的修改一律 C 类（只报告），永不自动应用。

## 参数

```
/tw:ui-test-lint                      # 全量（profile.paths.test_root + page_objects）
/tw:ui-test-lint --module 生产监控     # 只扫某模块（test_root/<模块> + page_objects/<模块>）
/tw:ui-test-lint --files a.py b.py    # 指定文件（新增/改动；不写欠账文件）
/tw:ui-test-lint --changed            # git 改动文件（AI 先 git diff 收集再传 --files）
/tw:ui-test-lint --fix-a              # 应用 A 类（机械安全项），逐条重跑
/tw:ui-test-lint --fix-b              # B 类逐条 diff 确认
/tw:ui-test-lint --no-save            # 不更新 style_debt.md
```

## 执行步骤

### Step 0 解析 profile 与域包
1. 读 `.claude/project_profile.md`（缺失 → 引导 `/tw:project-scan`）
2. 多子系统：按 `state.json.subsystem` 或用户指定取 `.claude/profiles/<sub>.md`；
   无法唯一定位 → 只跑与约定无关的规则，命名/断言类报 INFO（脚本自行处理）
3. 域包 = profile 的 `pack`（混合端按 `pack_by_platform`；本命令按单端处理，多端分开跑）

### Step 1 先跑边界工具（不重写）
读域包 `pack.yaml` 的 `auxiliary.code-boundary.file`：
- 存在 → `python -I <plugin>/tw/packs/<pack>/<file> --files ...`（或 `--root ...`），
  保留原始输出与退出码
- 未声明 → 输出 `ℹ 该域包未声明 code-boundary，跳过 B1/B2`，继续

### Step 2 再跑 style 脚本
```bash
python -I <plugin>/tw/tools/check_test_style.py \
  (--files ... | --root <test_root> --root <page_objects>) \
  --profile <profile> [--subsystem <sub>] --format json
```
解析 JSON；退出码 2 = 用法/IO 错误，直接报告。

### Step 3 合并与去重
- 排序：boundary error → style error → boundary warning → style warning → info
- 去重：同一 `file:line` 且 boundary 的 B2 明细含 `wait_for_timeout` 时，压制对应 S011
- 两套规则各自解释，不互相改写判级

### Step 4 输出总表
按 `error / warning / info / 已豁免` 汇总，附**修复分级预览**（A/B/C 各多少条）。
默认把结果写入 `.claude/style_debt.md`（`--files` 模式除非传 `--save`，否则不写）。

### Step 5 分级修复（仅当传 `--fix-a` / `--fix-b`）

**A 类（自动改 + 重跑）**——仅限：
- S030/S031/S032：补 docstring（按方法名/签名生成结构化模板，Args/Returns 与参数/返回值对应）
- S080：删除 `from x import name` 形式的未使用符号（`import module` 只报告）
- S040：类属性 Locator 迁入 `__init__`（仅当构造器已有 `page` 参数、类体无其他引用）

前置与回滚（缺一不可）：
1. 目标文件 `git status --porcelain -- <file>` 必须为空（有未提交改动 → 拒绝 A，转 B）
2. 必须能拿到 `profile.run.test_command`（拿不到 → 拒绝 A）
3. 逐条应用 → 解析受影响测试（测试文件自身；PO 用 grep 类名/文件名反查）→ 跑测试
4. 失败 → **只回滚这一条**，保留已通过项，记录失败输出
5. 不执行 `git commit` / `git checkout` 覆盖用户改动

**B 类（逐条 diff 确认）**：
每条输出「问题 + 建议 diff + 影响面 + 验证命令」，用户 `y/n/skip/all` 逐条确认；
应用后立即跑受影响测试，失败回滚该条。

**C 类（只报告）**：S001（补断言需设计）、命名/目录（S060~S064）、S090、S093、
组件 PO、方法意图命名、用例拆分、文件/类重命名——给建议方向，不自动改。

### Step 6 复扫收敛
对改动文件重跑 boundary + style；最多 2 轮。error 未下降或出现新 A 项 → 停止并报告残留。

### Step 7 汇总
- 不写 `.claude/workflows/`、不改 `state.json`/dashboard
- 更新 `.claude/style_debt.md`（见模板）；向用户报告：本次修了什么、剩多少、下次优先哪类

## `.claude/style_debt.md` 模板

```markdown
# 测试代码规范欠账

> 最近扫描：<ISO 时间>｜范围：<全量 / 模块 / 文件>｜profile：<path>

## 汇总（与上次对比）
| 规则 | 级别 | 本次 | 上次 | 变化 |
|---|---|---|---|---|
| S001 无断言 | error | 12 | 15 | -3 |
| S002 assert 无失败信息 | error | 40 | 40 | 0 |
| S030 缺 docstring | warning | 8 | 8 | 0 |
| … | | | | |

error 合计 <n>（上次 <m>）｜warning 合计 <n>｜已豁免 <k>

## 明细（前 100 条，按文件排序）
- `test_case/<模块>/<文件>.py:12` [S002] assert 缺失败信息
- …

## 已豁免（需审核报告留痕）
- `<文件>:<行>` [S010] 原因：…
```

## 与工作流的关系

- 新增用例仍由**现有闸口**兜底：stage4c 边界自检（error>0 不得进阶段 5）、stage5 边界复检、
  录制 3c 收尾与 stage5 审核 ①。
- 本命令是**补充入口**：存量补扫、跨阶段复查、用户主动发起的规范治理。
- 与 `/tw:ui-test-case` 的分工：开发时用阶段 4 的 plan 表 + 4c 自检；本命令不替代 plan 审查，
  也不生成用例。
