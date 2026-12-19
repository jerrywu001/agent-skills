# 扫码选样式（排版关卡）

一键排版（步骤 3）核对完新页之后、补传媒体（步骤 4）之前，走这一关：终端打印二维码，用户手机扫码预览排版样式，切主题即时换样式，底部按钮确认，终端收到选择后再决定要不要调整。

**默认勾选就是当前默认样式（未 init 过时为「官方默认」），点确认什么都不做。** 只有用户明确选了另一套自定义样式，才调整正文。

## 相关脚本（都在 `scripts/`）

| 脚本 | 作用 |
| --- | --- |
| `md_content.py <article.md> <workdir>` | 把稿件解析成 `content.json` + `assets/`（预览用，不改任何线上内容） |
| `preview.py` | 渲染预览页：官方默认 + 10 套自定义主题、点击即时切换、底部确认条 |
| `serve.py <workdir> --mode article\|init [--pc]` | 起本地服务、终端打印二维码、等确认、写 `selection.json`（`init` 还会写 `config.json`）；加 `--pc` 跳过二维码，在浏览器后台标签页直接打开 PC 预览页 |
| `qrterm.py` | 终端二维码渲染。`--plain` 输出无 ANSI 的半块字符纯文本版（▀▄█，默认 ECC LOW、quiet=1），行宽≈二维码模块数；`--plain --quad` 为四分之一方块压缩版（仅字符格 1:1 的终端可用，1:2 终端会拉成长方形扫不出，勿默认使用）；`--plain --ecc medium` 提升容错 |
| `decode_qr.py` | 从二维码 PNG 或 data URL 解出原始链接（`BarcodeDetector` 不可用时的兜底，需要 cv2） |
| `apply.py <content.json> <theme> [out-dir]` | 把选定主题压成内联样式 HTML（`fragment.html`），供粘贴进编辑器 |
| `themes.py` / `rich.py` | 主题定义与统一的文章内联渲染器（`rich.render_body`）：预览页与 `apply.py` 落地共用同一份输出；`base.css` 只保留预览页外框与面板样式 |
| `mock_article.py <workdir>` | `init` 用自拟示例文章（虚构内容 + 现场画的占位图） |

## 步骤

1. **生成内容快照**：`python3 scripts/md_content.py <article.md> <workdir>`。`workdir` 用临时目录（如 `/tmp/wx-style-<slug>`）。没有 Markdown、只有网页原文时，先按原顺序整理成临时 Markdown 再跑同一入口。图片拷贝到 `workdir/assets/`，只用于预览。
2. **后台起服务**（用后台命令，**不要前台阻塞**——前台跑的话界面只显示转圈，用户看不到任何输出，会被当成卡死）：

   ```
   python3 scripts/serve.py <workdir> --mode article --port 8765 --timeout 540
   ```

   启动后约 1 秒，`<workdir>/qr.txt` 里会有纯文本二维码和 `http://<局域网IP>:8765/` 地址。
3. **立刻在回复里把二维码贴给用户**（关键，容易漏）：
   - 用 `cat <workdir>/qr.txt` 读出，把其中的二维码**原样放进回复的代码块**里（不要加 ANSI 转义，不要只说“已打印到终端”）。
   - 回复里同时写清楚地址（手机同一 Wi-Fi 直接打开 `http://<局域网IP>:8765/` 也行），以及当前默认勾选的是哪套、点底部按钮确认。
   - **这一步要先发出去再等确认**。不要启动服务后一言不发地干等，也不要靠用户的“卡了？”来唤醒。
4. **等确认**：服务在后台运行；用户点底部按钮后命令行任务结束（会收到完成通知），结果在 `<workdir>/selection.json`（`{theme, name, mode, at}`）。任务结束前不要重复启动第二个服务；等待期间可以做不依赖结果的准备。超时退出时文件里 `timeout: true`，按“不改动”处理。
5. **判断是否调整**：选择的 `theme` 等于当前排版（`official` 或 `config.json` 的 `default_theme`）→ **什么都不做**，直接进步骤 4。否则：
   - `python3 scripts/apply.py <workdir>/content.json <theme> <workdir>` → `fragment.html`（全部内联样式，图片/视频位置留 `［图片 NN］` / `［视频占位：…］` 可定位占位段）
   - 在编辑器正文：全选现有正文内容，用原生粘贴事件把 `fragment.html` 作为 `text/html` 粘贴进去（标准 DOM 选区 + 原生 paste 事件，不写编辑器私有状态）。
   - 粘贴后核对：标题层级、列表、引用、代码块、表格、段序不变；`［图片 NN］` 占位数量与顺序和步骤 1 的媒体清单一致。
   - 接着步骤 4 按 `［图片 NN］` 占位逐个上传图片（插入后删除占位段），视频占位同理。
