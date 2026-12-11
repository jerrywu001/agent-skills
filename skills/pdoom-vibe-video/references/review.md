# Review & export — 原生渲染工具优先

先读当前 checkout `docs/ENGINE.md`、`README.md` 运行说明和 `app/scripts/render.ts`。以下命令是已核对版本的调用示例，路径、参数、entry id、时段、输出文件与端口按新项目调整；如果上游变化，先读取新源码而非盲目运行。不要在上游参考 checkout 运行会写入资源/输出的命令。新创作工作区安装依赖前检查 `app/package.json`、lockfile、Bun、Chrome、FFmpeg、GPU 支持；原脚本当前 Chrome flags 包含 macOS/Metal 相关项，其他平台可能需要适配。先检查命令是否与用户环境匹配。

## 原生命令（在创作工作区执行）

```sh
cd app
bun install
# 独立服务器，避免已有 5173 指向另一项目。替换成确认未占用端口。
PDOOM_NO_HMR=1 bunx vite --port 5190 --strictPort
```

另一个终端进入同一 `app/`，设置实际 server URL，确认预览中的新项目 timeline 和音源。Windows PowerShell 用 `$env:PDOOM_NO_HMR='1'` 设置环境变量。正式导出时无需 HMR。

```sh
# 按实际存在的 timeline id、时间替换示例
bun scripts/render.ts stills --url http://localhost:5190 --t 0.5,1,1.5 --only intro --out ../out/review/intro
bun scripts/render.ts sheet --url http://localhost:5190 --from 0 --to 2 --n 12 --cols 4 --only intro --out ../out/review/intro-sheet.png
bun scripts/render.ts sheet --url http://localhost:5190 --cuts --out ../out/review/cuts.png
bun scripts/render.ts video --url http://localhost:5190 --from 0 --to 2 --samples 4 --preset veryfast --out ../out/review/intro.mp4
bun scripts/render.ts perf --url http://localhost:5190 --from 0 --to 2 --only intro --samples 1
bunx tsc --noEmit -p tsconfig.json
```

截图、sheet 的参数 `--only` 对应 timeline entry id；不要在 entry 时间之外抽帧后把黑屏当作场景效果。短片若有两个相邻场景，转场检查应加载双方，不仅当前幕。`plates` 会写原作 outro 使用的 plates 资源，不是所有新片必需；使用前检查有无原作依赖。GPU 失败先检查 Chrome/WebGL/ANGLE/端口及实际 console/scene errors；报告未验证，不使用降级 Canvas 截图冒充。

## 必须执行的验收闭环

1. 最小代表场景跑通，确认截图不是 UI 或别的 server 的页面。检查 console、scene errors、shader compile 和 typecheck，核对 fonts/asset 加载。对新项目与无歌词、音频替换、画幅等适配做回归。
2. 每幕抽首/中/尾、高潮、用户指定关键时间；转场前后一帧和中间 25/50/75%。查看 PNG 和联系表，而非仅检查文件存在。关键帧只证明这些时刻；运动与频繁切换还要看片段或连续抽帧。
3. 确定性：对同一时间 t 先 seek、再去另一时间、再回来，与连续播放/导出对照；有状态场景按固定步长预演。像素比较采用同环境与合理容差。检查目标分辨率与 scale 差异。
4. 按 brief 记录每条硬约束为 Pass/Fix/Not verified。检查光晕、骨白清晰、排版安全、深度/几何、切点、音画同步；检查高对比闪烁和观看舒适度，必要时提供安全预览开关，但不要静默改变用户的成片节奏。
5. `source-log.md` 逐项记录失败问题、对应源码文件与符号、修复、复测时间和证据。失败时回到源码查询，不靠无限试参数。至少一次实质性检查；如首次已符合要求可无需无意义修改。

## V3 导演与连续运动验收（在已有原生检查基础上追加）

