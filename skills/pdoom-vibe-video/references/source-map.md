# Source map — 以实际 checkout 为准

官方仓库：https://github.com/mexicat/pdoom-video 。本索引在 2026-12-03 对照公开 main 的文件与文档建立，未取得该次远程 HEAD，不能把日期当作 commit。运行时必须通过 `ensure_pdoom.py` 记录本地真实 revision；先核对文件与符号仍存在。路径均相对仓库根目录。任何项目专属适配都属于本 Skill 的执行建议，不是上游已实现功能。

## 优先读取路径

| 任务 / 疑问 | 第一入口 | 深入检查 |
|---|---|---|
| 运行环境、依赖、渲染命令 | `README.md`, `docs/ENGINE.md` | `app/package.json`, `app/scripts/render.ts`, `app/vite.config.ts` |
| 创意、镜头语义、母题、艺术约束 | `docs/TREATMENT.md` | `app/src/scenes/` 的有关场景，`_motifs.ts` |
| 场景生命周期、Frame、转场状态 | `app/src/engine/scene.ts` | `engine.ts` 的初始化、加载、frameFor、合成和 render 逻辑 |
| 新时间轴、参数化场景 | `app/src/timeline.ts` | `engine.ts` 的 `TimelineEntry`、`app/src/main.ts` 的初始化 |
| HDR、GLSL、2D 图层、混合模式 | `app/src/engine/gl.ts` | `glsl/common.ts`, `engine.ts`, `post.ts` |
| 颜色与选择性泛光、输出空间 | `app/src/engine/palette.ts`, `post.ts` | `gl.ts` 的 target/texture，`scripts/render.ts` 的颜色标记 |
| GPU 细线、线宽、世界/屏幕坐标 | `app/src/engine/lines.ts` | `gl.ts`, `scale.ts`, `glsl/common.ts`, `scenes/loss.ts`, `scenes/stack.ts` |
| 字体、字距、轮廓、排版 | `app/src/engine/type.ts` | `stroke.ts`, `scenes/hook.ts`, `scenes/dense.ts` |
| 缓动、种子、帧内稳定噪声 | `app/src/engine/util.ts` | `docs/ENGINE.md` 的采样章节；共享母题 |
| 节拍、频段、包络、自定义事件 | `app/src/engine/audio.ts`, `data/audio.json` | `analysis/analyze.py`, `engine.ts`, 真实场景调用 `f.a` |
| 歌词对齐、逐词/字进度 | `app/src/engine/lyrics.ts`, `data/lyrics.json` | `analysis/align.py`, `timeline.ts`, `scenes/prompt.ts` |
| 无歌词、自制 BGM、播放器与导出音频 | `app/src/main.ts`, `app/scripts/render.ts` | `engine.ts` init, `lyrics.ts`, `audio.ts`, `app/vite.config.ts` |
| 原作 HUD、P(doom) 指标和裁切框 | `app/src/engine/hud.ts` | `engine.ts`, `post.ts`, `docs/TREATMENT.md` |
| 子帧累积、自适应、状态预演、mask | `docs/ENGINE.md`, `app/src/engine/engine.ts` | `scene.ts` 的 stateful/tileMasked, `gl.ts` 的 SS_TAP, `util.ts` 的 frameIdx |
| 截图、区间预览、并行输出、GPU 兼容 | `app/scripts/render.ts`, `app/src/main.ts` | `engine.ts` 的 render/读回实现，`app/vite.config.ts` |

`engine.ts` 等简写均在 `app/src/engine/`；`scenes/` 在 `app/src/` 下。确认实际 `rg --files app/src`，不要凭索引假定所有文件永远存在。

## V3 导演与运动路由（新增，先确认实际 checkout）

| 问题 | 真实源码示例 | 规划参考 |
|---|---|---|
| 母题跨幕、稳定粒子 | `scenes/_motifs.ts` 的 `sparkParticles`, `docs/TREATMENT.md`, `scenes/open.ts` | `visual-motifs.md` |
| 3D 相机、roll、图表进峡谷 | `scenes/loss.ts` 的 `camera`, `setCam`, `render` | `camera-implementation.md`, `transitions.md` |
| 多镜头插值、跟拍、甩镜、速度 | `scenes/room.ts` 的 `keyAt`, `shotKey`, `camAt`, `smearAmt` | `camera-techniques.md`, `motion-design.md` |
| 手写投影、环绕、视场 | `scenes/ilya-room.ts` 的 `lookAt`, `project`，`scenes/shoggoth-glsl.ts` 的射线/深度 | `camera-implementation.md` |
| 字形作为对象、路径、空间遮挡 | `engine/type.ts`, `scenes/open.ts`, `loss.ts`, `hook.ts`, `room.ts`, `shoggoth-glsl.ts` | `kinetic-typography.md` |
| 连续交接 | `scenes/hook.ts`, `room.ts`, `shoggoth.ts`, `loom.ts`, `ilya-room.ts`；`engine/scene.ts`, `engine/engine.ts` | `transitions.md` |
| 视觉强弱与多阶段变化 | `docs/TREATMENT.md`, `scenes/prompt.ts`, `hook.ts`, `room.ts` | `visual-rhythm.md`, `case-study-pdoom.md` |

特殊镜头（rack focus、tiny planet、bullet time、dolly zoom）先定位可用的原生基础能力；不要声称有现成通用实现。新增规划字段不等于上游 API。

## 不明确时的查证闭环

1. 把问题变成可定位的问题：例如“文字为什么发光”“跳转 12.2 秒为什么和连续播放不同”“如何让下一场景进入当前画面”。
2. 从本表选最小路径。使用 `rg -n 'FSPass|Layer2D|bloomThreshold|tileMasked' app/src` 等针对性搜索；查定义，再看真实调用者，必要时核对 `ENGINE.md`。没有 rg 可用 git grep 或编辑器搜索。
3. 只阅读相关函数、参数、数据和上下游。不默认重读 17 个场景；但不能因为节省 Token 而省略有疑问的源码。
4. 检查原代码是否真的提供所需功能。记录三种结论：`UPSTREAM` 已有能力（直接用）；`ADAPT` 需要最小改造（保留真实接口）；`NEW` 原作没有（在原管线新增）。例如通用 KIFS/Menger 隧道、Bayer/Risograph 墨版和合成 Techno 音轨都是新任务，不应宣称上游已提供现成实现。
5. 改创作工作区，原参考不动。使用原生 stills/sheet 或短视频复查同一问题，写入 `source-log.md`。

## 版本与权限

已下载的官方仓库不自动更新。若用户允许更新，先查看本地改动和 revision，再有意识地升级并回归；每个项目保留自己的 base revision。Git origin/HEAD、文件哈希只是可追溯证据，不代表远端签名认证；ZIP 快照需标记来源未验证。原项目 MIT 声明适用于代码授权，原歌曲等第三方素材另查权利。不要复制源码之外的第三方素材到可分发产物，除非已确认许可。
