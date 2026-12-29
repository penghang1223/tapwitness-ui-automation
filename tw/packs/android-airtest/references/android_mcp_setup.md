# Android MCP 工具配置指南

> 配置 MCP 后，AI 可自动 dump 页面元素，无需手动执行 adb 命令。

## 方式 1：mobile-mcp（推荐，轻量）

### 特点
- 安装简单，无需额外依赖
- 启动快，适合快速迭代
- 支持 Android + iOS

### 安装

**方式 A：命令行一键添加**
```bash
claude mcp add mobile-mcp -- npx -y @mobilenext/mobile-mcp@latest
```

**方式 B：手动配置 `.mcp.json`**

在项目根目录创建 `.mcp.json`：
```json
{
  "mcpServers": {
    "mobile-mcp": {
      "command": "npx",
      "args": ["-y", "@mobilenext/mobile-mcp@latest"]
    }
  }
}
```

### 使用
```bash
# 确保设备已连接
adb devices

# Claude Code 会自动调用 MCP 工具
# 或手动测试：
npx -y @mobilenext/mobile-mcp@latest
```

### 核心工具
| 工具 | 功能 | 对标 Playwright |
|---|---|---|
| `mobile_inspect` | 获取 UI 层级 | `browser_snapshot` |
| `mobile_screenshot` | 截图 | `browser_take_screenshot` |
| `mobile_tap` | 点击 | `browser_click` |
| `mobile_type` | 输入 | `browser_type` |
| `mobile_swipe` | 滑动 | - |
| `mobile_list_devices` | 列出设备 | - |

---

## 方式 2：appium-mcp（复杂场景）

### 特点
- 基于成熟的 Appium 框架
- 功能更全面
- 适合已有 Appium 项目

### 前置条件
1. 安装 Appium：`npm install -g appium`
2. 启动 Appium 服务器：`appium`

### 安装

**克隆仓库**：
```bash
git clone https://github.com/appium/appium-mcp.git
cd appium-mcp
npm install
```

**配置 `.mcp.json`**：
```json
{
  "mcpServers": {
    "appium-mcp": {
      "command": "node",
      "args": ["/path/to/appium-mcp/index.js"],
      "env": {
        "APPIUM_HOST": "localhost",
        "APPIUM_PORT": "4723"
      }
    }
  }
}
```

### 核心工具
| 工具 | 功能 |
|---|---|
| `mobile_get_screen` | 获取屏幕信息和 UI 层级 |
| `mobile_tap` | 点击 |
| `mobile_type` | 输入 |
| `mobile_screenshot` | 截图 |

---

## 方式 3：两者并存

```json
{
  "mcpServers": {
    "mobile-mcp": {
      "command": "npx",
      "args": ["-y", "@mobilenext/mobile-mcp@latest"]
    },
    "appium-mcp": {
      "command": "node",
      "args": ["/path/to/appium-mcp/index.js"]
    }
  }
}
```

**使用策略**：
- stage4 快速查看元素 → mobile-mcp（轻量）
- 复杂测试流程 → appium-mcp（功能全面）

---

## 验证配置

配置完成后，重启 Claude Code，然后：

1. 确保设备已连接：`adb devices`
2. 在 Claude Code 中询问："列出当前连接的设备"
3. AI 应自动调用 `mobile_list_devices` 或 `mobile_get_screen`

---

## 降级方案

若 MCP 未配置，stage4 会提示手动 dump：

```bash
adb shell uiautomator dump /sdcard/ui.xml && adb pull /sdcard/ui.xml .
```
