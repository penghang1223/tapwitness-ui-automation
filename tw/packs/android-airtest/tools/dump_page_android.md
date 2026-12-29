# dump-page 实现（android-airtest 域）

## 落盘位置（所有方式通用，先读）

产物一律写 `page_cache/<slug>/`——**具体根目录与文件名以
`tw/protocols/dump-artifact-protocol.md` 为准**（本域：`ui.xml` + `screenshot.png`）。
下文用 `OUT` 指代该目录，**不要写裸文件名**（裸名会落到当前工作目录，阶段 4/5 引用不到）。

```
OUT = .claude/workflows/<feature>/page_cache/<slug>     # 录制工作流换成 .claude/record-workflows/
```

## 方式 0：控件树 + 截图（首选）
```bash
mkdir -p <OUT>
adb shell uiautomator dump /sdcard/ui.xml && adb pull /sdcard/ui.xml <OUT>/ui.xml
adb exec-out screencap -p > <OUT>/screenshot.png
```
分析 XML：原生控件 node（resource-id/text/bounds）；**H5 区域在树里是单个 WebView 节点**
（内部拿不到 → 标记需图像模式）。

## 方式 1：运行时 Poco 探测
```python
poco.agent.hierarchy.dump()   # 或 poco("xxx").get_name()/get_bounds()
```
配合 Airtest IDE（AirtestIDE）可视化看树与录制定位。

## 方式 2：图像模板截取
从 screencap 按 1080×2244 基准裁目标区域存模板；命名带页面/元素语义；
登记进模板台账（stage8 核对用）。

## 输出约定
- ui.xml + 截图 + H5/原生分区说明 + 可用 ID/text 清单 + 需图像兜底清单
- 落 `page_cache/<slug>/`（见 `tw/protocols/dump-artifact-protocol.md`），**不进 git**；
  **模板例外**——图像模板进项目资源目录，不受本协议约束（它有独立台账）
