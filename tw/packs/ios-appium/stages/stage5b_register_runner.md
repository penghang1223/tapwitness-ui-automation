# 阶段 5 子步骤：注册到统一运行入口（iOS Appium 域）

> 阶段 5 PASS 后由 Exit Gate 自动执行；项目无此机制时（profile 未配
> runner_registry）跳过并标注。

## 目的
把新测试文件注册进项目统一 runner（如 run_portal_with_data.py），
使其进入日常/CI 套件。

## 步骤
1. 从 `@allure.feature("<模块名>")` 取模块分组
2. 分组→插入位置的映射从 **profile 的 runner_module_mapping** 读（项目事实，不进域包）
3. 查重：已注册则跳过
4. 插入注册行，保持既有分组顺序
5. 在 stage5_verify.log 标注注册结果

## 反模式
- ❌ 硬编码映射表进域包 → ✅ 读 profile（映射是项目事实）
- ❌ 注册后不跑一次套件冒烟 → ✅ 至少跑该文件确认 runner 调用正常
