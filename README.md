# Agent Skills

我自己使用和维护的 AI Agent Skills，先开源两套文章草稿工作流：X Articles 和知乎。后续继续往这个仓库添加。

这不是自动发布机器人。**两套 Skill 都默认只保存草稿，不点击发布；不会替你登录、读取 Cookie/Token，或通过私有发布接口绕过网页。**

## 当前 Skills

| Skill | 用来做什么 | 文档 |
| --- | --- | --- |
| `x-article-draft` | 将本地 Markdown / 在线成稿排入 X Articles 草稿；也支持根据当前聊天写本地稿，手机确认后再同步，以及本机结尾引导设置 | [使用说明](skills/x-article-draft/README.md) · [执行规范](skills/x-article-draft/SKILL.md) |
| `zhihu-article-publisher` | 将 Markdown / 在线文章搬入知乎回答或图文文章草稿，补图、整理标题、开启目录并核对保存结果 | [使用说明](skills/zhihu-article-publisher/README.md) · [执行规范](skills/zhihu-article-publisher/SKILL.md) |

## 安装

### 使用 Skills CLI

安装其中一个：

```bash
npx skills add jerrywu001/agent-skills --skill x-article-draft
npx skills add jerrywu001/agent-skills --skill zhihu-article-publisher
```

CLI 会让你选择目标 Agent；需要本机已有 Node.js / npm。它安装 Skill 文件，**不会自动替你配置浏览器工具或安装 Python 依赖**。执行任何安装前，请先审阅代码和依赖。

### 手动安装

```bash
git clone https://github.com/jerrywu001/agent-skills.git
```

也可以通过仓库页面的 **Code → Download ZIP** 下载。把 `skills/` 下需要的完整子目录放进当前客户端支持的 Skill 目录，再按该客户端的方式重新加载。只复制 `SKILL.md` 不够，相关 `references/`、`scripts/`、`ui/` 也要一起保留。

## 使用前提

- Agent 能读取本地文件，并能使用连接**现有、已登录 Chrome** 的浏览器工具，例如 [Chrome DevTools MCP](https://github.com/ChromeDevTools/chrome-devtools-mcp)。不另开独立 profile，不使用无头浏览器。
- 浏览器工具需能可靠地对精确目标进行后台操作。工具不支持时应停止并说明，不自动切前台补救。本库不附带作者本机的浏览器包装器，也不会修改你的 MCP、浏览器或系统配置。
- X 路线需要账号具备 Articles 创作资格；知乎路线需要已登录且有对应回答或文章的编辑权限。
- `x-article-draft` 的本地辅助脚本建议 Python 3.10+。需要时在隔离环境安装依赖：

  ```bash
  python3 -m venv .venv
  .venv/bin/python -m pip install -r skills/x-article-draft/requirements.txt
  ```

  让 Agent 使用该环境的 Python 运行脚本即可；不需要替换系统 Python。知乎 Skill 本身是文档工作流，没有额外 Python 运行时依赖。

- 聊天成稿可配合你已安装的写作、润色或生图 Skill；这些工具和账户不包含在本仓库中。生图不是同步已有成稿的前提，不能擅自安装、购买或更换付费服务。

## 使用示例

以下是给 Agent 的提示词，不是必须照搬的客户端斜杠命令。让当前客户端加载相应 Skill 后使用。

### 已有文章 → X 草稿

```text
使用 x-article-draft，把我指定的 article.md 和配图同步到 X Articles。
按原文搬运，新建独立草稿，不覆盖其他文章，不抢前台，不发布。
```

### 当前聊天 → 手机审稿 → X 草稿

```text
使用 x-article-draft，把当前这段实战整理成一篇文章，只使用本次聊天和我指定的公开材料。
先保存本地 Markdown 和配图，给我手机审稿二维码。
等我确认这一版后，再后台排入 X 草稿，保存并刷新核对；不要发布。
```

手机审稿要求手机和电脑在同一可信、允许设备互通的局域网，电脑保持运行。链接带访问口令且有时效；它不是公网分享链接，HTTP 也不保证加密。手机确认不代表发布授权，已经结束的 Agent 会话也不会被网页自动唤醒。

### 文章 → 知乎草稿

```text
使用 zhihu-article-publisher，把我指定的 Markdown 搬到这个知乎问题的回答草稿：<目标问题链接>。
先核对已有草稿，不擅自覆盖；直接导入 Markdown，补传图片，整理标题并开启原生目录。
保存、刷新和预览后交付草稿链接，不点击发布回答。
```

## 哪些文件不能提交

发布内容只包含通用说明、源码、界面和测试，**不包含作者的账号设置、文章、图片或审稿会话**。忽略规则分为仓库根目录和 `x-article-draft` 子目录两层：

- `skills/x-article-draft/data/`：`init` 生成的个人结尾文案、配图和设置。首次安装不带这些文件，功能默认关闭，由使用者自行设置。
- `manifest.json`、`body.html`、`review-session.json`、确认收据、同步状态及 `review-qr.png`：可能含完整正文、本机路径、访问口令或授权记录，不随源码发布。
- `.local/`、`.agent-work/`、`.work/`：本机稿件、导入副本、截图、预览产物等工作文件，请放在这些忽略目录或仓库外。
- `.env`、密钥文件、虚拟环境、依赖目录、缓存、日志和 PID 文件。

不要用 `git add -f` 提交这些运行文件。`.gitignore` 不是加密或权限控制，也不会自动移除已经提交过的秘密；如果误提交凭据，应立即撤销/轮换并处理仓库历史，而不只是补一条忽略规则。公开示例和测试素材只能使用专门构造的虚构内容。

## 开发与验证

安装 X Skill 的 Python 依赖后，在仓库根目录运行：

```bash
python3 -m unittest discover -s skills/x-article-draft/tests -p 'test_*.py' -v
node --test skills/x-article-draft/tests/*.test.cjs
```

Node 测试使用内置测试框架，需要 Node.js 18+；浏览器工具本身可能有更高的版本要求，以其官方说明为准。测试覆盖本地编译、设置存储、确认/回执、访问边界、前端交互及受限选区辅助，**不等于真实 X / 知乎页面联调或发布测试**。

两站的编辑器与工具接口会变化，操作时仍须观察当前页面、核对目标与权限，不能把文档中的历史控件、DOM、页号或 `[selected]` 标记当作稳定 API 或系统前台状态的证明。验收失败就报告，不以“工具调用成功”冒充已保存。

新增 Skill 时放在 `skills/<name>/`，提供 `SKILL.md`，只提交必要源码与文档；额外运行数据应在对应目录补充忽略规则。

## 许可

[MIT](LICENSE)。第三方工具、依赖、平台与用户自己的文章素材仍受各自许可和服务条款约束。本项目与 X、知乎及浏览器工具维护方没有官方关联，不承诺绕过平台限制。
