<!--
GitLab Issue 模板：由 /tw:feedback 提交的域层坑点。
GitLab 以文件名作为模板名（下拉里显示为 feedback），不支持 GitHub 的 name/about/labels front matter；
需要标签时请先在项目「管理 → 标签」中创建 feedback、各 pack_id 标签，再手动添加或使用下方快捷指令。
-->

## 来源项目

<project_id>（<日期>）

## 目标域包

<pack_id>（框架本体问题填「框架本体」）

## 坑点列表

| 日期 | 阶段 | 现象 | 根因 | 对策 | 适用平台 | 来源 feature |
|---|---|---|---|---|---|---|
（由 `/tw:feedback` 自动填充；手动提交时逐条填写）

## 补充说明

（可选：上下文、复现步骤、截图链接等）

## 判定依据

- [ ] 换一个同技术栈的项目，它还会出现吗？是
- [ ] 换一个技术栈（如 iOS 换 Web），它还会出现吗？否
- [ ] 它是业务语义/流程规则吗？否（域层坑点应满足前两问）

---

**提交后**：维护者会合入 `tw/packs/<pack>/pitfalls.md`，发版后全员共享。
发版后运行 `claude plugin update tw@tw-marketplace` + 重开会话生效。
