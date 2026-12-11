# 生产脚手架与版本分层 · v1.1.0

这些工具是新项目可复用的本地接收器、只读预检、现有Chrome导出器和审计函数，不是自动生成场景、配乐或完整成片的引擎。场景绘制、预览交互、四帧拼图、场景声音仍由代理实现。不要把工具测试通过说成新场景已端到端验收。

## 1. 新旧项目边界

新项目采用 `assets/scene-template.json` 的schema v2。现有schema v1作品沿用原实现和批准记录；工具会明确拒绝，不自动迁移、改styleVersion、重写批准或重新出片。技能升级不应改变已确认成片。

工具依赖Python 3.9+、Pillow、Node.js 22；部分媒体比较函数可用现有numpy。编码依赖ffmpeg/ffprobe。不要静默全局安装依赖。当前通用预检接受整数fps；用户指定其他时钟时须实现对应适配，不偷偷四舍五入或改回60fps。

## 2. 三类版本

| 名称 | 纳入内容 | 变化后的处理 |
|---|---|---|
| `visualRevision` | 画面配置、事件动作/时间、明确列出的运行时与素材依赖 | 重出受影响样帧并重新确认整版 |
| `audioPlanRevision` | 已约定的声音方向、音频参数、事件声音和接触帧 | 不借制作阶段改声音方向；变更需用户确认，视觉没改可复用原样帧 |
| `productionRevision` | 上述两版、生产设置及已存在的生产脚本 | 保留生产证据；不因此擅自改变已批准画面/声音计划 |

`project_contract.py` 是这些摘要的单一实现，既不写文件，也不授予批准。视觉事件中的 `sound` 单独进入声音计划。`review.json`、阶段状态、日志和输出文件不参与视觉版本，不为了记录进度改冻结配置。局部确认也写review，不写scene配置。

`production.inputs.visual` 与 `production.inputs.assets` 必须列全依赖，不靠某个固定文件名判断是否影响画面。允许项目内glob，拒绝越界/隐藏路径和逃逸symlink；静态script/import/CSS引用会辅助核对，动态加载仍由作者明确声明。运行时依赖须本地冻结，不用远端CDN。负反馈图放任务证据区，不混入活动素材。

生产源码可在用户批准后实现；其内容必须兑现已确认的声音计划，不改事件或画面。把项目内脚本加入 `production.sources`，同时记录全局工具的实际摘要。导出期间这三版及接收器工具版本均须稳定。

## 3. 基本使用

以下 `SKILL` 是实际安装目录。由代理填真实项目、证据目录和可用端口，不让用户填写内部JSON。

```bash
SKILL="$HOME/.agents/skills/memphis-mini-world"
python3 "$SKILL/scripts/project_contract.py" --project "$PROJECT"
python3 "$SKILL/scripts/export_server.py" --project "$PROJECT" --work-dir "$WORK" --port "$PORT"
```

WORK遵守宿主 `.agent-work/<任务名>/` 规则，不放素材目录。PORT也可为0，由服务器输出实际端口。服务器只绑定127.0.0.1，不启动浏览器，不打开新profile，不自动写批准。

在用户现有可见Chrome中打开本地URL。没有可访问的现有会话时，说明需要的连接/用户点击；不启动headless、独立浏览器或改安全设置。

## 4. 页面桥接接口

正式画布 `id="scene"`；所有画面都由同一同步 `window.frame(i)` 绘制。暴露：

- `window.sceneReadyPromise`：字体和素材就绪后完成。
- `window.pauseScenePreview()`：真正取消预览RAF/其他选帧调度；静态页也需提供空实现。
- `window.sceneLoadedRevisions`：页面本次加载时的视觉/声音计划版本，初始化一次，不在导出前覆盖成最新值。
- 可操作控件标 `data-memphis-control`；手动播放/拖动处理器在 `window.__memphisFullExport` 存在时不改帧。

初始化示意（是集成片段，不是一套已经存在的完整播放器）：

```js
await window.sceneReadyPromise;
const state = await (await fetch('/api/state', {cache: 'no-store'})).json();
window.sceneLoadedRevisions = {
  visualRevision: state.visualRevision,
  audioPlanRevision: state.audioPlanRevision
};
// 播放按钮调用 playFromFrame(0)，而不是从第一张审阅帧起播。
```

## 5. 四帧与批准

GET `/api/state` 返回当前版本和短期任务令牌；不要把令牌写进日志或报告。

保存正式四帧时，逐帧 `frame(i)` → 取RGBA SHA256 → 无损PNG → POST `/api/frame/<i>`，请求头为 `Origin`（浏览器自动）、`Content-Type: image/png`、`X-Memphis-Token`、`X-Visual-Revision`、`X-Audio-Plan-Revision`、`X-Pixel-SHA256`、`X-Export-Mode: preview`。只有配置中的四个索引可写到preview；不要用这个接口绕过批准导出全片。

