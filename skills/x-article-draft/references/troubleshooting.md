# 故障处理

## 后台优先：pi-chrome 与 Chrome DevTools MCP

目标是**不抢用户前台、不接管系统鼠标**。只操作已授权的现有 Chrome 会话和精确目标标签；先用当前集成列出/观察标签，确认 tabId 或 pageId、草稿 URL 与 draftId，再对该目标使用页面级控件。每个动作后读取目标页状态。页面级操作不等同于把浏览器窗口置前。

- **pi-chrome plugin (`chrome_*`)**：用 `chrome_tab list` / `chrome_snapshot` 找到目标，通过 tabId 调用页面工具；不要调用 `chrome_tab activate`。若隐藏页的可信输入或编辑器焦点确实失败，且没有用户正在该页输入，可对同一 tabId 使用页面的 CDP session 调用 `Emulation.setFocusEmulationEnabled({enabled:true})`。这只是该目标的 renderer focus emulation，不是激活标签或移动系统指针。不要调用 `Target.activateTarget`、`Page.bringToFront`，也不要更改 `/chrome background` 全局模式。
- **Chrome DevTools MCP (`mcp__chrome_devtools__*`)**：用 `list_pages` / `take_snapshot` 后按 pageId 调用 `click`、`fill`、`press_key`、`wait_for`、`evaluate_script` 等页面级工具；不要因它使用 pageId 就改用用户前台标签。当前常见的 `emulate` 工具设置视口、网络、配色等仿真参数，**不等价于** CDP `Emulation.setFocusEmulationEnabled`。只有当前 MCP 明确提供对精确 pageId 的通用 CDP 命令时，才可调用该 Emulation 命令；不要假设 `emulate` 能设置 renderer 焦点。
- 两种集成都先尝试其页面级操作；不要把页面内 DOM focus、selection 或受控字段写入和系统窗口激活混为一谈。Chrome DevTools MCP 没有可用 focus-emulation 命令时，使用当前页面工具可安全完成的操作；只有确认目标操作因隐藏页输入限制而无法完成后，才暂停并询问用户是否愿意手动置前，不要自动抢前台作为“修复”。

若本轮确实启用了 focus emulation，记录精确目标与启用动作；成功、失败、超时和取消路径都对**同一目标**发送 `Emulation.setFocusEmulationEnabled({enabled:false})`，并检查调用成功。发生 CDP 重连/超时后不要假定设置仍生效或已关闭：先重新观察目标；若 cleanup 的结果不确定，明确报告，不要影响其他标签。不要关闭一个本轮没有启用、且归属不明的 emulation 状态。

## 对话框只出现标题，字段暂时没有

X 的弹窗加载/布局可能依赖 requestAnimationFrame，隐藏标签会暂停。使用工具的 scoped wait；必要时 screenshot 促使渲染，再观察字段。不要因为一次 wait 超时就再次点 Insert/Create。

截图也可能截到加载中空白。组件解码/挂载后再拍正式检查图，不以加载中图作完成证据。

## 输入超时或字符错误

先读实际字段值。一次超时可能已经输入了一部分，盲重试会重复/拼接内容。

- 普通字段优先使用 chrome_fill 的替换语义，不用会追加的 chrome_type。
- 若真实输入在后台丢换行/重复字符，且字段已通过当前 UI 观察定位，可用该元素原型上的标准 value setter + `input` 事件替换整个值；随后读回原生字段逐字核对。
- 不用 innerHTML/innerText 硬改受控正文，也不直接写 React 状态。
- 代码包含 TAB 时，原生展示可能展开为空格。读 Edit code 字段或受限原始实体核对，而非把 TAB 改掉。

## 本地辅助脚本被页面 CSP 阻止

若把脚本文本交给页面内的 `eval()` / `new Function()` 被 CSP 拒绝，不关闭/放宽 CSP，不复制 nonce 规避限制，也不改浏览器安全设置。读取本地可信脚本后，把源码本身作为已授权 Chrome 执行工具的 expression（不是再包装成页面内字符串 eval），只在核实的目标草稿运行。脚本来源不明时不执行。加载失败不代表正文已修改，先观察状态再继续。

## 光标跑到文末 / 原位没有组件

不能只看 DOM Range。DraftJS 可能尚未接收选区，或者 focus 事件用旧光标覆盖了新范围。

1. 单独 focus，等当前 UI 提交。
2. 再定位目标锚点/块，建立准确选区。
3. 再一次调用中检查原生实时选区与预期 key/offset 一致，才打开 Insert。
4. 原生 Insert/Update 后等组件出现并核对位置，再执行后续 focus。

React fiber 的 `memoizedProps` 可能是旧 alternate。脚本 fallback 只读当前 DraftEditor 的 `_latestEditorState` 用于断言；不允许把旧缓存写回或通过私有状态直接构造原生组件。

## 上传菜单说没有文件选择器

Media 菜单可能只打开上传弹窗。先观察弹窗，再向弹窗内的 file input 上传。不要误用页面上另一个同名 fileInput（例如封面），也不要把视频混进图片批次。

## Tab 关闭、换页、会话过期

立即停止该目标的写动作。重新 list / snapshot 定位，不复用旧 uid。

用户关闭原稿标签，不为研究目的自动重开/覆盖它。要继续操作真实稿时，重新确认目标和授权。登录/验证码由用户处理，不读取登录凭据或复制会话。

## 任何内容/空段断言失败

不要继续下一个组件，也不要把已有问题藏进“已完成”。保留本次动作前的只读基线，说明差异。若明确是刚才一个动作造成，可通过编辑器 Undo 撤回该动作并再次核对；不能整篇回滚到旧快照，不能重写用户并行修改的内容。

在 TEST 中校准修复方法；原稿不是调试场。工具超时后的首选动作永远是观察现状，而不是再次写入。
