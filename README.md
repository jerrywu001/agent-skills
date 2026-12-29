# Agent Skills

我自己使用和维护的 AI Agent Skills，包含文章写作、X / 知乎 / 公众号草稿、小红书小工具与 B站 Toy 开发、代码视频和 3D 剖面科普创作。每个目录都是可独立安装的完整 Skill。

这不是自动发布机器人。**X、知乎和公众号文章工作流默认只保存草稿，不点击发布；不会替你登录、读取 Cookie/Token，或通过私有发布接口绕过网页。** 其他 Skill 的开发、生成或安装授权也不等于发布、付费调用或修改账号的授权。

## 当前 Skills

| Skill | 用来做什么 | 文档 |
| --- | --- | --- |
| `x-ai-chuangzuo` | 中文 X 短帖、长文、发布配文、账号选题与二次分发；基于真实材料写作，不代发 | [使用说明](skills/x-ai-chuangzuo/README.md) · [执行规范](skills/x-ai-chuangzuo/SKILL.md) |
| `x-article-draft` | 将用户提供的现成稿排入 X Articles 草稿；聊天新稿即使已落盘仍先手机确认，除非用户明确本篇免审；支持本机结尾引导设置 | [使用说明](skills/x-article-draft/README.md) · [执行规范](skills/x-article-draft/SKILL.md) |
| `wechat-article-draft` | 微信公众号 Markdown 转换、一键排版、新标签交接、图/视频按位置补传与原生工具栏修复；仅存草稿，视频仅存素材不发表 | [使用说明](skills/wechat-article-draft/README.md) · [执行规范](skills/wechat-article-draft/SKILL.md) |
| `zhihu-article-publisher` | 将 Markdown / 在线文章搬入知乎回答或图文文章草稿，补图、整理标题、开启目录并核对保存结果 | [使用说明](skills/zhihu-article-publisher/README.md) · [执行规范](skills/zhihu-article-publisher/SKILL.md) |
| `pdoom-vibe-video` | 源码优先的代码视频工作流：镜头规划、pdoom-video 原生引擎复用、预览与导出；不附上游引擎 | [使用说明](skills/pdoom-vibe-video/README.md) · [执行规范](skills/pdoom-vibe-video/SKILL.md) |
| `xiaohongshu-minitool` | 研究、开发、适配和检查小红书小工具；每次核对当前官方规范与开发口令，不代替官方审计器 | [使用说明](skills/xiaohongshu-minitool/README.md) · [执行规范](skills/xiaohongshu-minitool/SKILL.md) |
| `bilibili-toy` | B站 Toy SDK、安全区/半屏、静态包预检与预览—确认—提审；附带有来源与许可的官方辅助脚本 | [使用说明](skills/bilibili-toy/README.md) · [执行规范](skills/bilibili-toy/SKILL.md) |
| `personal-writing` | 确定文章主线、事实材料与作者表达，按需配合独立的 humanizer 精修；不附私人偏好 | [使用说明](skills/personal-writing/README.md) · [执行规范](skills/personal-writing/SKILL.md) |
| `memphis-mini-world` | 用 Canvas 制作固定孟菲斯微缩世界动画，先交付四张样帧，当前版本获确认后再渲染全片 | [使用说明](skills/memphis-mini-world/README.md) · [执行规范](skills/memphis-mini-world/SKILL.md) |
| `coglogue-3d` | 独立 3D 剖面科普与 Coglogue · 剖面志系列制作，中英双语、竖约 75 秒与横约 150 秒独立剪辑、字幕校验和交互预览；确认后导出 MP4 | [使用说明](skills/coglogue-3d/README.md) · [执行规范](skills/coglogue-3d/SKILL.md) |

## 安装

### 使用 Skills CLI

只复制所需 Skill 对应的一条命令执行，不要整段运行：