6. **落地风险**：编辑器可能清洗部分内联样式。最终以步骤 6 保存读回为准；若样式没有保留，保留原官方排版并如实告诉用户，不宣称已套用。

## 保存成功后的「预览」扫码（真实效果）

正文已按选定样式落地并在步骤 6 保存读回通过后（或用户要求扫码看真实效果时），交付前用公众号编辑器自己的「预览」把真实手机端效果递给用户。只打开预览二维码，**不发送手机预览消息**，不填微信号，也不点任何发布/群发入口。

1. 在已保存并读回的同一草稿标签页，找到可见的 `#js_preview button`（文字「预览」，`span#js_preview`），用程序化/原生点击一次。等待/轮询（最多约 8 秒，弹框和二维码可能异步加载），直到可见的 `div.weui-desktop-dialog`（标题「预览」）中出现 `img.preview_qrcode_img`（约 220×220 的 `data:image/png;base64,...`）。
2. 解出二维码内容：优先在页面里用 `BarcodeDetector` 对 `img.preview_qrcode_img` 调用 `detect()` 取 `rawValue`，得到形如 `https://mp.weixin.qq.com/mp/previewdraft?...&tempkey=...` 的临时预览链接。参考片段：
   ```js
   const img = document.querySelector('div.weui-desktop-dialog img.preview_qrcode_img');
   const det = new BarcodeDetector({ formats: ['qr_code'] });
   const raw = (await det.detect(img))[0]?.rawValue;
   ```
   若 `BarcodeDetector` 不可用：把该 `<img>` 的 `src`（data URL）写到临时文件，再运行 `python3 scripts/decode_qr.py <file>` 解出链接。
3. 在终端/回复里展示二维码：运行 `python3 scripts/qrterm.py --plain "<预览链接>"`（半块字符版；不要用 `--quad`，1:2 终端会变形扫不出），把输出**原样放进回复的代码块**（Bash 单行输出会被折叠，看不全），并提示「微信扫码预览真实效果（临时链接，短时有效）」。不要只说“已生成二维码”或只打印原始 ANSI 输出。
4. 关闭预览弹框：只点该弹框内（`img.preview_qrcode_img.closest('.weui-desktop-dialog')`）的 `button.weui-desktop-dialog__close-btn`；页面可能有其它隐藏弹框，不要点错，也不要关用户的其它标签。
5. 安全边界：`previewdraft` 链接带 `tempkey` 会话参数、短时有效，只在当前对话终端给用户本人扫码；**不要写入文件、Skill、公开仓库或任何外部服务**，也不要放进通用交付文案。

## init：全局默认排版

用户输入 `/wechat-article-draft init` 时，**不碰任何草稿**，只改本技能自己的默认主题（`~/.claude/skills/wechat-article-draft/config.json` 的 `default_theme`）：

```
python3 scripts/mock_article.py <workdir>
python3 scripts/serve.py <workdir> --mode init --port 8765 --timeout 540   # 后台运行
```

- 示例文章是自拟的虚构内容（`mock_article.py`），不使用用户任何真实文章。
- 预览页标题是「默认排版设置」，初始勾选当前 `default_theme`，底部按钮是「设为默认排版」。
- **同样按上面第 3 步：起服务后立刻把 `<workdir>/qr.txt` 的二维码贴进回复，先告诉用户扫码/打开地址，再等确认**——不能前台阻塞、不能只丢一句“已启动”。
- 确认后 `serve.py` 写入 `config.json` 并打印 `已写入全局默认排版：<key>`；告知用户即可，无需再进编辑器。
- 之后普通文章流程的初始勾选就是这里的 `default_theme`；把它设回 `official` 即恢复官方默认。

