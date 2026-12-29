# MCP 配置实现（ios-appium 域）

> 由元命令 `/tw:setup-mcp` 委托调用，不直接触发。

## 前置检查

### 0. iOS 前提与选型（先问清再配置）

- 平台前提：macOS + Xcode（mobile-mcp 的 iOS 支持依赖 WebDriverAgent 编译）
- 选型建议：
  - **模拟器**跑用例 → `mobile-mcp`（轻量，WDA 自动构建，零额外配置）
  - **真机**、或项目已有 Appium(XCUITest) server 常驻 → `appium-mcp`
    （复用现有 Appium 会话，免去 WDA 开发者签名）
- 用户未指定 type 且两种场景都沾 → 展示上述两条让用户选，**不默认代选**

### 1. 检测当前 `.mcp.json`

```bash
cat .mcp.json 2>/dev/null || echo "NOT_FOUND"
```

## 配置逻辑

### 情况 1：`.mcp.json` 不存在

创建新文件：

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

若用户指定 `appium-mcp` 或 `both`，追加对应配置。

### 情况 2：`.mcp.json` 已存在

读取现有配置，检查 `mcpServers` 中是否已有 `mobile-mcp` / `appium-mcp`：
- 已有 → 提示"已配置，跳过"
- 没有 → 追加配置（不覆盖已有）

## 配置模板

### mobile-mcp（模拟器推荐）

```json
{
  "mobile-mcp": {
    "command": "npx",
    "args": ["-y", "@mobilenext/mobile-mcp@latest"]
  }
}
```

真机使用 mobile-mcp 需额外完成 WDA 开发者签名与信任配置，成本高时改用 appium-mcp。

### appium-mcp（真机/已有 Appium 推荐）

```json
{
  "appium-mcp": {
    "command": "node",
    "args": ["/path/to/appium-mcp/index.js"],
    "env": {
      "APPIUM_HOST": "localhost",
      "APPIUM_PORT": "4723"
    }
  }
}
```

**注意**：appium-mcp 需要用户先安装 Appium 并克隆仓库，路径需用户手动修改；
`APPIUM_HOST/PORT` 与项目 profile.run 中探活的 Appium 地址保持一致。

### both（两者并存）

合并上述两个配置。

## 输出

配置完成后，输出配置内容：

```
✅ 已写入 .mcp.json
━━━━━━━━━━━━━━━━━━━━━━━━━━
{
  "mcpServers": {
    "mobile-mcp": {
      "command": "npx",
      "args": ["-y", "@mobilenext/mobile-mcp@latest"]
    }
  }
}
━━━━━━━━━━━━━━━━━━━━━━━━━━

⚠️ 请重启 Claude Code 使配置生效

重启后，/tw:dump-page 会优先走 MCP 方式（mobile_inspect）抓页面元素，
不再依赖接入运行中的测试会话。
```

## 验证

重启后，用户可测试：
1. 确保模拟器已启动：`xcrun simctl list devices | grep Booted`
   （真机/Appium 路线：确认 Appium server 探活通过）
2. 询问 AI："列出当前连接的设备"
3. AI 应自动调用 `mobile_list_devices`

## 参考文档

mobile-mcp 官方仓库（iOS 前提与真机 WDA 说明）：
https://github.com/mobile-mcp/mobile-mcp