```bash
npx skills add jerrywu001/agent-skills --skill x-ai-chuangzuo
npx skills add jerrywu001/agent-skills --skill x-article-draft
npx skills add jerrywu001/agent-skills --skill wechat-article-draft
npx skills add jerrywu001/agent-skills --skill zhihu-article-publisher
npx skills add jerrywu001/agent-skills --skill pdoom-vibe-video
npx skills add jerrywu001/agent-skills --skill xiaohongshu-minitool
npx skills add jerrywu001/agent-skills --skill bilibili-toy
npx skills add jerrywu001/agent-skills --skill personal-writing
npx skills add jerrywu001/agent-skills --skill memphis-mini-world
npx skills add jerrywu001/agent-skills --skill coglogue-3d
```

`wechat-article-draft` 已合入主分支，可按上面的同名命令安装；安装 Skill 不等于获得公众号权限或发布授权。

CLI 会根据交互选择或当前环境识别目标 Agent，默认项目级安装，显式加 `-g` 才是用户级全局安装。当前已核对的 Skills CLI 需要 Node.js 22.20+ / npm；版本要求以 CLI 自身说明为准。它安装 Skill 文件，**不会自动替你配置浏览器工具、安装 Python 依赖或视频引擎**。执行任何安装前，请先审阅代码和依赖。

### 手动安装

```bash
git clone https://github.com/jerrywu001/agent-skills.git
```

也可以通过仓库页面的 **Code → Download ZIP** 下载。把 `skills/` 下需要的完整子目录放进当前客户端支持的 Skill 目录，再按该客户端的方式重新加载。只复制 `SKILL.md` 不够，相关 `references/`、`scripts/`、`assets/`、`ui/`、许可与忽略规则也要一起保留。

## 使用前提

Agent 需能读取本地文件。其他条件按所用 Skill 判断，不是每个 Skill 都需要浏览器、Python 或媒体工具。

| Skill | 主要运行条件 |
| --- | --- |
| `x-ai-chuangzuo` | 能读取用户授权材料的 Agent；需要观察账号时再使用已配置、获授权的浏览器工具；无额外脚本依赖 |
| `x-article-draft` | 现有、已登录 Chrome 和后台浏览器工具；X Articles 创作资格；辅助脚本建议 Python 3.10+，依赖见包内 `requirements.txt` |
| `wechat-article-draft` | 现有、已登录 Chrome 和获准的后台交互/文件上传工具（优先 pi-chrome）；公众号图文/素材权限及合法素材，无额外脚本依赖 |
| `zhihu-article-publisher` | 现有、已登录 Chrome、后台浏览器工具及对应编辑权限；无额外 Python 依赖 |
| `pdoom-vibe-video` | Python 3.9+、Git；抽帧拼图辅助脚本可选 Pillow；实际视频需另行取得 pdoom-video 源码及其要求的 Bun、Chrome、FFmpeg 等环境 |
| `xiaohongshu-minitool` | 辅助脚本 Python 3.9+ 标准库，公开文档抓取另需 curl；真实开发/上传还需本次官方口令和相关平台权限 |
| `bilibili-toy` | 静态预检只需 Python 标准库；发布页用现有登录Chrome；Toy CLI安装/OAuth及上传提交均需另获授权 |
| `personal-writing` | 无额外脚本或服务依赖；humanizer 为可选独立搭档，不随包附送 |
| `memphis-mini-world` | 现有可见 Chrome / Canvas 2D、Python 3.9+ / Pillow；可选导出脚手架 Node.js 22，像素数值比较另需 NumPy；成片需 FFmpeg / ffprobe |
| `coglogue-3d` | 时间轴和双语分句检查只需 Python 标准库；实际制作按需准备 Node/npm、Three.js、Chrome/WebGL、现成音轨或本地 Ming 灵光（附换机预检与安装指引）；系列模式需已有片库工程 |

