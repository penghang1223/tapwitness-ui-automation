# Android Appium 域级坑点库

> 换同栈项目仍复现、换栈不复现。项目专属（设备池/Grid 地址/apk 路径/账号）在 profile。
> 首版自 demo_web 分支 base_appium/base_page 提炼，随使用增厚。

| 日期 | 来源 | 现象 | 根因 | 对策 | 平台 | 来源项目 |
|------|------|------|------|------|------|---------|
| 2026-08-21 | demo_web 提炼 | SIT 环境定位全挂 | 定位符包名写死 uat | 默认 uat + _resolve_locator 运行时替换 | android-appium | - |
| 2026-08-21 | demo_web 提炼 | 并发跑两 worker 抢同一设备 | Grid 3 Hub 乐观路由不互斥 | 客户端原子锁 ~/device_locks（O_CREAT\|O_EXCL）必备 | android-appium | - |
| 2026-08-21 | demo_web 提炼 | 设备被"占用"但无人跑 | worker 崩溃留僵尸锁 | 锁内写 PID + psutil 检测自动回收 | android-appium | - |
| 2026-08-21 | demo_web 提炼 | InvalidSessionIdException | App 崩/Appium 会话死 | 释放锁后重启 Appium/设备再跑 | android-appium | - |
| 2026-08-21 | demo_web 提炼 | 等待时间忽快忽慢不可控 | 隐式+显式等待叠加 | 只用 WebDriverWait+EC | android-appium | - |
| 2026-08-21 | demo_web 提炼 | 跳转后操作错页面 | Activity 未落地就操作 | 先等 current_activity 符合预期 | android-appium | - |
| 2026-08-21 | demo_web 提炼 | 装错环境包 | apk 按环境分（DEMO_SIT/UAT） | 跑前核对 installed 版本与目标环境 | android-appium | - |
| 2026-08-21 | demo_web 提炼 | 跨端用例点错同名按钮 | 司机端/设备端 PO 混用 | app_pages 按端分目录，PO 不跨端 | android-appium | - |
| 2026-08-21 | demo_web 提炼 | 同设备独败 | 设备个体差异（分辨率/系统版本） | 标记设备维度，不修脚本 | android-appium |
