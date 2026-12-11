# Engine contract — 继承，而非重写

下列是 2026-12-03 已核对的 pdoom-video 接口索引；使用时打开 checkout 的 `app/src/engine/scene.ts`, `engine.ts`, `gl.ts`, `post.ts`, `app/src/timeline.ts`，以实际版本为准。没有核实的类型、默认值、方法签名不要写进调用代码。本文的项目隔离、回归流程和适配要求属于 Skill 策略。

## 原生调用链

`app/src/main.ts` 初始化 `Engine(canvas, makeTimeline)`；引擎加载音频/歌词/字体、生成 timeline、按需实例化 Scene。预览和导出都调用同一 Engine。场景绘制进 HDR target，处理重叠转场，再由引擎进行子帧累积和统一后期、输出。离线路径由 `app/scripts/render.ts` 驱动 Chrome export API，读取 RGB 帧并传至 FFmpeg。不要引入另一个仅用于播放或导出的场景实现。

## 场景与时间（真实字段索引）

- `TimelineEntry`: `id`, `load`, `start`, `end`，可选 `params`, `post`, `caption`, `maxSamples`。`load` 返回默认导出的场景类；当前 `timeline.ts` 使用 `import.meta.glob`。一个类可服务不同 entry，参数经 `ctx.params` 注入。
- `Scene` 的方法为 `init()`, `render(f, out)`, `reset()`, `dispose()`；继承原类，`render` 返回 `PostOverrides` 或 void。`out` 不是浏览器 canvas，而是提供的 Three.js render target，须完整写入。类上另有 `stateful`, `prerollMax`, `handlesTransition`, `tileMasked`。
- `Frame` 包含 `t`, `dt`, `lt`, `p`, `start`, `end`, `seeked`, `preroll`, `beat`, `bar`, `beatPhase`, `barPhase`, `a`, `under`, `tin`, `tout`。不要假设有 V1 自定义的 `frameIndex`, `width`, `height`, `audio` 字段；读取真实 `ctx.W/H` 和 `f.a` 等。
- `SceneCtx` 提供 renderer、audio、lyrics、comp、W/H、id、params、start/end 和 `mapTileMask` 等；查实际签名，不从本文推测。重叠默认由引擎过渡，自定义过渡需验证 `handlesTransition` 与 `f.under` 的采样；`--only` 按 timeline entry id 隔离，非任意模块名。
- `f.t` 和固定种子决定可重复画面；真实时钟只可用于播放器调度，不能作为场景视觉时间。离线 n/fps；状态模拟须按实际 `stateful` 和 `reset`/`preroll` 约定处理，并使用固定采样。强制做乱序 seek 测试。

## 图层、色彩和清晰度

- 复用 `FSPass`、`Layer2D`、`Compositor`、`makeRT`、`clearRT`（`gl.ts`）。Three.js / Canvas2D / GLSL 可以在同一 target pipeline 中协作。先看图层上传、sRGB 转换和混合方式，不能把显示空间值直接当线性颜色。
- 当前原生 `makeRT` 默认 HalfFloat RGBA；`W/H` 是 1920×1080 逻辑像素，`PW/PH` 是物理分辨率，`SCALE` 是输出倍率。`--scale 2` 为 4K 真渲染。自定义 9:16、其他尺寸、非 60fps 不是当前默认引擎参数：检查 gl/scale、Canvas2D、LineBatch、Shader、HUD、`main.ts` 和 `render.ts` 的相关硬编码，做最小统一适配；不能只改变 CSS 或导出分辨率声称重构完成。
- `post.ts` 统一 `PostParams` 与 `DEFAULT_POST`，包括 `bloom`, `bloomThreshold`, `bloomKnee`, `bloomRadius`, `halation`, `ca`, `grain`, `vignette`, `exposure`, `fade`, `flash`, `shake`, `zoom`, `invert` 等。用户要求只让某信号色发光时，检查真实阈值、颜色空间、soft knee、能量、tone shoulder、混合及实际截图；若需要严格颜色选择性，使用相应 mask 或适配，而不是只改一个阈值就宣称达标。其他风格按 treatment 设定，不套用原作危险橙。
- `type.ts` 的 `fitSize`/`layout` 等用于字体尺寸、字距、轮廓。测量 glyph 实际边界并检查整个动画范围，而非仅文字静止时。指定字体缺失必须报告，不把回退字体宣称成同一字体。
- 优先使用 `LineBatch` 或适合任务的真正线段绘制；查 `glsl/common.ts` 中逻辑像素相关工具，验证不同输出 scale。禁止用实体面片透明化冒充纯线框。

## 高质量子帧和离线渲染

原 `Engine.render` 提供曝光窗内的固定采样及自适应采样。自适应按 4、12、36、108、324 档逐步收敛，可按 32×32 逻辑像素 tile 或整帧 refinement；采样顺序并非时间递增。查 `ENGINE.md` 和 `engine.ts` 的实际实现、限制、参数。状态场景不能用自适应模式；固定采样也要验证预演。使用 `frameIdx(t)` 前查其 60fps 假设；不要按调用次数改变噪声。`tileMasked` 只用于符合真实采样/深度约束的 target，warp/远距离读取/宽 blur 等先确认禁用条件。不要为了追求采样数无条件开启所有特效。

草稿可以用少量固定样本；最终根据运动、GPU、用户画幅选择原渲染器的采样、`--shutter`、worker 和质量参数。用户指定精准两帧硬切时检查曝光跨界混合，必要时使用帧内稳定判定或经验证的 shutter 适配。不同 fps 要联动 frameIdx、预览步进、export still 默认 dt 等。不要以截图外观代替实际采样行为。

## 新项目移植步骤（Skill 策略）

1. 生成隔离工作区（固定 base revision），保留 engine、工具、LICENSE。若参考脏，工作区使用 committed revision；后续查证以该 base 或同版本的干净源码为准，不读错版本。
2. 创建新场景与 timeline；新数据、字体、资源放到真实 asset 路径。阅读 `audio-sync.md` 完成无歌词、音轨路径和时长适配。清理原歌、原场景入口、outro plates 和专属 HUD 等非新作品内容；避免改动通用 API。源项目本地参考保留原样。
3. 先建立一个短场景，安装工作区依赖并验证实际 Engine 调用、截图、seek，用户只要预览可不编码完整视频。
4. 全场景实测后执行 `compare_engine.py`，结合实际源码 import、渲染日志判断复用是否真实；记录每个修改与测试。哈希相同的未使用文件不构成引擎复用。

## V3 导演规划边界

新增 Scene/Shot/Event、motif_plan、energy_curve、camera、typography、handoff 均为 Skill 的设计与验收数据，不是 `TimelineEntry`、`Scene` 或 `Frame` 新字段。依照实际代码把镜头写为场景内时间求值，必要时分成多个真实 timeline entry，继续使用原生目标、采样和后处理。特殊投影、DOF、独立世界/相机时钟、通用相机工具只能在核查上游后最小扩展。不要因为引入导演词典就创建一套替代引擎。
