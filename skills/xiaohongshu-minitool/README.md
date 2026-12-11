# 小红书小工具通用技能包

用于小红书小工具的能力研究、需求判断、开发/适配、SDK接入、兼容/产物检查与发布交接。不是账号运营/爬取工具，也不代替小红书官方每次上传口令指定的Skill。

## 使用

可使用 Skills CLI 安装，或把完整目录放入当前客户端支持的 Skill 目录（例如 `~/.agents/skills/xiaohongshu-minitool/`），再按客户端规则加载：

```bash
npx skills add jerrywu001/agent-skills --skill xiaohongshu-minitool
```

下面的斜杠命令只是调用示例，实际入口以当前客户端为准：

```text
/skill:xiaohongshu-minitool 研究云存储和排行榜的适用边界
/skill:xiaohongshu-minitool 做一个把商品照片排成卖货图的小工具，只开发，不上传
/skill:xiaohongshu-minitool 按我本次复制的官方口令检查这个ZIP
```

其他支持Agent Skills的工具可在其技能目录发现后，直接要求“使用xiaohongshu-minitool”。不会自动给其他Agent改配置或同步链接。

## 包内内容

- `SKILL.md`：研究/开发/审查/上传的分流与安全门。
- `references/capabilities.md`：开放能力、版本、内测/权限和可行方向。
- `references/sdk-contracts.md`：版本、回调、存储、AI、云、榜单、分享/赞赏等陷阱。
- `references/development.md`：离线资源、CSP、ES2017/WebView61、性能和可用性。
- `references/review-release.md`：分层验证、最小权限、真实成功语义与发布交接。
- `references/sources.md`、`references/source.json`：来源、参考日期与分发边界。公开包不附官方全文；能力归纳不能代替当前在线规范。
- `assets/`：项目简报和验证报告模板。
- `scripts/`：固定公开文档刷新、安全解包、ZIP结构预检；标准库Python3.9+，文档刷新需curl。
- `tests/`：安全和功能回归，不调真实账号SDK。

```sh
python3 scripts/fetch_official_docs.py --output-dir <workspace>/evidence
python3 scripts/safe_unpack.py <official.skill> --destination <new-dir>
python3 scripts/preflight_zip.py <tool.zip>
python3 -m unittest discover -s tests -v
```

脚本没有自动安装、账号授权、应用发布、赞赏、发帖/关注或修改现有源码的能力。ZIP预检不是官方审计器，不能证明ES2017或真机运行；本包参考能力版本会过期，开发前重新取文档和本次官方口令。

本包按公开官方文档归纳，参考版本更新于2026-11-19，不代表刚完成在线核验。公开分发版不附官方文档全文；需要时用抓取脚本保存到自己的任务工作区，原文版权和使用条件仍属于小红书及相关权利人。未复制用户账号、管理凭据、实际作品ID或历史发布权限。不要拿本Skill归档当作小工具应用ZIP上传。

## 许可

本包原创说明与脚本采用 [MIT](LICENSE)。官方文档、官方开发Skill、SDK和平台服务不因本包许可而获得重新授权；本项目与小红书没有官方关联。
