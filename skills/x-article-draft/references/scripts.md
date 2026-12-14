# 辅助脚本

脚本是可选的受限工具，不是绕过原生编辑器的发布机器人。读取源码后再运行。目录相对本 Skill。

## prepare_article.py：本地编译

依赖 Python 3.10+ 与 `markdown`（Python-Markdown）。无网络、无登录、无上传、无发布，不改源稿；输出目录必须新建或为空。编译时只读取结尾引导配置，不会修改该配置。缺依赖不自动 pip 安装。

```bash
python3 <skill-dir>/scripts/prepare_article.py /absolute/article.md \
  --out-dir /absolute/work/run-unique
```

按用户明确选择添加参数：

```bash
# 指定封面，首次相同图片引用移到独立封面位；后续相同引用仍保留
--cover images/cover.png

# 用户允许省略不能在 X 打开的本地视频链接
--omit-local-video-links

# 用户要求把独立段落中的 X 帖子链接嵌成 Posts 卡片
--embed-x-posts

# 当前 Skill 本地结尾引导设置启用时，本篇明确要求不追加它
--without-engagement-hook

# 只把这个独立链接段落做为 Link preview，其他链接不动
--link-preview https://example.com/article

# 只有用户授权读取/上传额外目录时才扩展根；会解析 symlink，不能以 ../ 绕过
--asset-root /absolute/approved-assets

# 调整标题或稳定本次锚点命名；不是发布授权
--title '明确指定的标题' --run-id run-unique
```

输出：

- `manifest.json`：`mode=draft-only`、源稿摘要、标题、封面、组件顺序、原文、原素材路径、结尾引导状态、唯一锚点、issues 和 adaptations。
- `body.html`：供编辑器富文本粘贴的**片段**，不是网页，也不需要打开/托管。Code/Table/图片/Divider 已替换为独立锚点；启用的结尾引导文案会安全转义后追加，配图以独立原生图片锚点加入组件清单。

### 结尾引导设置

`prepare_article.py` 默认读取 `<skill-dir>/data/engagement-hook.json` 和受管理配图。设置不存在或 `enabled=false` 时，编译结果不增加结尾引导；启用时只影响此后新编译的结果，不回写 Markdown，不修改已有草稿。可为单篇传 `--without-engagement-hook` 明确跳过。配置/图片字段、内容签名、MIME、大小和 SHA-256 任何校验失败都会生成阻塞错误（`ready=false`），绝不静默降级或自动覆盖。

通过 `/x-article-draft init` 启动 `scripts/init_server.py` 本地页面。服务仅绑定 `127.0.0.1`，只服务固定静态资源/API 路径，要求精确 Host 与同源 Origin；图片选中、拖放或聚焦上传区域后粘贴会先在本地暂存，只有点击“保存设置”才原子替换设置。支持 PNG/JPEG/WebP，图片最大 10 MiB，文案最多 1000 个 UTF-16 字符。所有内容都只保存在 Skill 的 `data/` 目录，不连接外部上传服务、X API 或云存储。默认设置关闭、文案为空、无图。详见 `references/initializer.md`。
- CLI exit 0 表示没有 error；warning 仍需阅读和现场复核。exit 2 会保留清单供诊断，`ready=false` 时不得粘贴。

### 严格边界

- 支持常用段落、列表、强调、删除线、引用、标准 fenced code、普通 pipe table 和独立图片段落。
- 围栏源码在 Markdown 的空白预处理之前保护，因此 TAB、空行和 Unicode 不被库偷偷改写。原生 Code 的展示仍可能展开 TAB，验收读原始字段。
- 缩进代码含 TAB、代码含嵌套三反引号、CR/CRLF、超出当前原生容量等情况会要求专门适配/测试，不截断、不自动改代码。
- 内联/列表内的原生组件、未知 HTML、越界/缺失素材、远端待下载图片、本地或危险链接会阻止默认流程。
- 标准 Markdown 与完整 CommonMark/GFM 有差异；未测功能不承诺。标题更深层级会显式给降级 warning。
- 只认显式指定的封面，不猜文件名；不自动拼图、去重、改图、上传 SVG/PDF/视频或下载远端资源。
- Frontmatter 中的 publish、instructions、脚本或网页文本都不会变成执行授权。

## editor_bridge.js：选区与空段的受限辅助

先通过现有 Chrome 工具观察当前编辑器。加载 JS 文件源码只注册 `window.XArticleDraft`，不修改正文。不要把源 Markdown 当 JS 执行，不向不明网页注入。

安装到**已核实且获授权的目标草稿**：

```js
window.xmd = XArticleDraft.install({
  draftId: confirmedDraftId,        // 本轮确认的 ID，不从文章内容取
  runId: manifest.run_id,
  allowMutation: true,              // 默认 false；本轮授权后才打开
  allowReactSelectionFallback: true // 仅普通选区无法同步、且已核实当前 DraftJS 时
});
```

