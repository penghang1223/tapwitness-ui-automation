---
name: feedback
description: >
  [TW 元 skill] 把本项目积累的域层待提交反馈（.claude/tw_feedback.md）整理成
  标准格式并提交给框架维护者，合入域包后全员共享。也用于手动补报使用中发现的
  插件问题/优化建议。触发：提交反馈 / 反哺插件 / 这个坑应该写进域包 / tw feedback。
---

# /tw:feedback — 域层反馈提交

> 域层坑点（换项目仍复现、换栈不复现）由 Exit Gate 自动累积在
> `.claude/tw_feedback.md`（状态=待提交）。本命令是它们进入域包的唯一正规出口。

## 步骤 0：去重检查（防止重复提交已吸收的反馈）

1. Read 本 plugin 的 `tw/protocols/feedback_absorbed.json`（已吸收反馈注册表）
2. Read `.claude/tw_feedback.md`
3. **逐条对比**：用「来源项目 + 来源 feature + 现象摘要」作为唯一键，检查 feedback 中是否有已被注册的条目
4. 已注册的条目 → 自动标记为 `已吸收@vX.Y.Z`（从注册表取版本号），从待提交列表中移除
5. 输出检查报告：
   ```
   📋 Feedback 去重检查
   ━━━━━━━━━━━━━━━━━━━━
   共 N 条反馈：
     - M 条已吸收（自动标记，不提交）
     - K 条待提交
   ```
6. 若全部已吸收 → 提示"无待提交反馈"，结束

## 步骤 1：收集

1. Read `.claude/tw_feedback.md`（不存在/全已提交 → 提示"无待提交反馈"，转步骤 3 手动模式）
2. 询问用户本次要提交哪些条目（默认全部待提交项）

## 步骤 2：整理成提交格式

```markdown
## TW 域包反馈（来源项目：<project_id>，<日期>）
目标域包：<pack_id>

| 日期 | 阶段 | 现象 | 根因 | 对策 | 适用平台 | 来源 feature |
（逐条，从 tw_feedback.md 提取）

补充说明：<用户口述的上下文，可选>
```

## 步骤 3：提交（按本机条件选择）

1. **本机有框架源码仓库**（维护者或 clone 过 tw-workflow 的人）：
   - 直接把条目合入 `tw/packs/<pack>/pitfalls.md`（或对应 stage/references 文件）
   - **保留来源字段**：tw_feedback.md 中的"来源 feature"列必须写入 pitfalls.md 的"来源项目"列（便于溯源）
   - **更新已吸收注册表**：将本次吸收的条目写入 `tw/protocols/feedback_absorbed.json`
   - 走正常发版：涨版本 + tag + push；tw_feedback.md 对应条目标 `已吸收(<version>)`