先实际生成并查看 `preview/contact-sheet.png`，再POST `/api/preview/finish`，JSON包含 `samplePixelHashes` 与真实 `checks`。基础检查键：`repeat / outOfOrder / opaque / blankFirst / blankLast / startsAtZero / openingFromCenter / styleCalibrationReviewed / freshReload`；需要安全审计时还要 `motionSafety`。首次freshReload可为null，但全片批准前须为true。布尔声明不是测量证据，必须已运行对应检查、实际对照造型；接收器不替人眼判审美。

接收器校验四帧和拼图后写 `awaiting_approval`，保留局部认可，清除旧 `fullApproval`。代理展示拼图并停止。只有真实用户明确批准当前整版后，代理才在review记录：

```json
{
  "status": "approved",
  "previewRevision": "当前visualRevision",
  "audioPlanRevision": "当前audioPlanRevision",
  "fullApproval": {
    "visualRevision": "同上",
    "audioPlanRevision": "同上",
    "userMessage": "真实用户批准原话",
    "at": "实际批准时间"
  }
}
```

这里省略的sampleFrames、四个像素摘要和checks保留原记录，不能用示例空值代替。工具不能证明对话里存在授权；恢复任务时仍核对真实消息。“车和楼可以”只记acceptedElements，不解锁全片。

## 6. 精确导出与恢复

```bash
node "$SKILL/scripts/export-frames.mjs" --project "$PROJECT" --work-dir "$WORK" --url "$URL" --probe
node "$SKILL/scripts/export-frames.mjs" --project "$PROJECT" --work-dir "$WORK" --url "$URL"
```

- 只附着现有进程内URL精确匹配的唯一标签；不创建浏览器、context或target。
- macOS默认读取现有Chrome的DevToolsActivePort；其他位置通过 `--cdp-file` 显式指定。不可访问即停止。
- 先用四个批准样帧测实际吞吐，验证加载版本和四个RGBA；不保存全片帧。`--probe` 到此结束。
- 默认同步PNG编码，避免后台toBlob空闲回调瓶颈；时钟不是RAF、录屏或定时器。
- full模式每帧等待接收成功，接收器重新检查审批/版本/PNG；源帧存 `WORK/frames/<visualRevision>/000000.png...`，不覆盖正式preview。
- 每批记录连续索引、PNG与RGBA摘要。文件锁阻止同时导出；不会杀死其他进程。
- 标签导航、关闭、用户取消、版本变化或连接失败时失败停止，保留已确认批次；不要盲目等或切换headless。
- 在同版页面就绪后运行相同命令恢复。必须校验已保存文件摘要。错误进入history，current error在恢复/完成后清除。
- 纯导出修复需 `--exporter-fix-reason "真实原因"` 并验证已有帧；它不能绕过视觉、声音计划或生产输入变化。

导出器结束只表示原始帧完成，会明确标 `stage: frames-only`；不是成片完成。不要在这个阶段说“视频已出”。

## 7. 声音、编码和正确验收

声音按 `audio.md` 从同一事件表合成。`media_checks.py` 提供采样数/帧时钟、FFmpeg尾随日志JSON解析、流元数据和同格式画质比较；它不代替听感或动态观看。

- 帧数、fps、尺寸、时长、PCM采样数、声道均从scene读取；不复制某项目的1200/960000到所有场景。
- 先写任务证据目录内的候选MP4；通过必要验证后再发布 `PROJECT/final.mp4`，不静默覆盖用户文件。
- 编码明确BT.709矩阵、limited视频范围与yuv420p；比较基线采用相同转换。原始PNG对RGBA，压缩视频不要求RGBA相等。
- 对相同采样帧分别记录“源RGB到成片”“源RGB到未压缩YUV420基线”“YUV420基线到成片”，不要把固有色度损失误判成编码故障，也不在失败后随意降低阈值。
- 帧连续性与完整解码、四个原始样帧一致性、首尾收回、事件同步、最终AAC响度/真峰值均须验证。阈值按格式和场景说明，不把某项目PSNR/SSIM值固定成全局标准。
- 复用候选编码或检查结果时，先校验输入、工具、候选文件、音轨及检查证据摘要；只补受影响检查，不重做已核验的全部渲染。
- 生产状态以实际机器记录为准，阶段文字从状态派生，不在已完成后仍显示“待批准”。旧过程记录只作历史。
- 未实际试听或未连续观看整片，照实标注；程序元数据通过不等于听过、看过。

## 8. 技能自身测试

从任意目录运行；测试用临时合成项目和localhost，不启动Chrome、不碰用户成片：

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s "$SKILL/tests" -p 'test_*.py' -v
node --test "$SKILL/tests/"*.test.mjs
```

这些是脚手架协议/几何/安全测试，不是新主题的浏览器端到端验收，也不是自动审美评分。
