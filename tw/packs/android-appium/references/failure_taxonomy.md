# 失败诊断分类（Android Appium 域特化，/tw:ui-test-diagnosis 引用）

| 类别 | Appium 典型信号 | 处置方向 |
|---|---|---|
| 真实 bug | dump/截图证实违反业务规则 | 报 bug，脚本不改 |
| Flaky 脚本 | 等待竞态、toast 时序、设备性能波动 | 修等待；quarantine 台账 |
| 环境问题 | InvalidSessionIdException、Appium 起不来、Grid Node 掉线、adb 授权、设备锁僵尸 | 释放锁/重启服务/重连；logcat 留证 |
| 数据问题 | 账号角色差异、环境数据不同步 | 核对角色/重造数/重启 App |
| 断言设计问题 | 断言含环境包名、Activity 假设错 | 回阶段 3 修订 |

## 排查顺序
截图+current_activity 看实际状态 → uiautomator 树看 id（含包名替换后值）→
logcat 看崩溃 → 独立小脚本验证 → 分析完再改。

## 设备维度信号
某台设备独败 → 设备个体问题（分辨率/系统版本/性能），标记设备维度，不修脚本。