对照 storyboard 的 shot、event、handoff、energy_curve、motif_plan。按用户输出范围进行测试，至少包含每幕代表镜头和关键转场的连续片段；仅截图时将运动标记 Not verified。双场景加载后渲染切前/切后片段，不用 `--only` 错误隔离掉后幕。必要时使用逐帧联系表辅助，但不能用它冒充实际看完播放。明确检查以下内容：

| 项目 | 验收证据 |
|---|---|
| 参考图与原创设计 | 有参考图时对照内容 brief 和实际渲染：事实/语义准确，默认未照搬参考图的版式、构图或场景构造；用户明确指定的视觉属性已保留。检查是否只是原图分块入场、廉价 PPT 排版或默认 Three.js 几何/材质/特效堆砌。发现问题返回 treatment 重新设计，不只加 bloom、震动或粒子。 |
| 母题与语义 | 可辨认的贯穿元素/规则；独立蒙太奇的有意断裂有理由；动作与信息一致。 |
| 镜头类型 | 实际移动 vs 变焦 vs post zoom；有深度才要求视差；跟拍稳定；roll 与 orbit 不混淆；特殊镜头按独立验收标准。 |
| 轨迹与运动 | 连续区间无意外跳跃、Euler 翻转、穿模、FOV/near 裁切；有意快切不要求连续；检查速度曲线及高能量段。 |
| 转场 | 前后锚点的位置/尺寸/方向/色彩在预期范围；重叠和曝光无意外鬼影；意图为硬切时确保时长与帧数。 |
| 文字 | 最大动态 bounds、安全边距、字重、读字时间；路径/空间文字的预期遮挡；非故意破碎不允许裁切。 |
| 视觉节奏 | 快慢/密疏/亮暗的实际反差；主冲击事件与声音对齐；不盲目叠加每拍效果。 |
| 清晰与曝光 | 低/高样本或目标样本代表片段；静态字与细线清晰、运动拖影合理，检查 scene smear + 原生子帧重复。 |
| 确定性 | 不同时间访问顺序/子帧/状态预演；同 t 相机、字形、粒子和图层一致（合理像素容差）。 |
| 观看舒适 | 检查强闪切/震动/roll 密度；适用时提供低闪烁预览；记录与原 brief 差异。 |

每条写实际时间、命令、文件路径、观测和 Pass/Fix/Not verified；对不达标项查询真实源码再改，重复渲染同区间。不要只给源码哈希、结构校验或编译成功作为视觉证据。若用户只要快速预览，可以不做整段正式导出，但应标记具体未做的目标质量测试。

## 正式导出（仅当用户需要）

采用当前原生 `render.ts` 的参数和管线。在用户新音频、时间轴已接入且适配验证后，可参考：

```sh
# 无状态且已检查 adaptive 支持时
bun scripts/render.ts video --url http://localhost:5190 --samples auto --shutter 0.2 --out ../out/final.mp4
# 状态场景用适合的固定采样；例如先验证 --samples 4，再提高质量。
# --scale 2 是原生 16:9 的 4K；不要把它当任意画幅参数。
```

根据实际场景检查 `--fps`、`--samples`、`--refine`、`--workers`、`--chunk`、编码器、音轨与 `--noaudio`，保留 RGB → FFmpeg 的真实颜色空间和时间区间。不要强制采用原项目的 60 fps/16:9 如用户要求不同；应先适配统一时基与画幅。辅助校验（非上游命令）：`python3 <skill-dir>/scripts/probe_video.py <output> --storyboard storyboard.json`，`contact_sheet.py` 可补充成片抽帧。

最终明确：原生复用/适配/独立；已核验的 source revision 和改动；实际渲染命令、输出路径、复现方法；哪些检查通过、哪些未做。无 GPU、浏览器、音轨试听或正式导出时不能宣称已通过。交付 ZIP 时排除 `.git`、缓存、`node_modules`、无权分发的原作素材，保留必要源码、配置和 MIT 声明。
