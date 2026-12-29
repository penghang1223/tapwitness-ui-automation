# iOS Appium 域级坑点库

> 判据：换同栈项目仍复现、换栈不复现。项目专属（账号/号段/弹窗名等）在 profile。

| 日期 | 来源 | 现象 | 根因 | 对策 | 平台 | 来源项目 |
|------|------|------|------|------|------|---------|
| 2026-08-20 | iOS 存量 skill 迁移 | 手势绘制后不被识别 | iPad W3C touch 时序敏感 | pointer_down 后 pause(1.0)、点间 0.5、release 前 0.5、perform 后 2s | ios | - |
| 2026-08-20 | 迁移 | 手势界面操作失败 | 调试弹窗（Memory Leak 类）遮挡 | 关键操作前循环关弹窗 | ios-uat | - |
| 2026-08-20 | 迁移 | 三点菜单点不中 | 用了左边缘坐标 | 取按钮中心点（x+width//2）；超可视区先 scroll | ios | - |
| 2026-08-20 | 迁移 | 元素名带空格定位失败 | 实际 name 与界面文案空格不一致 | 定位工具探测后复制粘贴 | ios | - |
| 2026-08-20 | 迁移 | mobile: swipe 带坐标报错 | 该 API 只接受 direction | 用基类 swipe_screen / driver.swipe | ios | - |
| 2026-08-20 | 迁移 | scrollIntoView 抛 NotImplementedError | WebView 不支持 | 禁；用 swipe + Cell 索引 | ios-webview | - |
| 2026-08-20 | 迁移 | get_attribute('y') 返回 None | XCUITest 无位置属性 | element.rect['y'] | ios | - |
| 2026-08-20 | 迁移 | hide_keyboard 后页面重排 | iOS 键盘收起触发布局变化 | 禁 hide_keyboard；back/点空白 | ios | - |
| 2026-08-20 | 迁移 | 点"应用"后找不到入口 | WebView 应用列表加载延迟 | 点击后 sleep(3)（唯一合法 sleep 场景之一）+ swipe 查找 | ios-webview | - |
| 2026-08-20 | 迁移 | 连续测试间登录失败 | terminate/activate 后 App 未稳定 | login 前 sleep(3)；teardown 回主页 | ios |
| 2026-08-20 | 迁移 | 造数后 App 列表无新数据 | 后端→App 同步延迟 | 等 10-30s 或重启 App；跑前确认可见 | ios |
| 2026-08-20 | 迁移 | enabled=false 点击报 NotEnabled | 按钮初始禁用 | wait_element_clickable 等 enabled | ios |
| 2026-08-20 | 迁移 | enabled=true 但点击无反应 | 被遮挡/坐标偏移 | mobile: tap {"element": el} 强制点击（不推荐首选） | ios |
| 2026-08-20 | 迁移 | 滑动后坐标去重失效 | 滑动改变所有元素坐标 | 用 Cell 索引等 DOM 稳定节点去重 | ios |
| 2026-11-02 | 吸收（mobile-demo） | WebView 下拉弹层里的选项是无 name 的 Button，文本在**兄弟** StaticText 上；`Button[contains(StaticText)]` 时父子/兄弟关系不稳定，单一 XPath 必挂 | 兄弟结构下文本不在按钮子树内 | 三级降级定位：① `Button[.//StaticText[@name='X']]`（包含关系成立时）② **y 对齐法**：取 label 中心 y，找 ±25pt 内的无名 Button ③ 兜底 `driver.tap([(中心坐标)])`；每级操作后等 2.5s 重绘并关调试弹窗 | ios-webview | mobile-demo |
| 2026-11-02 | 吸收 | 判定「是否在创建页」用 Return 按钮或页面标题都会误判——列表页也有 Return，列表行内也含标题文案 | 用了两个页面共有的元素做标志 | 用**创建页独有元素**做 OR 判定（只在该页存在的控件 OR 独有文案），不要用导航栏/标题 | ios | mobile-demo |
| 2026-11-02 | 吸收 | `page_source` 里同名 TextView 出现两份（WebView 渲染克隆），`find_elements()[0]` 可能取到隐藏那份，`send_keys` 落空 | 克隆节点在 DOM 中的顺序不代表可见性 | 先 `is_displayed()` 过滤，再取第一个 | ios-webview | mobile-demo |
| 2026-11-02 | 吸收 | `following::` 轴会「跨行」：本行状态值没列全时轴继续往后走，抓到下一行的同名按钮；点进去后 40s 超时才报「目标页没出现」，错误信息指不到病根 | XPath 轴不感知行/列表边界 | 把本行**所有可能的状态值**枚举进谓词，再加 `[1]` 停在本行；「点完进了错误页面」先怀疑跨行命中 | ios | mobile-demo |
| 2026-11-02 | 吸收 | 列表页与弹出菜单存在同名元素，`ACCESSIBILITY_ID` 命中的是 visible=false 的列表项 | 同名 + 隐藏副本，无障碍 id 不判可见性 | 弹层元素用 `XPath + @visible='true'` 过滤 | ios | mobile-demo |
| 2026-11-02 | 吸收 | Cell 索引遍历用过期引用（滑动后 stale），或大幅滑动跳过边缘 Cell | 滑动/重绘后元素树重建，引用失效 | 每次循环**重新获取 cells**；小幅滚动（约 200px）；Cell 内用相对 XPath 定位 | ios | mobile-demo |
| 2026-11-02 | 吸收 | UAT 环境点登录后 80+ 秒才出现手势页，代码固定等 5 秒 → 误报「登录失败」（模拟器和 App 实际都正常） | 等待阈值按本地环境假设 | 等待阈值按**最慢环境**（UAT/CI）定（如 90s）；超时提示要区分「功能失败」与「等待不足」；「元素/页面存在却超时」先查阈值与环境延迟 | ios | mobile-demo |
