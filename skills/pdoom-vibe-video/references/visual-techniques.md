# Visual techniques — 源码检索起点，不是独立技法百科

先读 `source-map.md` 和任务相关的 `ENGINE.md` 段落。下表的示例文件是上游真实场景/工具入口，是否适合目标效果必须读实现确认；不意味着原作包含所有列出的新创作技术。避免复制整个场景或原歌特定叙事。先复用底层，再在新 Scene 实现原创视觉。

| 需要实现 | 从哪些源码开始 | 新项目应核查 |
|---|---|---|
| 大字、逐词揭示、字形形变 | `engine/type.ts`, `scenes/hook.ts`, `scenes/prompt.ts`, `scenes/dense.ts` | 字体实际加载、kerning、路径/点采样、按时间形变、动态安全边距 |
| 精细路径、工程图、线框峡谷 | `engine/lines.ts`, `engine/util.ts`, `scenes/open.ts`, `scenes/loss.ts`, `scenes/stack.ts` | 原生 LineBatch/相机投影、逻辑与物理线宽、透明叠加、无面片要求 |
| 数学 3D、Ray Marching、分形 | `engine/gl.ts`, `engine/glsl/common.ts`, `scenes/shoggoth.ts`, `scenes/shoggoth-glsl.ts`, `scenes/paperclips.ts`, `scenes/room.ts` | SDF/步进/法线/G-buffer 实际实现；内部无限 Menger 通道属于新技法，先验证相机位置、SDF 正负、步长与空间填满 |
| 递归空间、变形转场 | `scenes/loom.ts`, `scenes/loom-glsl.ts`, `engine/scene.ts`, `engine/engine.ts` | 共享构图、纹理读取位置和自适应 mask 限制 |
| GPU 批处理/实例、密集文字 | `engine/lines.ts`, `scenes/dense.ts`, `scenes/dense-gpu.ts`, `scenes/stack.ts` | 实例/遮罩/采样开销，是否真有必要采用该方案 |
| 纸张、套印、复古纹理 | `scenes/bureau.ts`, `engine/gl.ts`, `engine/glsl/common.ts`, `engine/post.ts` | 原作纸张及合成的实际做法；Risograph 专色位移、4×4 Bayer、Slit-Scan 是新特效，单独实现并验证，不冒充上游模块 |
| 贯穿全片的母题、笔尖、火花 | `scenes/_motifs.ts`, `engine/util.ts`, `engine/lines.ts` | 固定种子、出生时间、跨镜一致；为新主题设计自己的共享组件 |
| 镜头、光影、节奏、冲击 | `engine/util.ts`, `engine/post.ts`, `scenes/room.ts`, `scenes/hook.ts`, `scenes/ilya.ts` | 关键帧曲线、空间/视点、线性 HDR、亮度和采样策略 |
| 跨镜匹配、遮挡与自定义合成 | `engine/scene.ts`, `engine/engine.ts`, `scenes/bureau.ts`, `scenes/leftturn.ts`, `scenes/loom.ts`, `docs/TREATMENT.md` | `under/tin/tout` 是否适用，必要时通过共享几何/遮罩实现硬切或 match cut |

这些是阅读顺序，不是保证。先搜索 `rg --files app/src/scenes`，确认文件名仍存在，核对接口和调用方；没有现成实现就标 `NEW`。任何新 Shader、几何、材质都要通过原生 FSPass/target/Scene 接口接入或有依据地改造。

## 视觉问题诊断（来自前两个测试 brief 的约束，不是上游官方规则）

- Overclock：内部隧道不是外部物体展示。检查相机原点在空腔中、画面边缘与实体截面、真正的圆柱减法和旋转域；不要只加辉光补救空间拓扑。纯黑线峡谷只绘制线段，确认无 mesh face；巨字测量实际 bounds；单线正弦波窗口衰减。优先借用原生字体、合成和线条机制，而非移植旧单文件 Canvas 引擎。
- Halftone：先用独立墨版层，再做实际错版、网点、纸纹及拖影 Shader。避免将每个镜头都排成居中横排；反转、扫码、盖章需共用事件表。原作 `bureau` 是可能的纸张起点，不是完整 Risograph 引擎。
- 其他题材：不自动套用这两个案例的技术、颜色或禁用项。用户提出的视觉禁忌要写入对应 treatment 和验收记录；通用 Skill 不替用户规定每个镜头的审美。
