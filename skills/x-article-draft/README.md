# x-article-draft

将用户提供的现成文章搬入 X Articles 草稿；本次聊天由助手生成的新稿，先交手机审阅确认，再同步。新稿落盘或被点名上传不自动免审。默认不发布，不切换用户的前台 Chrome 标签。

## 两种入口

用户提供自己的现成文章（不是本次聊天由助手生成的新稿），按原文直接同步，不擅自改写：

```text
/skill:x-article-draft 把 /absolute/article.md 同步到 X Articles，新建草稿，默认不发布。
```

也可以指定在线文章链接。先完整读取正文和配图，保存本地原文副本，再按原文同步；读不全就停下说明，不凭标题编造。

本次聊天由助手生成文章，先写本地稿再手机确认；即使已保存为 Markdown、后来被点名上传，也仍走这条路径：

```text
/skill:x-article-draft 把今天这段实战整理成一篇小白能看懂的文章，
先保存本地 Markdown，给我局域网预览二维码。
等我手机确认后再同步到 X 草稿，不要抢我的前台标签，不发布。
```

手机与电脑连接同一可信局域网，扫码后阅读正文、封面、表格和代码。点击确认只授权当前版本同步草稿；没确认、要求修改或预览过期都不写 X。文章或配图改了，重新预览。不能把局部文案、标题或封面的认可当成整篇确认，确认前也不提前创建空草稿。仅当用户明确说“这篇不用手机审稿，直接同步”时，才可对本篇免审；不伪造确认记录、不扩展成发布授权。详见 [手机预览与确认](references/mobile-review.md)。

## init：只设置以后文章的结尾引导

```text
/x-article-draft init
```

打开本机设置页，可填写固定结尾文案、选择或粘贴图片。默认关闭、空文案、无图片，用户自己点击保存才生效。设置只用于后续新编译的文章，不改已有文章和 X 草稿；单篇可跳过。

`init` 只绑定 `127.0.0.1`，不开放给局域网。手机审稿是另外的带口令、限时 LAN 服务。两者都不把内容上传到公开预览网站。局域网 HTTP 仍需使用可信网络，不能保证加密或匿名。详见 [初始化器](references/initializer.md)。

## 同步时会处理什么

- 保留原文标题、段落、代码、链接和配图位置，不把已有成稿重新写一遍。
- Code、Table、Media、卡片和 Divider 使用 X 原生组件，逐块核对，不以 Markdown 源码假装排版完成。
- 检查组件前的多余空段；atomic 组件内的占位空格不当作空段删除。
- 看到保存状态后刷新，再检查真实 Preview，保持 Draft。
- 不读取 Cookie/Token，不调用私有发布 API，不抢浏览器前台。后台工具受限时先说明，不自动置前。

## 目录

- `SKILL.md`：双入口路由与确认边界。
- `references/`：手机确认、初始化器、格式映射、原生组件与保存验收。
- `scripts/prepare_article.py`：本地编译器，生成正文片段和组件清单。
- `scripts/review_server.py`、`ui/review/`：LAN 文章阅读、二维码、手机确认与等待通知；不访问 X。
- `scripts/init_server.py`、`ui/initializer/`：本机结尾引导设置页，保留独立的 loopback 边界。
- `scripts/engagement_hook.py`：本地设置与图片校验。
- `scripts/editor_bridge.js`：当前 DraftJS 的受限选区/Cut 辅助，不直接写内部内容状态。
- `ui/shared/interaction.js`：异步界面入口节流；生命周期加载调用原函数。
- `tests/`：针对编译、确认失效、LAN 访问边界、设置和组件处理的检查，不等于最终发布测试。

## 安装与依赖

```bash
npx skills add jerrywu001/agent-skills --skill x-article-draft
```

也可以下载仓库，将本目录完整放进当前客户端支持的 Skill 目录。具体加载方式与斜杠命令以客户端为准，不能只复制入口文档。浏览器工具需另行配置为连接现有 Chrome 并可靠后台操作；本包不包含作者本机的包装器、账号或浏览器配置。

本地脚本建议 Python 3.10+。需要时先经使用者同意，在隔离环境中安装本目录的 `requirements.txt`；编译依赖 Python-Markdown，手机二维码在本地生成，安装文件采用 qrcode + Pillow。已安装 reportlab + Pillow 的环境也可使用脚本内的二维码备用路径。脚本不会自动安装或升级依赖。

聊天写作可配合已安装的 personal-writing、humanizer 或同类 Skill；未安装时按本 Skill 的材料边界直接起草，不假装调用了不存在的工具。已有成稿直同步不需要这些额外写作工具。生图也是可选能力，需使用者另行配置工具与账户。

## 私人数据不要提交

`init` 会在本目录创建 `data/`，保存使用者自己的结尾文案和图片。公开分发不带此目录；设置不存在时默认关闭，不继承作者账号或配图。本目录的 `.gitignore` 同时排除个人设置、编译正文、审稿链接、授权收据、二维码、缓存与日志。

文章、素材、导入副本和预览产物应放在仓库外，或被忽略的 `.local/` 目录；不要把真实资料当测试 fixture，也不要强制提交运行数据。忽略规则不会自动撤回已经公开的内容。

## 本地测试

在仓库根目录，使用已安装依赖的 Python 运行：

```bash
python3 -m unittest discover -s skills/x-article-draft/tests -p 'test_*.py' -v
node --test skills/x-article-draft/tests/*.test.cjs
```

单测不访问真实 X，也不能替代对当前编辑器的保存、刷新与真实预览验收。Node 测试需 Node.js 18+；浏览器工具的版本要求另按其官方说明。

许可：[MIT](LICENSE)。
