# 阶段 5：本地验证（Android Airtest 域）

> 通用阶段注册表 tw/protocols/stage-registry.md §6.4。从磁盘重读 stage3/stage4，核实本轮代码及断言。

## 目标
用真实执行结果验证实现，保留首跑和修复记录。

## 前置输入
- stage3/4 产出（强制磁盘重读）；profile.run（设备连接/运行命令）；pitfalls.md

## 步骤
1. 环境就绪：设备已连接（adb devices / connect_device）；App 已装且版本对；
   图像模板与设备分辨率匹配（不匹配先 scale 或换设备）
2. 语法检查 → 单用例 → 全文件（命令从 profile.run 取）
3. 判定：
   | 结果 | 下一步 |
   |---|---|
   | PASSED | 连跑 3 次（图像识别更易 flaky）→ 阶段 6 |
   | 控件找不到 | dump 控件树对比 ID/text → 修 PO |
   | 图像识别失败 | 截图对比模板：UI 改版？阈值？分辨率？→ 重截模板或调阈值 |
   | 弹窗卡住 | 权限/vconsole/升级弹窗序列漏处理 → 补弹窗链 |
   | 数据问题 | 重造数/等同步/重启 App |
   | 设备掉线 | 重连 + 检查 USB/云设备配额 |
4. 探查-修复循环（≤7 轮）：每轮 dump 控件树 + 截图存档 → 对比分析 → 修 → 重跑单例。
   现场产物落 `page_cache/<slug>/`（位置见 `tw/protocols/dump-artifact-protocol.md`），
   与阶段 4 采集共用同一目录，**同一页不采第二次**。
   7 轮不过 → failed + 回拨 4 + /tw:ui-test-diagnosis
5. flaky 检查：图像类用例连跑 3 次；阈值边缘的进 quarantine 台账（stage6 §5）

## 产出要求
在 stage5_verify.log 记录运行目标、返回码、节点数、失败和未验证原因。

## 审查门判据
逐项核对覆盖与执行证据，缺结果时阻止进入后续阶段。

## 反模式
- ❌ 识别失败直接降阈值到 0.5 → ✅ 先查模板/分辨率根因
- ❌ 跑 1 次过就提 → ✅ 连跑 3 次
- ❌ 盲改 ID → ✅ 先 dump 控件树

## Exit Gate 输入
stage5_verify.log（命令/结果/3 次 flaky/截图与控件树引用）；
PASS→阶段 6；FAIL→failed+回拨 4；坑点回写检查
