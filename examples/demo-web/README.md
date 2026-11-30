# Playwright Web 示例

此示例使用本地 HTML 页面和虚构的演示账号，覆盖登录成功、失败与退出。测试使用 Python 标准库 `unittest` 和 Playwright，不依赖被测服务。

在本目录运行：

```bash
python3 -m pip install playwright
python3 -m playwright install chromium
python3 -m unittest discover -s tests -v
```

如已有兼容的浏览器，可设置 `TW_BROWSER_EXECUTABLE` 指向可执行文件；默认使用 Playwright 安装的 Chromium。浏览器和 Playwright 的版本应匹配。

`.claude/project_profile.md` 是手写示例，使用 TapWitness 前需将 `run.base_url` 替换为本机 `index.html` 的 file URL。可运行 `python3 -c "from pathlib import Path; print(Path('index.html').resolve().as_uri())"` 获取该值。

本示例直接运行测试，尚未作为完整的 8 阶段或录制工作流交互验收。角色和标签定位方式参考 [Playwright 官方文档](https://playwright.dev/python/docs/locators)。
