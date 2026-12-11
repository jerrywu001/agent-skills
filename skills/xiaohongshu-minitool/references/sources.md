# 来源、时效和更新

## 权威顺序

1. 用户当前任务/宿主与项目规则，以及当前实际上传页的完整开发口令。
2. [小红书小工具在线文档](https://miniapp-sandbox.xiaohongshu.com/minitool/doc)与口令指定的当前官方Skill/对应引用和审计器。
3. 当前账号的实际开放情况、发布配置与客户端结果（只在获准范围查询），处理文档与运行差异。
4. 本包带日期的能力地图与SDK归纳，仅作索引/离线兜底，不替代[官方原文](https://miniapp-sandbox.xiaohongshu.com/minitool/doc)。

能力归纳依据2026-11-19更新的参考版本；`source.json` 记录来源与分发边界，公开包不附官方全文或旧抓取文件的哈希。每次任务应重新获取文档，运行结果中的URL、UTC时间和哈希才对应那次输入。不要把本包版本1.0.0当官方开发Skill版本。

## 每个新任务

- 研究能力：重新取文档相关节，记录URL与时间即可；不因此索要账户口令、开管理授权或上传工具。
- 创建/适配/上传：还需**当次上传页完整口令**。使用用户提供的口令，或只读已获准任务页；缺失时不复用历史版本URL。
- 官方归档：核验真实来源、HTTPS、预期名称/大小/哈希（若官方提供）。本地计算SHA用于固定本次输入，不能凭SHA自行证明官方真实性。先安全解包再完整审读，不盲执行归档脚本。
- 不把下载包解到本通用Skill目录，不改写上游官方Skill，不自动更新全局工具/安装依赖/开启服务。
- 若官方规则/上传口令/实际能力相互冲突，先记录具体证据和受影响点；需向用户/平台确认，不能悄悄选更宽松规则。

## 脚本用法

```sh
python3 <skill-dir>/scripts/fetch_official_docs.py --output-dir <workspace>/evidence
python3 <skill-dir>/scripts/fetch_official_docs.py --from-html <saved-public-doc.html> --output-dir <workspace>/evidence
```

输出新的取证子目录：`official.html`、`official.md`、`source.json`。只取固定公开官方URL；不带账号Cookie/token。辅助HTML解析保留标题/代码/链接/表格，但不保证和页面排版逐字一致；不确定的参数对照原HTML或浏览器。`--from-html`标为本地来源，不声称实时在线。

抓取失败时：不关闭TLS验证、不改代理/DNS/浏览器安全、不绕过SSRF限制；可用用户现有授权浏览器读取公开页或请用户提供原文。使用自己保存的旧文档须说清日期及未复核项，涉及关键变化时停止交付平台合规包。

## 安装与宿主

便携目录包含`SKILL.md`，目录名与frontmatter一致。按当前客户端规则安装完整目录，例如客户端支持时放入 `~/.agents/skills/xiaohongshu-minitool/`。加载/重载及显式调用语法以当前客户端为准；不擅自改其配置或创建同步链接。