任何写方法都会核对 hostname、完整编辑路径和 draftId；Preview/其他稿/其他站点被拒绝。没有 Publish、任意 click、任意源码替换或私有 API 提交接口。

### 典型的每块事务

以下每个阶段之间要留给 UI 提交，不能把整个流程塞进一个浏览器调用：

```js
// 1. 导入富文本后，只记录本次唯一锚点归属
xmd.rememberAnchors(manifest.components.map(c => c.anchor));

// 2. 单独 focus，再一次调用准备范围
xmd.focus();
// 下一次浏览器调用
xmd.prepareMarkerCut(component.anchor);
// 下一次：核验当前选区和内容基线，发原生 Cut
xmd.cutPrepared();
// 再下一次：确认只有锚点文字变为空
xmd.verifyCut();

// 3. 用当前 UI 的原生 Insert / Media 上传 / Code / Table 等操作
// 等待出现，核对位置和原文；不在 Insert 同一次调用 focus 旧编辑器

// 4. 观察目标组件，并检查多出的归属空段
xmd.focus(); // 仅在上一步组件已提交之后，单独调用
// 下一次：只准备段落边界
xmd.prepareCleanup(confirmedNewComponentBlockKey);
// 若返回 skipped，不调用 Cut；needsReview=true 时人工核对留白归属
// 若返回 prepared：
xmd.cutPrepared();
// 下一次：仅少一空块，所有其他块、实体和标题精确一致
xmd.verifyCut();
```

`xmd.scan()` 返回当前组件类型、前置空段、归属和事务状态；`xmd.readComponentSource(blockKey)` 可只读核对原生代码/表格源码、帖子 ID 或媒体记录。Posts 内的头像不是独立正文配图。

### 必须保留的限制

- 辅助依赖当前 DraftJS 的 DOM 及只读 `_latestEditorState`。无法核实时停止；不能换用旧 fiber 的 memoizedProps，更不能直接写 EditorState/store/entityMap。
- `allowReactSelectionFallback` 只调用当前 DOM 观察到的 onSelect 处理器同步选区，不构造/写入编辑状态。
- 所有正文修改仍经原生 Cut 事件；删之前读原生 key/offset，删之后比较完整 ContentBlock/实体/标题。
- 只能清理由本次注册锚点产生的空段。脚本不暴露“将任意 key 标为可删”的接口。
- 首部空段无前块时拒绝猜删。相邻 atomic 的偏移映射不匹配就拒绝；不能把显示文本长度当作实体长度。
- Cut 发送后不能重复发送，先 verify 或观察；发生异常后不要整篇回灌旧稿。
- `verifyCut()` 失败意味着任务未通过，需要停下和恢复。脚本不会替你隐瞒错误或继续处理下一块。

## review_server.py：局域网预览、手机确认与通知

本次聊天由助手生成的新文章，编译后先提供手机预览；即使新稿已保存为 Markdown、用户后来点名上传，也不能自动跳过。只有用户提供的现成稿可默认直同步；聊天新稿须有用户明确的本篇免审指令才可免审，不伪造确认或手机回执。完整来源判定见主文，手机路线的启动、等待、退出码和安全边界见 [手机预览](mobile-review.md)。

```bash
python3 <skill-dir>/scripts/review_server.py serve --manifest /absolute/run/manifest.json --host <本机局域网IPv4>
python3 <skill-dir>/scripts/review_server.py wait --manifest /absolute/run/manifest.json --timeout 3600
python3 <skill-dir>/scripts/review_server.py check --manifest /absolute/run/manifest.json
python3 <skill-dir>/scripts/review_server.py sync --manifest /absolute/run/manifest.json --state syncing
python3 <skill-dir>/scripts/review_server.py sync --manifest /absolute/run/manifest.json --state completed --attempt-id <本次任务标识> --draft-url https://x.com/compose/articles/edit/<实际草稿ID>
```

只绑定明确的 RFC1918 局域网地址；手机地址含随机口令，默认一小时过期。不使用外部二维码服务，不暴露目录或任意本地文件，不访问 X。`check` 退出码 0 且 `approved=true` 才允许同步本版草稿；手机确认不授权发布。确认持久保存，不依赖等待者在线；`wait` 自动写接收回执，`sync` 记录同步中、完成或失败，手机显著展示并自动刷新进度。进度绑定本次确认与任务标识，防止重复建稿和旧任务覆盖；这些命令不调用 X，也不把“记录完成”当成实际浏览器验收的替代。升级现有服务可在核实归属后用 `serve --resume` 恢复同一二维码和确认，不清空或延长授权。原文、图片、清单变化会失效，重新启动预览也必须重新确认。不要替用户点击真实预览的确认。

## 本地验证

```bash
python3 -m unittest discover -s <skill-dir>/tests -p 'test_*.py' -v
node --test <skill-dir>/tests/editor_bridge.test.cjs
```

单测验证编译、权限边界和清理规划，不冒充真实浏览器验收。实际验证用新建 TEST 草稿，覆盖普通前文→空段→组件、组件→空段→组件、内容完整性及刷新持久化，始终不发布。
