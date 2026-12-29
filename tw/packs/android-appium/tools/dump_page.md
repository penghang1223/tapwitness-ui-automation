# dump-page 实现（android-appium 域）

## 落盘位置（所有方式通用，先读）

产物一律写 `page_cache/<slug>/`——**具体根目录与文件名以
`tw/protocols/dump-artifact-protocol.md` 为准**（本域：`ui.xml` + `screenshot.png`）。
下文用 `OUT` 指代该目录，**不要写裸文件名**（裸名会落到当前工作目录，阶段 4/5 引用不到）。

```
OUT = .claude/workflows/<feature>/page_cache/<slug>     # 录制工作流换成 .claude/record-workflows/
```

## 方式 0：uiautomator dump + 截图（首选）
```bash
mkdir -p <OUT>
adb -s <device> shell uiautomator dump /sdcard/ui.xml && adb pull /sdcard/ui.xml <OUT>/ui.xml
adb -s <device> exec-out screencap -p > <OUT>/screenshot.png
```
分析：resource-id（注意当前环境实际包名 vs 默认 uat 包名）/ text / class / bounds；
标记无 id 仅文本可定位的元素。

## 方式 1：运行时 driver.page_source
```python
open("<OUT>/ui.xml", "w", encoding="utf-8").write(driver.page_source)
driver.save_screenshot("<OUT>/screenshot.png")
```
失败现场必带 `driver.current_activity` 记录（Activity 链排查用）。

## 方式 2：Appium Inspector
实时看元素属性（resource-id/name/enabled），复制 id 值不手打。

## 输出约定
- ui.xml + 截图 + current_activity + 元素清单（id/文本/是否需包名替换）
- 落 `page_cache/<slug>/`（见 `tw/protocols/dump-artifact-protocol.md`），**不进 git**
