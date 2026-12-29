# MCP 配置实现（android-airtest 域）

> 由元命令 `/tw:setup-mcp` 委托调用，不直接触发。

## 前置检查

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

### mobile-mcp（推荐）

```json
{
  "mobile-mcp": {
    "command": "npx",
    "args": ["-y", "@mobilenext/mobile-mcp@latest"]
  }
}
```

### appium-mcp（复杂场景）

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

**注意**：appium-mcp 需要用户先安装 Appium 并克隆仓库，路径需用户手动修改。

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

重启后，AI 在 stage4 会自动调用 mobile_inspect 获取页面元素。
```

## 验证

重启后，用户可测试：
1. 确保设备已连接：`adb devices`
2. 询问 AI："列出当前连接的设备"
3. AI 应自动调用 `mobile_list_devices`

## 参考文档

详细配置说明见 `references/android_mcp_setup.md`。
