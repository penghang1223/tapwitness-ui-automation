# 阶段 5：本地验证（Android Appium 域）

> 通用阶段注册表 tw/protocols/stage-registry.md §6.4。从磁盘重读 stage3/stage4，核实本轮代码及断言。

## 目标
用真实执行结果验证实现，保留首跑和修复记录。

## 前置输入
stage3/4 产出（强制磁盘重读）；profile.run（Grid/本地模式、设备池）；pitfalls.md

## 步骤
1. 环境就绪：
   - 本地模式：`adb devices` 有设备；base_appium 自动起 Appium Server + 原子锁
   - Grid 模式：GRID_HUB_URL 可达；Hub 有在线 Node
   - apk 版本与目标环境一致
2. 语法检查 → 单用例 → 全文件（命令从 profile.run 取）
3. 判定：
   | 结果 | 下一步 |
   |---|---|
   | PASSED | 连跑 3 次 → 阶段 6 |
   | 元素找不到 | dump 页面树对比 id/包名替换是否生效 → 修 PO |
   | InvalidSessionIdException | 会话崩 → 释放锁 + 重启 Appium/设备重跑 |
   | Activity 跳错 | 检查入口 Activity 与登录态 |
   | 数据问题 | 重造数/等同步 |
   | 锁占用卡死 | 查 ~/device_locks 僵尸锁（PID 已死）→ 自动回收或手动清 |
4. 探查-修复循环（≤7 轮）：每轮 uiautomator dump + 截图 + logcat 存档 → 对比 → 修 → 重跑单例。
   现场产物落 `page_cache/<slug>/`（位置见 `tw/protocols/dump-artifact-protocol.md`），
   与阶段 4 采集共用同一目录，**同一页不采第二次**。
   7 轮不过 → failed + 回拨 4 + /tw:ui-test-diagnosis
5. flaky：连跑 3 次；设备差异类 flaky 进 quarantine 台账（stage6）

## 产出要求
在 stage5_verify.log 记录运行目标、返回码、节点数、失败和未验证原因。

## 审查门判据
逐项核对覆盖与执行证据，缺结果时阻止进入后续阶段。

## 反模式
- ❌ 失败不释放锁就重跑 → ✅ 先 release_device_server_client
- ❌ 盲改 id → ✅ 先 dump 树确认包名替换后实际值
- ❌ 跑 1 次过就提 → ✅ 连跑 3 次

## Exit Gate 输入
stage5_verify.log（命令/模式/设备/结果/3 次 flaky/现场引用）；PASS→6；FAIL→failed+回拨 4