2. **Issue 通道**（普通用户，推荐；框架默认自动加载，无需项目配置）：
   - **通道解析顺序**：
     1. 项目 `.claude/project_profile.md` 的 `feedback_channel.issue_url`（项目级覆盖，可选）
     2. 本 plugin 的 `tw/protocols/feedback_channel.json` 的 `issue_url`（框架默认，自动加载）
     3. 两者都没有 → 转选项 3（maintainer 兜底）
   - 读 `issue_platform`（项目 profile 优先，否则用框架默认；`auto`/缺失时按 URL 识别——
     含 `/-/issues/new` 或 GitLab 域名 → `gitlab`；否则按 `github`，Bitbucket 兼容 github 参数）
   - **自动提交分支**（`auto_submit: true` 且 `issue_platform: gitlab`；
     取值项目 profile 优先、否则框架默认，默认 true）：
     - 读 `token_env`（项目 profile 优先，默认 `GITLAB_TOKEN`）指向的环境变量：
       为空 → **降级**到下面的「浏览器 + 剪贴板」流程，并提示
       `export GITLAB_TOKEN=<有 api 权限的 PAT>` 后重试可全自动提交
     - API 端点：优先用 `api_url`（项目 profile → 框架默认）；留空时由 `issue_url` 推导——
       `https://<host>/<group>/<project>/-/issues/new`
       → `https://<host>/api/v4/projects/<urlencode(group/project)>/issues`
     - 每条反馈单独 POST（标题 `[feedback] <pack_id> - <现象摘要>`，正文用步骤 2 内容）：
       ```bash
       curl --fail-with-body --request POST \
         --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
         --data-urlencode "title=<标题>" \
         --data-urlencode "description=<正文>" \
         --data-urlencode "labels=feedback" \
         "<api_url>"
       ```
     - 从响应 JSON 取 `iid` / `web_url`，把 `.claude/tw_feedback.md` 对应条目改为
       `已提交(Issue,<日期>)` 并附链接
     - 多条之间间隔 ≥1 秒；**全程不打开浏览器**
     - 失败处理：401/403 → 停止并提示检查 token 与项目 Issue 权限；
       400 → 去掉 `labels` 参数重试 1 次（标签不存在时常见）；
       仍失败或网络超时 → 把标题+正文存 `.claude/tw_feedback_pending.md`，
       不丢数据，最后统一报告
     - 成功后回复：`已提交 N 条反馈：<web_url...>`
     - 其他平台（`github` / `bitbucket`）暂不支持自动提交 → 走下面的浏览器流程
   - **未启用自动提交时**（项目设 `auto_submit: false`、非 gitlab 平台或 token 缺失）：
     把步骤 2 的内容 urlencode，按平台预填并打开浏览器：
     - `gitlab`：`<issue_url>?issue%5Btitle%5D=<encoded_title>&issue%5Bdescription%5D=<encoded_body>`
       （解码后即 `issue[title]=...&issue[description]=...`）
     - `github` / `bitbucket`：`<issue_url>?title=<encoded_title>&description=<encoded_body>`
     - **自动打开浏览器**：
       - macOS: `open "<url>"`
       - Windows: `start "" "<url>"`
       - Linux: `xdg-open "<url>"`
     - **同时把步骤 2 原文复制到剪贴板**（预填因平台或 URL 长度限制失效时直接粘贴）：
       - macOS: `printf '%s' "<内容>" | pbcopy`
       - Windows: `printf '%s' "<内容>" | clip`
       - Linux: `printf '%s' "<内容>" | xclip -selection clipboard`（无 xclip 用 `xsel -b`）
   - 条目标 `已提交(Issue,<日期>)`
3. **项目 profile 配置了 feedback_channel.maintainer**（钉钉/邮件兜底）：
   - 读 `feedback_channel.maintainer.dingtalk` 或 `.email`
   - 提示用户："请将步骤 2 内容发送给维护者：<dingtalk/email>"
   - 条目标 `已提交(外部,<日期>)`
4. **以上都没有**（插件版本过旧，缺 `tw/protocols/feedback_channel.json`，且项目未配通道）：
   - 提示用户升级插件（`claude plugin update tw@tw-marketplace`），或手动联系维护者（钉钉/邮件）
   - 条目标 `已提交(外部,<日期>)`

## 步骤 4：收尾

- 更新 `.claude/tw_feedback.md` 条目状态
- 提示用户：维护者发版后 `claude plugin update tw@tw-marketplace` + 重开会话生效
- 提示：下次执行 `/tw:feedback` 时会自动检测已吸收的条目并标记

## 反馈文件状态值规范

`.claude/tw_feedback.md` 中每条反馈的状态字段：

| 状态值 | 含义 |
|---|---|
| `待提交` | 新发现的坑点，尚未提交 |
| `已提交(Issue,<日期>)` | 已通过 Issue 提交 |
| `已提交(外部,<日期>)` | 已通过钉钉/邮件提交 |
| `已吸收@vX.Y.Z` | 已被框架吸收并发版（由步骤 0 自动标记） |
| `非域层(<原因>)` | 判定为项目层坑点，路由到 profile |

## 手动模式（无自动累积时）

用户口述问题 → 按三层尺子判定是否域层：
- 是域层 → 走步骤 0-4
- 项目层 → 提示改写 profile 坑点表（Exit Gate 也会自动做）
- 框架 bug/功能建议 → 同样整理成反馈提交（目标写"框架本体"而非域包）

## 反模式

- ❌ 直接改 plugin 缓存目录里的 pack 文件 → ✅ 走本命令（缓存升级即丢）
- ❌ 域层坑点只记在项目 profile → ✅ 域层必须进待提交队列，让全员受益
- ❌ 重复提交已吸收的反馈 → ✅ 步骤 0 自动去重
