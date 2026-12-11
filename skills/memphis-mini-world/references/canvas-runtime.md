# Canvas确定性运行时与导出契约

## 1. 最小项目接口

这份契约指导每个场景的画面程序。v1.1.0另附通用导出/版本/审计脚手架，实际命令和桥接接口见 `production-workflow.md`；它不包含自动绘制场景的引擎。新项目schema v2，旧项目不自动迁移。

```text
memphis-<scene>/
├── index.html                  # 1080画布；播放/采样/导出控件放在画布外
├── scene.js                    # 场景、投影、镜头、角色、遮罩与frame(i)
├── scene.json                  # 从技能模板填写，不能残留空主题或auto投影
├── audio.py                    # 代码合成配乐、环境与事件音效
├── export_server.py            # 必要时实现：仅本机导出、审批与帧校验
├── assets/
│   ├── references/             # 冻结的参考图及其记录
│   └── fonts/                  # 如果使用特定字体，冻结可合法使用的字体文件
├── preview/
│   ├── frame-000048.png        # 4张原尺寸样帧
│   └── contact-sheet.png       # 2×2拼图
├── review.json                 # 局部认可、当前整版批准，不计入自身摘要
├── production.json             # 生产阶段、工具摘要与验收，不参与视觉版本
└── final.mp4                   # 仅批准后生成
```

保留用户已有文件；不要把用户工作目录改造成新框架。临时全量帧、测试输出和中间PCM/WAV按宿主规则放 `.agent-work/<任务名>/`，不散落根目录，不写进技能目录。

使用本地HTTP服务时仅绑定 `127.0.0.1`。端口由可用环境决定，不硬编码依赖另一个项目的端口。启动前检查依赖，不无提示全局安装包或替用户改浏览器安全设置。

## 2. 唯一时间源

默认宽高1080，fps60，N1200。视频帧只允许整数 `i ∈ [0,1199]`。

```js
function frame(i) {
  if (!Number.isInteger(i) || i < 0 || i >= config.format.frameCount) {
    throw new RangeError('invalid frame index');
  }
  const t = i / config.format.fps;
  const u = i / (config.format.frameCount - 1);
  // 清空并画不透明纸面，再按t/u计算整帧。
  // 世界、演员、投影、遮罩和文字每次都从相同配置直接求值。
}
window.frame = frame;
```

`frame(i)` 必须同步、无副作用，输入相同i时像素相同。异步资源预加载只在初始化时做，完成后再允许调用它。

- 不用 `Date.now()`、`performance.now()`、帧间delta、无种子的 `Math.random()` 驱动画面。
- 不在 `frame(i)` 里增减位置、更新随机数状态、消耗粒子或依赖之前绘制的内容。
- 不用 `setInterval`、物理引擎逐步积分、真实音频播放进度或未受控CSS动画作为导出时钟。
- 预览可用requestAnimationFrame来选择应显示的i，但真正的绘制仍只由 `frame(i)` 完成。
- 初始化等待字体与本地素材加载完成，再显式报告 `window.sceneReady = true`；资源失败要报错，不用空字形继续出片。

## 3. 固定随机性

无用户种子时，使用NFC规范化的场景文字、按输入顺序排列的实际参考文件SHA256，以及styleVersion构成种子材料。最终将计算得到的32位无符号整数写入 `scene.json.seed`。

```js
function fnv1a(text) {
  let h = 2166136261;
  for (const byte of new TextEncoder().encode(text)) {
    h = Math.imul(h ^ byte, 16777619);
  }
  return h >>> 0;
}
```

种子只在初始化用于布局、配色、纹样和角色参数。把生成结果缓存成不变对象；或者用 `hash(seed, objectId, channel)` 按对象寻址。改变绘制顺序不能让一整片场景随机换颜色。

运动使用解析表达式，例如：

```js
x = startX + speed * t;
y = baseY + amplitude * Math.sin(omega * t + fixedPhase);
```

需要路径时使用固定控制点的Bezier或显式分段函数；接触、停顿、转身和反应均从事件时间表计算。

## 4. 分层渲染

从后到前的推荐顺序：