涉及网页自动化时，可用 [Chrome DevTools MCP](https://github.com/ChromeDevTools/chrome-devtools-mcp) 等已经配置、获准的工具。草稿工作流要求精确定位后台目标，不另开独立 profile、不用无头浏览器、不自动切前台补救；Memphis 同样复用现有可见 Chrome。其他运行细节以对应 Skill 与实际引擎为准。本库不附作者本机的浏览器包装器，也不会因安装 Skill 就修改 MCP、浏览器或系统配置。

需要 Python 依赖时在隔离环境安装，例如：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r skills/x-article-draft/requirements.txt
# 按需换成 skills/pdoom-vibe-video/requirements.txt
# 或 skills/memphis-mini-world/requirements.txt
```

让 Agent 使用该环境的 Python，不替换系统 Python。pdoom 的源码引导脚本只在执行相应工作流、源码缺失时尝试克隆上游，不自动安装引擎依赖；仅安装 Skill 文件不会执行该脚本。

聊天成稿可配合本库的 `personal-writing` 或你已安装的润色、生图 Skill。其他工具与账户不包含在本仓库中；生图不是同步已有成稿的前提，不能擅自安装、购买或更换付费服务。

## 使用示例

以下是给 Agent 的提示词，不是必须照搬的客户端斜杠命令。让当前客户端加载相应 Skill 后使用。

### X 创作文案与选题

```text
使用 x-ai-chuangzuo，基于这篇文章写一段中文 X 发布配文。
突出读者能带走的具体做法，不编造实测、收益或用户反馈，只给文案，不操作账号。
```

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

本次聊天由助手生成的新稿，即使已经保存成 Markdown、后来被点名上传，仍先手机审稿；只确认标题或封面不代表确认全文。仅用户明确本篇免审才可跳过，不伪造确认或扩展为发布授权。

手机审稿要求手机和电脑在同一可信、允许设备互通的局域网，电脑保持运行。链接带访问口令且有时效；它不是公网分享链接，HTTP 也不保证加密。手机确认不代表发布授权，已经结束的 Agent 会话也不会被网页自动唤醒。

### 文章 → 公众号草稿

```text
使用 wechat-article-draft，把我指定的 article.md 和 assets/ 排入微信公众号草稿。
先核对账号和稿件；Markdown 转换后保存检查点，再一键排版并核对新标签。
按原位置补图片；视频在独立页仅保存素材，等审核已通过后回稿选择插入。
用原生工具栏局部修复，保存后读回；不发表、不群发、不擅自声明原创或绑定视频号。
```

公众号 Skill 采用 Pipeline＋Reviewer，细节按需读取工具栏、媒体和交接参考。小样实测包括图片、三秒无声视频及保存读回，不代表手机播放、所有账号或媒体编码已验证。

### 文章 → 知乎草稿

```text
使用 zhihu-article-publisher，把我指定的 Markdown 搬到这个知乎问题的回答草稿：<目标问题链接>。
先核对已有草稿，不擅自覆盖；直接导入 Markdown，补传图片，整理标题并开启原生目录。
保存、刷新和预览后交付草稿链接，不点击发布回答。
```

## 其他使用示例

```text
使用 pdoom-vibe-video，基于实际 pdoom-video 引擎制作一个原创代码视频预览。
先读取本地源码与相关接口，使用独立创作目录，不改参考仓库。
```

```text
使用 xiaohongshu-minitool，检查这个小工具 ZIP 的结构与兼容风险。
先核对当前官方规范，只审查，不上传、不提交审核、不发布。
```

```text
使用 bilibili-toy，检查这个项目的SDK、安全区、半屏与静态资源路径。
只做本地适配和预检；授权上传后先给预览，等我明确确认才提交审核。
```

```text
使用 coglogue-3d，做一期空调制冷机制的 3D 剖面预览。
先核实结构、旁白与时间轴，展示可编辑预览；等我确认当前版本后再导出MP4。
```

```text
使用 personal-writing，根据我提供的材料起草文章，保留事实与使用条件。
缺少必要的本人经历时先问，不编造；有 humanizer 时再精修。
```

```text
使用 memphis-mini-world 做一个春天的江南水乡早市动画。
先展示同一实现的四张样帧，等我确认当前版本后再渲染全片。
```

## 哪些文件不能提交

发布内容只包含通用说明、源码、界面、测试及少量可公开的自绘风格示例，**不包含作者的私人账号设置、文章配图、写作反馈或审稿会话**。忽略规则分为仓库根目录和各 Skill 子目录两层：

- `skills/*/data/`：个人数据。X 的 `init` 结尾文案、图片和设置首次安装不带，功能默认关闭；`personal-writing` 的真实偏好也放在这里或用户指定的私有位置，公开版仅附空模板。
- 视频项目的样帧、成片、音轨、帧序列、审批/生产状态和源码追踪记录：放在独立工作区，不混入 Skill 目录；包内 `assets/` 的模板和自绘对象示例不属于私人运行产物。
- 小红书官方文档全文、官方归档、账号开发口令和管理凭证：不随通用包分发；本包保留带日期的能力归纳、官方链接及取文档脚本。
- `manifest.json`、`body.html`、`review-session.json`、确认收据、同步状态及 `review-qr.png`：可能含完整正文、本机路径、访问口令或授权记录，不随源码发布。
- `.local/`、`.agent-work/`、`.work/`：本机稿件、导入副本、截图、预览产物等工作文件，请放在这些忽略目录或仓库外。
- Toy CLI 会话、访问密码、API Key、实名材料、真实上传包及带权限的预览/审核回执：不属于通用Skill源码，不随包发布。
- `.env`、密钥文件、虚拟环境、依赖目录、缓存、日志和 PID 文件。

不要用 `git add -f` 提交这些运行文件。`.gitignore` 不是加密或权限控制，也不会自动移除已经提交过的秘密；如果误提交凭据，应立即撤销/轮换并处理仓库历史，而不只是补一条忽略规则。公开示例和测试素材只能使用专门构造的虚构内容。

## 开发与验证

安装 X Skill 的 Python 依赖后，在仓库根目录运行：

```bash
python3 -m unittest discover -s skills/x-article-draft/tests -p 'test_*.py' -v
node --test skills/x-article-draft/tests/*.test.cjs
```

Node 测试使用内置测试框架，需要 Node.js 18+；浏览器工具本身可能有更高的版本要求，以其官方说明为准。X 测试覆盖本地编译、设置存储、确认/回执、访问边界、前端交互及受限选区辅助，**不等于真实 X / 知乎页面联调或发布测试**。

其他脚本型 Skill 的离线测试：

```bash
python3 -m unittest discover -s skills/pdoom-vibe-video/tests -p 'test_*.py' -v
python3 -m unittest discover -s skills/xiaohongshu-minitool/tests -p 'test_*.py' -v
python3 -m unittest discover -s skills/memphis-mini-world/tests -p 'test_*.py' -v
node --test skills/memphis-mini-world/tests/*.test.mjs
python3 -m unittest discover -s skills/bilibili-toy/tests -p 'test_*.py' -v
python3 -m unittest discover -s skills/coglogue-3d/tests -p 'test_*.py' -v
```

这些测试使用合成本地夹具；Memphis 的回环接收服务仅在测试中临时启动并清理。它们不证明 pdoom/剖面视频GPU渲染、真实小红书或Toy SDK/平台审核、实际Chrome全片导出或用户审批通过。Toy检查器只覆盖部分静态规则，Coglogue 检查器只覆盖时间轴结构及双语分句与 SRT 的一致性；`personal-writing` 是无脚本的写作工作流，不承诺测量过写作质量或速度提升。

各平台的编辑器与工具接口会变化，操作时仍须观察当前页面、核对目标与权限，不能把文档中的历史控件、DOM、页号或 `[selected]` 标记当作稳定 API 或系统前台状态的证明。验收失败就报告，不以“工具调用成功”冒充已保存。

新增 Skill 时放在 `skills/<name>/`，提供 `SKILL.md`，只提交必要源码与文档；额外运行数据应在对应目录补充忽略规则。

## 许可

[MIT](LICENSE)。第三方工具、依赖、平台与用户自己的文章素材仍受各自许可和服务条款约束。本项目与 X、知乎、微信公众平台、小红书、B站、pdoom-video及浏览器工具维护方没有官方关联，不承诺绕过平台限制。`bilibili-toy`保留了官方[bilibili/toy](https://github.com/bilibili/toy)的MIT脚本/参考及版权，见其[来源](skills/bilibili-toy/references/sources.md)和[许可证](skills/bilibili-toy/LICENSE)；不包含平台SDK或服务的再授权。各Skill自带许可文件，方便独立安装时保留授权；外部引擎和第三方素材不因本仓库的MIT许可获得重新授权。
