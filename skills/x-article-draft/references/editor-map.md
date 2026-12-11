# Markdown 与 X 原生格式

以下是 2026-12-07 在用户现有 Chrome 的 X Articles 编辑器实测/观察结果，不是永久 API 契约。每次先观察当前 UI，英文/中文文案和 selector 都可能变化。

## 格式映射

| 来源 | 处理 | 检查点 |
|---|---|---|
| 第一行一级标题 / 明确指定标题 | 单独标题字段 | 不在正文重复标题；标题不明确才询问 |
| 正文 `##` / `###` | Heading / Subheading | 当前样式菜单只有 Heading、Subheading、Body。编译器将 `##` 映射 h1、`###` 映射 h2；更深标题降到 h2 并给警告 |
| 段落、列表、强调、引用 | 富文本粘贴，检查原生块/样式 | 不是保留 `##`、`**`、`-`、`>` 的字面源码 |
| 行内代码 | 尝试富文本 code，检查实际呈现 | 字符必须保留；X 不支持时说明格式降级，不能把命令改写成别的字 |
| 围栏代码 / 缩进代码 | Insert → Code | 原生 Code 文本字段；代码语言仅选当前 UI 真正支持的选项，不以“输入了语言名”冒充已选择 |
| Markdown 表格 | Insert → Table，再 Edit block | 原生表格编辑弹窗可填 Markdown。不能把管道字符表当普通段落留在正文 |
| 单独段落中的图片 | Insert → Media | 原位上传；一处引用对应一处展示。重复引用不擅自去重；不把多张全幅图变为裁切相册 |
| 明确指定的封面 | 独立封面上传和 Apply | 当时封面 fileInput 接受 JPEG/PNG/WebP；用实际 accept 校验。不要把封面再贴一次，除非源稿明确要重复 |
| 分隔线 | Insert → Divider | 确认为原生 DIVIDER，不用三个横杠伪装 |
| 用户要求嵌入的 X 帖子 | Insert → Posts | 输入指定 URL，等待结果，点该帖的整体选择项；不要误点 Like/Repost/Reply/Share |
| 用户要求的外链卡片 | Insert → Link preview | 先观察当前表单并验证预览。普通链接默认仍是链接，不自动批量转换 |
| GIF / LaTeX / 视频 | 按明确要求和当前 UI 单独处理 | 本 Skill 没有把这些类型当成已逐一实测的默认能力；不把图片/公式降级后悄悄宣称还原 |

## 当时观察到的控件（使用前重新定位）

- 编辑器：`div[data-testid="composer"]`，DraftJS contenteditable。
- 标题：`textarea[placeholder="Add a title"]`。
- 工具栏 Insert：按钮当时的 aria-label 是 `Add Media`，可见文本是 `Insert`。
- Insert 原生项：Media、GIF、Posts、Link preview、Divider、Code、LaTeX、Table。
- Code 文本字段：`textarea[name="code-input"]`；创建按钮 `Insert`，编辑按钮 `Update`。当时 maxlength=10000，执行时读当前值并按 UTF-16 长度检查。
- Table 网格按钮示例：`Insert a 3 by 2 table` 表示3行2列。超过网格显示范围的表格可先建小表，再通过原生 Edit block 的 `textarea[name="markdown-input"]` 填完整表格，不能截掉剩余行。
- Media 菜单先打开上传弹窗，再向弹窗内 file input 上传；菜单项本身不一定直接打开系统文件选择器。
- Posts 字段当时名为 `TweetByUrlInput`。填 URL 后可异步出现匹配项；弹窗还会显示点赞/书签列表，不要收集或批量导出这些无关个人信息。
- Preview 仍可明确显示 Draft 和“Only you can view this unpublished Article”。
- 编辑器 More 观察到 Delete Article。Publish 按钮没有足够证据证明一定先弹确认；**不点击试探**。

## 字符与组件核对

代码的 `pre.textContent` 可能把 TAB 展开为四个空格，不能据此断定原文已损坏或保证原文字节一致。精确核对用原生 Edit block 的代码字段；受限只读辅助也可核对原生 MARKDOWN 实体中的源码。不要为了让展示哈希相同而替换用户的 TAB。

不要通过所有 `img` 的数量推断正文配图数：Posts 卡片也有作者头像、缩略图等。区分 MEDIA、TWEET、MARKDOWN、DIVIDER 等原生组件，或按每个目标媒体块核对。

图片原始尺寸与 X 处理后的尺寸/字节可能不同。验收看正确的原图选择、位置、内容、比例、可读性和刷新后远端保存，不能把 X 压缩后的图片宣称为原字节不变。

## 本次实测范围

已实测：原生 Code、Table、Posts、Media、Divider；先清锚点再插入；标题前文→空段→Table 的安全清理；Code→空段→Table 的相邻清理；TAB 原文保留；刷新持久化和 Draft Preview。

仅发现菜单、未完整实测：Link preview、GIF、LaTeX；最终发布/可见范围/订阅设置没有提交测试。未来执行遇到这些路径必须现场验证，不虚称已覆盖。