1. 不透明暖白纸面。
2. 独立世界缓冲：地形/路网 → 建筑和树 → 角色/交通 → 飞行物及合理投影。
3. 对世界缓冲应用固定屏幕空间的颗粒窗口。
4. 将已遮罩的世界绘到主Canvas。
5. 屏幕空间的小几何签名与三行图注。

镜头变换仅影响世界。缓冲Canvas可以在现有可见页面中离屏绘制；这不是另起无头浏览器。画布内部像素固定1080×1080，不乘设备像素比；CSS可以缩放显示，但导出必须取Canvas像素，不能靠视口截图凑尺寸。

等轴侧物体按统一的深度键排序；地面投影与物体共用坐标，不允许建筑前后面乱序闪跳。静态地形/重复纹样可缓存，缓存不得引入对上一帧的依赖。

## 5. 镜头与窗口

镜头中心、缩放、角度都由线性归一化时间u求值；世界范围须覆盖整条镜头轨迹。环境动作使用各自固定相位，不能整个世界同步摆动。

默认开合关键帧：

```js
function smoothstep(a, b, x) {
  const q = Math.max(0, Math.min(1, (x - a) / (b - a)));
  return q * q * (3 - 2 * q);
}
const { introEndFrame, outroStartFrame } = config.window;
const lastFrame = config.format.frameCount - 1;
const reveal = smoothstep(0, introEndFrame, i)
  * (1 - smoothstep(outroStartFrame, lastFrame, i));
```

首帧和lastFrame的世界都不可见。修改规格时同时换算开合区间，不能继续写死1199。模板以2.4秒展开为起点，按场景选择，不把一次2.6秒锁成全局值。审阅帧/封面和播放起点分开；真实按钮从0帧起播，动态验收见 `motion-and-review.md`。

遮罩建议：以窗口中心缩放圆角矩形的可见范围，对边界的有符号距离求覆盖概率；用固定的像素/细粒哈希阈值决定细颗粒可见性。内部概率为1、外部为0，仅在窄边界带变化。完整展示期缓存稳定遮罩，开合期改变边界，而不是每帧重撒随机噪点。

检查半透明边缘的预乘alpha，不能合成出白边或黑边。图注单独根据开合进度淡入淡出；不能跟着窗口缩成难读的小字团。

## 6. 坐标图注

`coordinates.mode`：

- `verified-approximate`：有用户提供或可引用资料支持的近似地理锚点；保留 `source`。
- `illustrative`：虚构、拼合、地点不明；画面持续标“示意坐标 / Illustrative”，默认锚点可为0°,0°，不暗示是真实地点。

以相对镜头中心的局部东/北位移，近似换算：

```text
lat = anchorLat + northMeters / 111320
lon = anchorLon + eastMeters / (111320 * cos(anchorLat))
```

明确世界到米的近似比例。接近极点时不要用退化的cos除法；改用稳健转换或示意模式。处理经纬度范围、N/S/E/W符号，避免出现“-30° N”这样的双重方向。

这只是艺术化镜头中心标注，不是从参考照片恢复出的测绘数据。

## 7. 事件时间表

同一份 `scene.json.events` 驱动动画和声音；每个事件有：

- `id`：稳定唯一标识。
- `startFrame` / `contactFrame` / `endFrame`：整数，`0 ≤ start ≤ contact ≤ end < N`。
- `actor` / `action` / `reaction`：说明动作与因果关系，不能只是“播放动画”。
- `sound.kind` / `sound.gainDb`：与场景一致的合成音效。

默认首个接触/转折靠近5秒，第二个靠近12秒，按实际fps换算。声音以contactFrame为基准，不从另一随机列表猜时间。持续声音的起止也记录在配置中。交互角色共用纯actorsAt函数；安全审计用实际有方向包围体、地面层、双向信号和清空缓冲，禁止独立测试路径。

## 8. 可见Chrome导出，而不是实时录屏

优先通过现有Chrome会话打开本地预览。可以用宿主的页面工具执行有界的导出，也可以在预览页提供画布外的“生成四帧”“导出全片帧”按钮，通过原生UI点击。后一种方式不要求为了自动化开启Apple Events脚本权限。

