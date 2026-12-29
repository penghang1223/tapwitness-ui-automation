# Playwright 失败调试手册（域包参考，/tw:ui-test-diagnosis 与阶段 5 共用）

## 第一步：按报错分类

| 错误类型 | 典型报错 | 常见原因 |
|---|---|---|
| 元素找不到 | TimeoutError / waiting for locator | 定位符过期、页面结构变化、iframe 未加载/缺前缀 |
| 操作失败 | not interactable / intercepted | 元素被遮挡（弹窗/loading）、未渲染完成 |
| 断言失败 | AssertionError | 业务变化、期望值错误、异步数据未就绪、表格截断 |
| 登录失败 | 登录步骤报错 | 凭据失效、登录态缓存过期、验证码机制变化 |
| 环境问题 | 连接超时/页面空白/依赖缺失 | 环境不可用、网络、浏览器未装、离线依赖 |

## 第二步：针对性排查

### 元素定位失败（最高频）
1. 用 `/tw:dump-page` 抓当前 DOM 对比定位符
2. iframe 检查（多数定位失败的根因）：元素在不在 iframe 内？定位符前缀对吗？多个 iframe 命中哪个？
3. 文本定位：页面上文字有无空格/换行差异（`exact=True` 敏感性）
4. 动态属性：是否依赖了动态 id/class
5. **Element UI / Vue 项目**：查 `references/element_ui_patterns.md`（对话框 wrapper 遮挡、el-select readonly/role、下拉残留、操作列"更多"菜单、严格模式多元素冲突）
6. **中文文本命中 0、但同元素的 ASCII 子串（示例编号/编号）命中 1** → 先怀疑**自己传的中文是错的**（从控制台乱码转录的典型后果：`汪小样` 抄成 `洪小样`），别再继续调定位符；取值改为从数据源查（详见 pitfalls.md「乱码转录致错字」）

### 断言失败
1. 打印实际值：`print(f"DEBUG: 实际={result!r}")`
2. 异步未就绪 → 断言前补 wait_for（而不是加 sleep 碰运气）
3. 表格截断 → 改断言详情/DB 路由
4. 期望值本身错 → 回阶段 3 修订断言清单，不硬改

### 登录/鉴权失败
1. 凭据有效性（profile 数据层的账号来源）
2. 登录态缓存（storage_state）是否过期
3. 验证码绕过机制是否失效（JWT/token 类）

### Flaky 判定
- 同一用例跑 3 次：时过时不过 → flaky（修等待/重试策略）；稳定失败 → 定位符/逻辑问题
- 处置参考 pitfalls.md「--reruns 与重试装饰器叠加」

**⚠️ 多步表单 / SPA 页面禁用方法级重试装饰器**（重试带 `page.reload()` 时）：
`reload()` 会丢失当前 hash 路由与**全部已填表单状态** → ①重试必然失败 ②失败原因变成
误导性的「元素找不到」（而非原错误）③**conftest 自动保存的失败现场被冲成首页**——
现场是定位符类问题的第一证据源，被覆盖后排查方向会被带偏整轮。
判据：**「这个方法依赖此前步骤建立的状态吗？」依赖 → 不能方法级重试**，
重试交给 `--reruns`（整条用例从登录重跑，状态正确、现场只留最后一次）。

**🔍 flaky 首查项：即时查询 API 是否被当成"等待"用**

动手改等待策略**之前**，先 grep 这三个模式——这是 flaky 最高频的假象来源：

```bash
grep -rn "is_visible(\s*timeout\|is_hidden(\s*timeout\|\.count()\s*==\|is_enabled(\s*timeout" <测试目录>
```

`is_visible()` / `is_hidden()` / `is_enabled()` / `count()` 等**即时查询 API
一律不接受超时等待**，只做单次求值立即返回（Playwright 源码里 `isVisible` 的
RPC 超时被硬编码为 `kNoTimeout`，签名上的 `timeout` 参数**会被忽略**）。
误用后果分两类：

| 误用位置 | 后果 |
|---|---|
| 主断言（如 `assert page.locator(...).is_visible(timeout=8000)`） | 变成**瞬时读数**——提示/校验晚到即**假失败** |
| 清理守卫（如 `if not el.is_visible(timeout=5000): return`） | 静默返回 False 而**跳过清理**，残留数据污染后续用例 |

修法：等待一律走 `expect(...)` 或 `wait_for(state=...)`；禁用
`is_visible(timeout=)` 表达等待。详见 pitfalls.md「is_visible 的 timeout 被忽略」。

## 第三步：验证修复
- 只跑失败用例快速验证（命令从 profile.run.test_command）
- 有头模式观察：加 `--headed`（项目支持时）或 headless=False
- 通过后跑整个文件确认无连带影响

## 调试检查清单
- [ ] trace/截图/DOM 现场已留存？
- [ ] 失败分类有证据支撑？
- [ ] 修复针对根因不是绕过（放宽断言/加 sleep）？
- [ ] 修复后整文件回归通过？
- [ ] 确认的坑已进回写候选（域级/项目级）？
