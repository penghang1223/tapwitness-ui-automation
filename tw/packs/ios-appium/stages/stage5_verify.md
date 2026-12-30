# 阶段 5：本地验证（iOS Appium 域）

> 通用阶段注册表 tw/protocols/stage-registry.md §6.4。从磁盘重读 stage3/stage4，核实本轮代码及断言。

## 目标
真跑验证。失败时走探查-修复循环（dump DOM → 修定位符 → 重跑，≤7 轮）。

## 前置输入
- stage3/stage4 产出（**强制磁盘重读**）
- `profile.run`（命令/环境启动方式）；坑点表 + 本域 pitfalls.md

## 步骤

### 1. 环境就绪
- Appium Server 在跑（profile.run 里的启动命令；状态接口探活）
- 模拟器已启动（profile.run.device）
- 数据就绪（阶段 2 验证过 App 端可见；旧数据先重造）

### 2. 语法检查 → 单用例 → 全文件
命令从 profile.run.test_command 取；先单个用例跑通再全文件。

### 3. 判定
| 结果 | 下一步 |
|---|---|
| PASSED | 连跑 3 次确认不 flaky → 阶段 6 |
| 断言失败 | 看截图确认页面 → 修码或回阶段 3 修断言 |
| 元素找不到 | **先 dump/Inspector 看实际页面，不盲改** |
| 登录/手势失败 | 查 pitfalls（Memory Leak 弹窗/手势时序） |
| 数据问题 | 重造数/核对配置 |
| Session 挂 | 重启模拟器 + Appium |

### 4. 探查-修复循环（定位符/结构类失败，≤7 轮）
每轮：截图 + `driver.page_source` 存 XML → 对比实际 DOM 与预期定位符
（存在？name/label？enabled/visible？ScrollView 内需 swipe？父级层级？）→
修 page_objects → 重跑失败单例。
现场产物落 `page_cache/<slug>/`（位置见 `tw/protocols/dump-artifact-protocol.md`），
与阶段 4 采集共用同一目录，**同一页不采第二次**。
7 轮不过 → status=failed，current_stage 回拨 4，转 `/tw:ui-test-diagnosis`，保留 7 轮 dump。

### 5. 调试效率规则
单字段调试超 2 次失败即暂停：看截图 → 看 page source 实际值 → Inspector 实时看 →
写独立小脚本 30 秒验证 → 分析完再改。禁盲试 5+ 种方法。

### 6. flaky 检查
连跑 3 次全过才进阶段 6。

## 产出要求
在 stage5_verify.log 记录运行目标、返回码、节点数、失败和未验证原因。

## 审查门判据
逐项核对覆盖与执行证据，缺结果时阻止进入后续阶段。

## 反模式
- ❌ 盲改定位符跑完整测试 → ✅ 先 dump 再改
- ❌ 跑 1 次过就提 → ✅ 连跑 3 次
- ❌ 失败直接加 retry → ✅ 先看截图找根因

## Exit Gate 输入
- 产出物：stage5_verify.log（命令/结果/flaky 3 次/截图引用）
- PASS → 执行 substeps（stage5b 注册 runner）+ 外部同步按 profile.external_sync
- FAIL → failed + 回拨 4 + 诊断提示
- 坑点回写检查：无新增也显式标注
