# Camera implementation — 从实际 pdoom 场景借鉴，不发明上游 Camera API

先读 `camera-techniques.md` 选择意图，再按 `source-map.md` 查当前 base revision 的实际文件、函数签名、调用方、坐标与角度单位。下面是经公开 main 确认的示例路由；原作将相机逻辑放在具体场景，不应宣称提供了 24 种现成 preset。

| 需求 | 真实源码入口（`app/src/` 下） | 使用边界 |
|---|---|---|
| 3D 相机、roll、地形穿行、透视 | `scenes/loss.ts` 的 `camera(t)`, `setCam`, `render` | 阅读完整姿态求值、Three camera 更新与字形投影；迁移新轨迹属 ADAPT。 |
| 多段镜头、突然重构、跟拍、甩镜、手持、春回弹 | `scenes/room.ts` 的 `keyAt`, `shotKey`, `camAt`, `smearAmt`, `renderRoom` | 其中还含场景专属纸板、房间投影和有意拖影；不要整体照搬。 |
| 环绕、手写相机基向量和投影 | `scenes/ilya-room.ts` 的 `Cam`, `lookAt`, `project` 及相机轨迹 | 注意上方向与视线平行时的退化、focal 与纵向 FOV 换算；可作为 Shader/手写投影参考。 |
| Ray Marching 相机与空间内穿行 | `scenes/shoggoth-glsl.ts` + `scenes/shoggoth.ts` 的 uniform/深度传递 | 查实际射线生成、深度含义及 compositing；Menger/KIFS 隧道为新几何，不是已有场景。 |
| 缓动、脉冲、确定性噪声 | `engine/util.ts` 的 `ease`, `prog`, `pulse`, `noise1`, `springStep`, `keys` | 使用前核对签名、时间尺度及返回值。 |
| 层间合成、采样、输出 | `engine/gl.ts`, `engine/scene.ts`, `engine/engine.ts`, `engine/post.ts`, `docs/ENGINE.md` | 真实 HDR target 与曝光采样仍由原引擎控制。 |

## 实现分组

1. **基本姿态（通常 ADAPT）**：static、pan、tilt、dolly-in/out、zoom-in、truck、pedestal、orbit、tracking、crane-up、aerial、orbit-360、roll、fpv、dive、bolt-cam。以 `poseAt(t)`（本项目自己的帮助函数名，非上游 API）表达位置、方向/target、FOV、roll。Three.js 使用实际相机；手写投影与 Shader 使用统一基向量和纵横比。按场景尺度设计 near/far 与碰撞约束。需要长路径时用弧长参数化或有意的速度曲线，别让控制点间距意外决定速度。采用连续 quaternion/显式旋转路径，避免 Euler 绕回与向上向量退化；有意 360° 转动不被最短路插值吞掉。
2. **冲击与扰动（通常 ADAPT）**：handheld、whip-pan、crash-zoom。分离基础轨迹与事件包络：使用固定时间/seed 的扰动；不要在每次 render 调用时累计随机位移。利用 `room.ts` 的相机关键帧/速度感知参考，并检验原引擎曝光采样与有意的 scene smear 是否重复。区分真实相机 FOV 与后期 zoom/shake，避免两次同类运动叠加。硬切需防止曝光跨切点产生意外叠影。
3. **特殊镜头（需要验证/扩展）**：
   - Dolly zoom：针对固定主体且正视、透视相机的简化关系，若轴向距离为 d、垂直 FOV 为 θ，则保持 `d * tan(θ/2)` 恒定可近似维持主体屏幕高度。每个子帧重新计算 FOV 和实际投影，处理 off-axis/复杂形体；跟踪主体 bbox、背景特征及 near clip，不能只说“变焦”。这不是已确认的上游通用函数。
   - Bullet time：在场景内定义 `worldTime(t)`、`cameraTime(t)` 和音频/事件使用的时钟。仅冻结对象、粒子和所需材质动画；相机继续用真实全局时间。冻结区间连续衔接，不重置物体时间；有状态模拟遵循 `stateful/reset/preroll` 与固定采样限制。优先解析时间映射，标记 NEW 或 ADAPT。
   - Rack focus：检查真实输出深度及合成。`shoggoth-glsl.ts` 的 GBUF 存有 raymarch 深度，但不等于全局 DOF 功能。新增深度感知景深 pass 或针对特定层的近似；按实际光学意图、遮挡边缘、清晰主体和字幕分离验收。不要全屏 blur。
   - Tiny planet：新增球面/全景投影与 stereographic 映射，核实 cube/equirectangular 源渲染、经纬接缝、采样成本。标记 NEW；不可将任意球形屏幕特效宣称为真正全景投影。

## 接入与确定性

- 导演规划 `camera` 是 Skill JSON，**不是 pdoom 的运行时输入**。由场景代码将其映射至真实相机和 Frame；不替换 Engine 或 Timeline。纯 2D 场景可使用原 `Layer2D` 与合成目标做平面变换，禁止假设真正相机 API。
- 对每个 shot 记录 pose 起/终点、目标、空间路径/机位、projection、FOV、roll、焦点、缓动、节拍触发和允许的扰动。用统一时间标记而非 RAF 次数累积。解析 t 计算同一姿态，子帧可能乱序执行。涉及碰撞/SDF 时多时间抽样检查通道距离，特别是宽 FOV、roll 和 near plane。
- 读 `review.md`：渲染连续片段；检查前后景视差、目标追踪、运动曲线、焦点、文字/画框、切点及顺序 vs seek。没有成功运行的上游代码则标记未验证。