### `init pc`：电脑浏览器直接打开（不输出二维码）

用户输入 `/wechat-article-draft init pc` 时，同样不碰任何草稿，改用：

```
python3 scripts/mock_article.py <workdir>
python3 scripts/serve.py <workdir> --mode init --pc --port 8765 --timeout 540   # 后台运行
```

- `--pc` 跳过二维码：不渲染、不打印、不写 `<workdir>/qr.txt`；终端只打印 `http://127.0.0.1:8765/`，并用系统 `open -g`（Linux `xdg-open`）在**后台新标签页**打开预览页，不抢前台标签。
- 预览页与手机扫码是同一套页面，`pc=True` 时呈 **PC 版式**：左侧主题下拉面板 + 右侧 677px 宽的公众号网页版正文列（标题 25px、字号与网页版一致），切主题即时生效；底部按钮仍是「设为默认排版」。
- 右上角固定「电脑 / 手机」视图切换：点「手机」切回移动端阅读版式（`body.pc.phone-view`，414px 宽正文列），再点「电脑」切回 PC 版式（677px）；选择记在 `localStorage` 的 `wxPreviewView`，刷新后保持。切视图不重渲染正文，主题选择不丢。
- 右上角同时有「浅色 / 深色」切换（手机扫码页与 `init pc` 的 PC 页都有）：默认跟随系统 `prefers-color-scheme`，点选后记在 `localStorage` 的 `wxPreviewMode`；切换只替换正文为对应深浅色模板，主题选择不丢。

## 浅色 / 深色与官方底色（2026-12-18 实测）

- 官方公众号文章页实测：**浅色** 页面底 `#ffffff`、正文/标题文字 `rgba(0,0,0,0.9)`；**深色** 页面底 `#191919`、主文字 `rgba(255,255,255,0.8)`、次要文字 `rgba(255,255,255,0.55)`。
- 预览页整页背景直接使用 `--wx-bg`（浅 `#fff` / 深 `#191919`），**不再用灰色画布 + 白色手机容器**，也不显示手机壳边框/状态条；PC 与手机视图、扫码页与 `init pc` 全部一致，避免与官方白边/深色底冲突。
- 深色模式下正文由 `preview.darken_html()` 逐元素做颜色转换（近似官方 `js_darkmode` 规则），关键是**按元素自身的实际背景决定文字颜色**：
  - 元素自带背景（含从父级继承的有效背景）在深色下仍是亮色（如荧光绿块、亮黄标签）→ 其上文字保持原深色，绝不转成浅灰；
  - 背景被转暗或无背景（落在 `#191919` 页面上）→ 文字转浅灰/白；
  - 浅底卡片→同色相暗底、彩色强调色提亮；图片/视频本身不变。
  之前只按 `color:` 声明一律转浅，导致荧光绿块上的黑字被改成浅灰（对比度崩掉），已修正。根节点/预览面板/确认条/下拉/返回顶部按钮都有深色样式。
- 回复里只需说「已在浏览器新标签页打开预览页，选好点底部『设为默认排版』」，**不要再贴二维码**。若自动打开失败或用户想手动打开，地址是 `http://127.0.0.1:8765/`；可加 `--no-open` 只跳过二维码不自动开标签。
- 确认逻辑不变：`/api/confirm` 写 `selection.json` 并更新 `config.json` 的 `default_theme`。

## 已发布页面的实测结论（2026-12-18，对照真实上线文章）

用真实已发布文章（`mp.weixin.qq.com/s/...`）对照 `rich.py` 输出，平台在「草稿保存 → 发布」之间会重写正文，规律如下，`rich.py` 已按此收敛：

