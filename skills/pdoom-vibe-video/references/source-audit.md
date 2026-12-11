# Source audit — V2.0 设计依据与边界

核对日期：2026-12-03。核对方式：读取上一版 Skill 的实际文件，并通过 GitHub 公开 README 与 raw 源码查看原项目的文档、接口与调用链。当前制作 Skill 的环境中尝试 `git ls-remote` 失败（GitHub DNS 不可用），因此**未在此环境完成官方 clone、没有固定远端 commit、未在真实 pdoom 运行时做新视频集成测试**。V2 是源码约束型 Skill 与本地引导脚本，不包含预装引擎；运行时必须取得真实 checkout 才能执行源码模式。

| 审计项 | 核对来源（仓库相对路径） | V1 → V2 改正 |
|---|---|---|
| 艺术规范 | `docs/TREATMENT.md` | 保留 concept/style bible/分场结构，不把原作配色当通用约束 |
| 真实接口 | `app/src/engine/scene.ts`, `app/src/engine/engine.ts` | 删除自创 Frame 伪接口，以真实 ctx/Frame/Scene 生命周期与 target 为准 |
| 时间轴 | `app/src/timeline.ts`, `engine.ts` | JSON 只用于规划；必须映射真实 TimelineEntry，不另造 runtime |
| 2D/3D/HDR | `app/src/engine/gl.ts`, `post.ts`, `palette.ts` | 优先复用原工具与线性 HDR/统一后期 |
| 音频 | `app/src/engine/audio.ts`, `lyrics.ts`, `main.ts`, `app/scripts/render.ts`, `app/vite.config.ts` | 使用实际 AudioJSON；处理原歌路径/无歌词/数据时基，不捏造原生字段 |
| 采样 | `docs/ENGINE.md`, `engine.ts`, `scene.ts` | 保留真实固定/自适应采样及状态限制，不默认自建简化采样器 |
| 自检 | `docs/ENGINE.md`, `app/scripts/render.ts` | 原生 stills/sheet/cuts/局部视频优先；结果需实际读取 |
| 预览与正式导出 | `README.md`, `app/src/main.ts`, `app/scripts/render.ts` | 共享原运行时，禁止默默换成独立 renderer；适配 Chrome/平台需实际测试 |
| 协作与共享工具 | `docs/ENGINE.md` | 真实的场景作者编辑边界与 lead 角色；不宣称原仓库有自动多 Agent 调度器 |
| 依赖 | `README.md`, `app/package.json`, `LICENSE` | 源码发现/缺失克隆、版本记录、独立工作区、保留 MIT；第三方资源单独授权 |

原项目链接（可追溯；main 可变，执行时须以本地 revision 为准）：
- https://github.com/mexicat/pdoom-video
- https://github.com/mexicat/pdoom-video/blob/main/docs/ENGINE.md
- https://github.com/mexicat/pdoom-video/blob/main/docs/TREATMENT.md
- https://github.com/mexicat/pdoom-video/tree/main/app/src/engine
- https://github.com/mexicat/pdoom-video/blob/main/app/src/timeline.ts
- https://github.com/mexicat/pdoom-video/blob/main/app/src/main.ts
- https://github.com/mexicat/pdoom-video/blob/main/app/scripts/render.ts
- https://github.com/mexicat/pdoom-video/blob/main/app/vite.config.ts

## 明确属于本 Skill 的新增规则，而非上游已实现功能

仓库自动定位/克隆与隔离、source-log、分镜 JSON 校验、文件哈希审计、任意新 brief 的音频/无歌词适配、任意画幅适配、交付方式和质量记录。上游的具体功能不因这些说明而自动具备。Overclock/Halftone 的独立 HTML 不能作为 pdoom 引擎实际复用的证据；新版本若重做它们应接入真实 Engine 后再验证。新的 Menger 隧道、Risograph、Bayer、程序化 BGM 等应当明确属于新增场景/适配而非原项目现成模块。

## V3.0 追加核对（2026-12-03）

在实际 V2 ZIP 上增量修改，保留原有 bootstrap、隔离和引擎哈希比较。重新打开公开 main 的 treatment、engine guide、若干场景和工具源码；另外读取用户提供视频的实际媒体元数据与已有密集抽帧，按 `case-study-pdoom.md` 区分视频观察和源码事实。两张 24 种运镜图提供导演分类，而非上游功能声明。

| 新增导演能力 | 已核对的原生证据 | 新增规划/实现边界 |
|---|---|---|
| 母题、连续叙事 | `docs/TREATMENT.md`, `_motifs.ts`（`sparkParticles`） | motif_plan 与每幕状态是 Skill 字段；具体新母题需原创/适配 |
| 3D 运动 | `loss.ts`（`camera`, `setCam`）；`room.ts`（`keyAt`, `shotKey`, `camAt`, `smearAmt`）；`ilya-room.ts`（`lookAt`, `project`） | 24 镜头词典不是上游 Camera 库；实际方法依版本；特殊镜头为待实现扩展 |
| 路径和空间交接 | `loss.ts`, `room.ts`, `hook.ts`, `ilya-room.ts` 的开头设计说明及场景实现；`ENGINE.md` | handoff 和 Shot/Event 是导演计划，不是新 runtime；允许语义硬切 |
| 动态文字 | `type.ts`（字体、轮廓、点采样）；`open.ts`, `prompt.ts`, `hook.ts`, `shoggoth-glsl.ts`（词级、字形、空间/深度） | 具体版式和变形按任务；局部深度不等于全局 DOF |
| 运动与曝光 | `util.ts`（时间/seed 工具）；`room.ts`（速度估计、scene smear）；`ENGINE.md` | 独立规划速度和采样，保留上游采样限制；未知导出参数不可由参考片反推 |
| 节奏与分镜 | `docs/TREATMENT.md`, `prompt.ts`, `hook.ts`, `room.ts` | energy_curve 主观导演值，不是实测；Scene/Shot/Event 结构与 validator 为本 Skill 扩展 |

V3 复查入口（公开 main，仍非已固定的 commit）：
- https://github.com/mexicat/pdoom-video/blob/main/docs/TREATMENT.md
- https://github.com/mexicat/pdoom-video/blob/main/docs/ENGINE.md
- https://github.com/mexicat/pdoom-video/blob/main/app/src/scenes/loss.ts
- https://github.com/mexicat/pdoom-video/blob/main/app/src/scenes/room.ts
- https://github.com/mexicat/pdoom-video/blob/main/app/src/scenes/_motifs.ts
- https://github.com/mexicat/pdoom-video/blob/main/app/src/scenes/ilya-room.ts
- https://github.com/mexicat/pdoom-video/blob/main/app/src/scenes/shoggoth-glsl.ts
- https://github.com/mexicat/pdoom-video/blob/main/app/src/scenes/open.ts
- https://github.com/mexicat/pdoom-video/blob/main/app/src/scenes/prompt.ts
- https://github.com/mexicat/pdoom-video/blob/main/app/src/scenes/hook.ts
- https://github.com/mexicat/pdoom-video/blob/main/app/src/engine/type.ts
- https://github.com/mexicat/pdoom-video/blob/main/app/src/engine/util.ts

本次是 Skill 文档/规划/校验升级，不包含新的上游引擎代码或 24 种现成运镜组件，没有重新渲染官方案例或此前两个独立 HTML；运行时必须取得并阅读实际 checkout，按原生工具验证。原项目未被修改。