优先使用 `scripts/export_server.py` 与 `scripts/export-frames.mjs`，接口详见 `production-workflow.md`。先测少量批准样帧吞吐；默认同步PNG编码，避免后台toBlob空闲调度。使用自己的本地导出接收器时也须保证：

- 同源、本机地址；校验Origin和任务令牌，不能开放任意跨域写文件。
- 只接受本任务的合法整数帧号、PNG类型和合理大小；文件名由服务器生成，拒绝路径穿越。
- 未批准时只接受配置中的4个预览帧，拒绝全量导出请求。
- 全量导出前再次验证当前版本与批准摘要一致。
- 每帧 `frame(i)` → 取得PNG → 等待保存确认，再按有界批次继续；不能一次制造1200个未等待的大请求。
- 导出期间锁定对应配置和源码，不允许热更新混入中途帧；摘要前后不一致则整批无效。
- 支持进度、取消、文件锁和分批检查点，不依赖后台RAF、setTimeout或PNG空闲回调充当导出时钟。
- 中断后先核验同版输入、已有帧文件和生产工具摘要再恢复；错误保留history，但恢复/完成后不残留当前error。

工具连不上现有Chrome时停止浏览器相关步骤并说明需要的授权/连接/点击操作，不自动启动headless或独立profile。不要把后台标签页的截图不刷新直接当成绘图缺陷，也不要声称看见没有实际观察到的画面。

## 9. 预览版本与批准记录

新项目由 `scripts/project_contract.py` 单一计算visualRevision、audioPlanRevision、productionRevision。前者涵盖所有声明的画面配置/源码/字体/素材，声音计划单独绑定，生产工具和编码设置单独记摘要。完整边界见 `production-workflow.md`，不要靠某个文件名决定是否遗漏新依赖。

review、生产状态、日志、输出和缓存不参与视觉摘要。用 `assets/review-template.json` 初始化记录，包含sampleFrames、四个samplePixelHashes、实际checks、acceptedElements、feedbackImages和fullApproval。acceptedElements只约束已认可局部，不能解锁全量导出。

只有当前对话真实用户批准当前整版后，才写status approved和fullApproval：同一visualRevision/audioPlanRevision、用户原话、实际时间。恢复会话仍须核对真实授权；脚手架没有批准命令或批准接口，不能凭文件自签。

视觉、活动素材或剧情变化需要重出受影响样帧；声音计划变化须重新确认，纯生产脚本修复需证明未改画面/声音计划及已有帧。已有schema v1项目保留原批准契约，不因为技能升级改写它。

## 10. 编码与元数据

默认规格确认后导出连续的 `%06d.png`，从 `000000.png` 至 `001199.png`。用户明确覆盖规格时，帧号范围、`-framerate`、`-frames:v`、`-t`、音频长度和验收值必须一并从scene.json重算，不能只改配置却沿用默认命令。确认帧数、尺寸与编号没有缺失，再执行对应实际路径的编码命令；下面仅为默认规格示例：

```bash
ffmpeg -framerate 60 -start_number 0 -i "$FRAMES/%06d.png" \
  -i "$AUDIO_WAV" -map 0:v:0 -map 1:a:0 \
  -frames:v 1200 -t 20 \
  -vf "scale=in_range=full:out_range=limited:out_color_matrix=bt709,format=yuv420p" \
  -c:v libx264 -preset medium -crf 18 \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv \
  -c:a aac -b:a 192k -ar 48000 -ac 2 \
  -movflags +faststart "$PROJECT/final.mp4"
```

先编码到任务证据目录的候选MP4，验证后才发布final.mp4。原始PNG与批准RGBA严格一致；有损编码对照相同BT.709/范围/YUV420基线，分开色度采样和编码损失。`scripts/media_checks.py` 提供元数据与同格式比较辅助函数，但不证明听感或动态已实际观看。

不能用 `-r` 事后复制低帧率动画来假装60fps。源帧必须真正在各自时间点绘制。容器可能因为AAC编码延迟略长于20秒；验证视频流为1200帧、60fps和20秒，并单独检查音频起点/长度，不能只凭容器duration就断言音画一致。