**会被丢掉 / 改写**
- `linear-gradient` / `radial-gradient`：发布后全部变成 `background-image:none`，渐变色不显示。→ 主题里不再用渐变；要双色/多色装饰时改用多个 `flex` 子元素各自 `background` 实色。
- 纯白 / 近白底（`#fff`、`#fffdf6`、`rgba(255,255,255,.7)`）：被判为「与官方白底重复」而删除，卡片会变透明。→ 卡片一律用带明显色调的实色（如 `#fdf3e4`、`#f7f4ff`、`#fdeaf2`）。
- `border-radius:50%`：圆角丢失，圆形变方块。→ 一律写成按宽度折算的 px 圆角（`rich.py` 的 `_radius_px` 自动转换）。
- 没有内容的装饰节点（空 `span`）：被清空。→ 装饰 span 必须带 `&nbsp;`（`rich.py` 输出时自动补）。
- 同一元素重复声明的属性（`_mix` 拼接导致）：只保留最后一个，容易把想要的样式覆盖掉。→ `_attr` 先做 `_dedupe`，每个属性只输出一次。
- `white-space:pre` / 缩进空格：代码块缩进会塌。→ 代码行前导空格与连续空格转 `&nbsp;`（`_code_line`）。

**会保留**
- `box-shadow`（含硬投影）、`transform`（rotate/skew/translate）、`border`、`border-radius`（px）、`display:flex`、`overflow:hidden`、`letter-spacing`、`opacity`、`font-family`、`z-index`、单层 `background` 实色。
- 整篇正文**不要**加背景色：官方页面左右有白边，正文容器背景只覆盖中间一列，会与官方底色冲突。`root_st` 只留字体、颜色、行高、内边距。

**深色模式**：平台会注入 `js_darkmode__N` 类并用 `@media (prefers-color-scheme: dark) !important` 改写颜色/阴影。这是官方行为，不是样式丢失；核对样式时先把浏览器色彩方案切到 light（`emulate colorScheme=light`）再比对。

## 验证范围（截至 2026-12-18）

- 已本地验证：预览页渲染、主题切换、底部确认、`/api/confirm` 落盘 `selection.json`、`init` 写 `config.json`、终端二维码、`md_content.py` / `mock_article.py` / `apply.py` 产出；23 套主题均无渐变、无纯白底、无空装饰节点、无重复属性。
- 已在真实草稿与已发布页面验证：内联 `box-shadow` / `transform` / `border` / `flex` / px 圆角可保留；渐变与纯白底会被平台改写（已按上面结论规避）。

### 平台阴影陷阱（2026-12-18，草稿 22 软糖黏土实测）
- **避免 `box-shadow`，尤其是负向白色阴影**（如黏土风的 `-8px -8px 16px rgba(255,255,255,.95)`）：平台在深色模式会把它解析成亮边，造成元素两侧被裁；`box-shadow:inset 0 0 0 1px ...` 则会在表格单元格之间画出网格线。
- `rich.py` 输出前统一剔除所有 `box-shadow`，并给每个元素加 `box-sizing:border-box;max-width:100%`；引用用 `<section>` 而非 `<blockquote>`（后者会被平台重新注入 `border-left` 竖线）。
- 图片框与卡片改用**实色背景 + `border`** 表达层次，不依赖阴影：这样浅色/深色模式都不被平台改写。

### 平台深色模式表格边框（2026-12-18，草稿 22 实测）
- 平台在深色模式用 `!important` 给所有 `table/th/td` 注入 `border:1px solid #4c4c4c`，内联写 `border:none` **打不过**（computed 仍是 1px/2px 实线）。所以表格横线/竖线不是我们写的，是平台样式表。
- 解决：`rich.py` 的表格改用 `section`+`flex` 模拟（每列 `flex:0 0 <colw>`），**完全不使用 `<table>` 标签**，平台就不会注入边框。
- 图片：平台会给 `img` 的父节点注入 `text-align:center` 并改 img 尺寸（带 `!important`），但保留外层 section 的 `background`/`padding`/圆角。图片背景卡片要加在**图片外层 section** 上，不要指望控制 img 自身。


### 真实深色模式的块背景（用户问时直接答）
- 微信夜间会**自动压暗正文里所有浅色块**（淡紫/米色/粉底会变灰紫、灰褐、灰粉），文字也可能跟着变灰；这是官方 `js_darkmode` 行为，不是模板写错，也不是阴影。
- 公众号正文写不了 `@media` 夜间变量；硬写夜间色会破坏白天效果。**浅色正确就保持现状**，夜间交给微信处理。我们模拟预览的深色是近似规则，和真实有差异属正常。
- 模拟深色已按真实观感调过：浅色块压成灰褐/灰紫、暖色边框降亮、代码块保留深棕底。
