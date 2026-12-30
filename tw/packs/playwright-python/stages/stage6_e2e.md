# 阶段 6：端到端集成（Playwright 域）

> 通用阶段注册表 tw/protocols/stage-registry.md §6.5。分开保留新增失败与隔离记录。

## 目标
从"单文件跑通"到"完整回归可用"：全量/相关套件在完整环境跑通 + 测试报告产出。

## 前置输入
- stage5_verify.log（必须 PASS）
- `profile.run.suite_command`（全量/套件命令）、`profile.run.env_switch`
- 域包内其余阶段文件（编排引用，pack 内相对路径）

## 步骤

### 1. 环境完整性确认
- 被测环境可达（profile.run 里的环境）
- 依赖就绪（离线环境检查 wheel 源/浏览器已装）
- 测试账号/数据有效（阶段 2 的数据在回归环境仍可见）

### 2. 执行回归
- 跑 suite_command（全量或本 feature 相关模块集）
- 记录：总数 / 通过 / 失败 / 跳过 / 耗时
- 有 Allure：`--alluredir` 收集结果；`allure serve` 或 `allure generate` 出报告

### 3. 失败分诊（不自己闷头修）
- 本 feature 新用例失败 → 回阶段 5 循环
- 存量用例被本次改动带挂 → 评估是代码影响还是 flaky，按 debug_playbook 分类，必要时 `/tw:ui-test-diagnosis`
- 环境性失败 → 记录并重跑确认

### 4. 产出与登记
- 报告链接/路径记入 stage6_e2e.md
- 若项目有 CI 登记机制（profile.external_sync），按配置触发

### 5. flaky 治理（quarantine 四步，回归后必做）

回归结果中出现"时过时不过"的用例，按四步治理（参考 box/flaky + quarantine 模式）：

1. **识别**：同一用例本次回归内先败后胜，或 --reruns 命中重跑才过 → 判 flaky
   （稳定失败不是 flaky，走阶段 5 诊断）
2. **标记**：`@pytest.mark.flaky`（项目 pytest.ini 需注册该 marker；全角冒号教训见 profile）
   **marker 未注册时不得在本阶段静默改 pytest.ini**——记为项目层待确认项（走 `/tw:env-setup` E3 或人工补注册），避免未知 marker 告警
3. **隔离**：flaky 组独立跑、**非阻塞**——不 gate 主回归结论；
   主报告注明"含 N 个隔离用例"
4. **台账**：记入 `.claude/workflows/flaky_ledger.md`：
   `| 用例 | 首次发现 | 复现频率 | 疑似根因 | 状态(隔离/修复中/已除标) |`
   **隔离不是放弃**：每次 E2E 过台账，修复一个除标一个

## 产出要求（stage6_e2e.md）
```markdown
# <feature> E2E 结果
环境 / 命令 / 结果统计 / 报告位置 / 失败分诊记录 / 遗留风险
```

## 审查门判据
新增失败先回本地验证，既有失败与隔离项需明确影响、责任和处置。

## Exit Gate 输入
- 产出物：stage6_e2e.md
- 坑点候选：环境依赖类（路由：项目层居多）
- bypass 说明：小改动类 feature 用户可选择 bypass 本阶段（reason 必填，审计留痕）
