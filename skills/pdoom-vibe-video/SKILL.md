---
name: pdoom-vibe-video
description: Create or revise code-rendered videos, music videos, procedural motion graphics and generative 2D/3D scenes using mexicat/pdoom-video as the mandatory local reference and default actual engine, with cinematic direction and source-backed visual review. Use for Vibe Video, beat-synced visuals, Three.js, GLSL, typography, preview HTML and deterministic video rendering. Do not use for ordinary static pages or prompt-only video generation.
---

# Vibe Video — pdoom-video source-grounded workflow (V3.0.1 · Cinematic Vibe Video)

目标：继承 pdoom-video 的真实渲染与创作管线，制作原创视频。**本 Skill 是源码导航、执行与质量门禁，不是另写一套引擎的授权。** 本地实际源码决定接口和行为；本文仅是维护过的索引与工程执行约束，不将推测当作上游事实。

## 全局创意硬规则：参考图只取信息，设计必须原创

**用户提供参考图时，默认仅提取其中的事实、文字、数据、主题、对象及必要语义关系，不继承原图布局、构图、空间构造、组件排列或视觉呈现形式。** 先把信息转换为独立的内容 brief，再充分发挥想象力、发散思维与设计能力，自主构思视觉隐喻、原创构图、空间、材质、动态排版、运镜及连续转场；不要把原图直接做成会动的 PPT，也不要用廉价的默认 Three.js 几何体、光照和特效堆砌代替美术设计。保持内容准确，用户明确要求保留的外观、事实结构、画风或版式分别遵守，不因原创而改变事实或忽视约束。只有用户明确要求参考/复刻特定视觉属性时才继承该属性；其余仍原创。参考图不是默认的场景模板，pdoom 是实现与渲染依据，不是固定美术模板。该规则贯穿创意、分镜、实现、审查，详见 `references/direction.md` 和 `references/review.md`。

## 0. 源码前置门禁（每次启动都必须执行）

1. 先定位用户指定项目路径、`PDOOM_VIDEO_DIR`、当前目录/上级目录中的仓库或其 `pdoom-video/` 子目录、`~/pdoom-video`。运行：
   ```sh
   python3 <skill-dir>/scripts/ensure_pdoom.py --workspace .
   ```
   如果用户已经指定位置，加 `--repo <path>`；Windows 可将 `python3` 换成 `python`。缺少 Python 时按同样规则用 shell 执行，不跳过前置检查。
2. 未发现有效仓库时，**必须先实际下载官方仓库**：`git clone https://github.com/mexicat/pdoom-video.git ~/pdoom-video`（脚本默认执行；显式路径优先）。禁止只把链接告诉用户后继续凭记忆实现。检查文件结构、仓库来源和实际 revision；已有仓库复用，不自动 pull、reset、覆盖或删除。已有 ZIP 解压版可使用但标记为未验证提交的快照，记录文件哈希；需要严格版本追溯时使用官方 Git checkout。
3. 源码不可用/下载失败：报告确切错误和尝试过的路径。允许完成不依赖源码的分镜或方案，但不得宣称已按 pdoom 管线实现或交付替代品。仅在用户明确授权独立实现后才可降级，并标记差异。源码可用但 GPU/运行依赖不足时，先完成能验证的源码适配，报告未验证项，不把 Canvas 近似当成 GPU 成功。
4. 每次打开本地 `README.md` 的运行说明、`docs/ENGINE.md` 的相关章节；首次使用或版本变化时通读该引擎指南。新作品先参考 `docs/TREATMENT.md` 的组织方式。定位 `app/src/engine/scene.ts`、`app/src/timeline.ts`、`app/src/engine/engine.ts` 的实际入口与类型；按 `references/source-map.md` 继续针对性阅读，不要求每次遍历所有场景。
5. 创建项目内 `source-log.md`，记录仓库路径、origin、HEAD（或快照哈希）、dirty 状态、实际阅读文件/符号、所选模式和引擎复用范围。对具体事实以本地源码为准；若文档与实现不一致，核查调用链和测试。

## 1. 确定实现模式并隔离工作区

- **默认：ENGINE-REUSE**。在用户指定的新创作目录，从参考仓库已确认 revision 建立独立工作区，保留原 `app/`、`src/engine/`、预览/导出结构和 MIT 声明。可执行 `ensure_pdoom.py --workspace . --project <new-project-dir>`（目录必须尚不存在；Git 使用独立 detached worktree，ZIP 快照使用复制）。禁止在参考仓库内改原作；不修改已有用户文件，除非用户明确要求在该项目上迭代。
- **ENGINE-ADAPTED**：仅在新画幅、无歌词、自制音轨、特定 UI、平台兼容或确实缺失技法时最小改造；先看实际入口与下游，再写适配和回归检查。列出每个改动与原因。新 Shader、场景与主题可原创；不得凭空发明上游 API。两种模式都必须实际复用原引擎而非只拷贝无调用的文件。
- 用户只要 HTML 预览时仍使用上述管线，默认 Vite 本地预览，或将同一实际引擎的构建产物打包。若必须一个双击可用的离线 HTML，需核查真实打包和资源加载可行性；不得默默换成另一套 renderer。不能满足时说明 Vite/ZIP 与单文件的差异，由用户明确授权降级。仅参考思路而不复用实际引擎时标记 `REFERENCE-ONLY`（非默认）。
- 仅计划/提示词任务无需制作工作区或运行渲染，但技术事实仍走第 0 步；用户明确要求不联网或不下载时遵守，缺失源码则标记不可核验。

## 2. Direct — 创意、视觉母题与视觉能量（先导演，后写代码）

读取 `references/direction.md`；新项目首次接触本 Skill 或需要学习高级动效时，读 `references/case-study-pdoom.md` 并按问题查其列出的上游源码。先写 `brief.md`、`treatment.md`：目的、时长、画幅、声音、素材、禁用元素、验收要求、独特美术语言。保留原作整体概念→美术规则→分幕与剪辑的组织方式；不套原作配色、歌曲、HUD 或固定视觉元素。

- `visual-motifs.md`：明确贯穿对象/图形规则如何逐幕演化；独立蒙太奇可明确选择不贯穿并解释原因。不是所有片都要橙色光点。
- `visual-rhythm.md`：规划视觉能量、蓄力、释放、缓冲、定格，按声音或语义选择主冲击，不让每个节拍同时驱动所有效果。无音轨不虚构 beat。用户已指定节奏时优先遵守。
- `kinetic-typography.md`：有文字时明确它是阅读层、路径、空间对象还是可变形素材；选择符合语义的动画，不强制每段做复杂字形变形。

## 3. Edit & camera — Scene / Shot / Event、音频与交接

阅读 `references/engine-contract.md`，有音频或无歌词适配读 `audio-sync.md`。按 `assets/storyboard.template.json` 建立 V3 `storyboard.json`；该格式只是 Skill 规划契约，不是上游运行时 API。每幕至少一个有目的的 shot；连续长镜头合法，长幕若内容或镜头变化应明确分段。每个 shot 写意图、视觉、结构化 camera、主要动效、typography、事件（时间与触发）、候选源码引用和验收；允许没有离散事件。

- 运镜按需读 `camera-techniques.md`（24 种导演语言）、`camera-implementation.md`（真实源码实现路由）、`motion-design.md`（确定性轨迹、缓动、速度、曝光）。先选择主镜头，再选择必要辅助；2D 平面不冒充三维相机，固定镜头同样有效。计划位置/目标、FOV、roll、焦点、速度曲线、几何限制和事件。未知技术先查实际源码，缺失标 NEW/ADAPT。每个 pose 以时间求值并兼容乱序子帧；不发明上游 Camera API。
- `transitions.md`：每个场景边界写前幕交出的元素/构图、后幕接收方式、保持不变量、目的和切点。可用匹配剪辑、形态演化、空间进入、遮挡、语义硬切等；不是强制 morph。复杂连续演化可在同一 Scene 中多个 shot 完成。用真实 `f.under` / `tin` / `tout` 和引擎合成能力，不假设任意 overlap。
- 运行 `python3 <skill-dir>/scripts/check_storyboard.py storyboard.json`；旧版分镜可先 `--allow-v2` 检查时间结构，但继续制作前补齐 V3 导演字段。结构验证不代表画面合格。将 scene 窗口与参数映射实际 `TimelineEntry` / `makeTimeline`，shot/event 是场景内代码或明确 timeline 切分，不另造 renderer。精准事件共用音画时钟，用户硬性秒点优先。自制音轨与包络同源；无歌词满足或适配真实 init，替换播放器、导出、原作专属素材入口，核对时长、画幅、音轨。

## 4. Build — 使用真实引擎、按需查源码

- 按 `references/source-map.md` 为每幕选择真实工具、示例及调用链；读取相关源码后再动手。优先复用 `Scene`/`Frame`、`FSPass`、`Layer2D`、`Compositor`、`LineBatch`、字体/数学/颜色工具与后处理；按画面需要选择 2D、3D、Shader，不强迫所有镜头使用某种技术。阅读 `references/visual-techniques.md` 作为路由而非现成能力承诺。按场景需求进一步查运镜、母题、排版、运动、转场参考中的实际调用链；先确认候选文件与函数，再把结论记入 source-log。
- 每个新场景采用当前 checkout 的 `Scene` 生命周期与输出目标，复用 `ctx.params`、音频/转场状态。全局时间、局部时间、资源初始化、线性 HDR、清理、状态模拟与离线采样遵从真实实现。场景 Agent 只修改其文件和同名辅助文件；主控维护 timeline、全局主题、共享引擎及项目适配。
- 遇到不明确、API 不匹配、视觉不达标、颜色/线宽变化、转场、seek、性能、渲染错误：**暂停猜测 → 定位原项目文档/类型/定义/调用方/相似场景 → 阅读必要代码 → 在本项目最小修改 → 实际重渲染 → 记录证据**。按 `source-log.md` 记录问题、文件/函数或行号、结论、修改与复查结果。无需从头读仓库。不得仅靠旧对话中的摘要或本 Skill 的伪代码绕开查证。新增原项目没有的技法要注明 `NEW`，先寻找可复用的底层能力，再实现。
- 先跑通一个代表帧、短片或小时间区间，再并行开发其余场景；核对环境与 `app/package.json`。依赖安装限定在创作工作区，优先仓库 lockfile。先查看启动/渲染脚本；区分 Linux/Windows/macOS GPU 参数。禁止为了让测试通过而默默改用非原管线或隐藏错误。

## 5. Review — 原生工具与实际反馈闭环

读取 `references/review.md`。优先用本 checkout 的 `app/scripts/render.ts`：`stills` / `sheet` / `--cuts` / `--only` / `video --from --to` / `perf`，先核对参数。开独立 Vite server，避免打到另一个项目，导出禁止 HMR。实际查看输出 PNG、逐幕首/中/尾、切点两侧、重拍/闪切、关键约束；测试乱序 seek、重复帧、连续运动、文字安全边距、原始/目标分辨率和音频同步。增加连续镜头与关键转场片段检查：实际运镜意图、空间视差/轨迹/速度/碰撞、母题传递、文字与空间关系、视觉能量反差、曝光跨切点和拖影；不能只靠截图判断丝滑。逐项记录 Pass/Fix/Not verified。失败就回到第 4 步查对应源码后修正，再渲染同一时段对照。不把源码已读、编译成功或文件存在当作画面验收。无浏览器/GPU/视觉读取能力则标记未验证。

## 6. Export & deliver — 原始渲染器优先

用户只需看效果时交付真实引擎预览（源项目、运行命令、关键帧，按可行性提供 HTML 包）；不强制导出最终 MP4。成片使用同一场景与时间轴的原生离线渲染路径：根据当前源码选择固定或自适应子帧、原始帧读回、WebSocket、FFmpeg 编码及音频合成。不得把实时录屏、简化预览或单独 GL 测试当作正式成片验证。辅助 `probe_video.py`/`contact_sheet.py` 只能补充核验，不替代原生渲染。记录实际执行命令、帧率/画幅/时长、样本策略、音轨和失败项。

运行 `python3 <skill-dir>/scripts/compare_engine.py --reference <repo> --project <project>`，Git 模式加 `--revision <recorded-base-HEAD>`，记录引擎核心文件是相同/改动/缺失；这个哈希比较不是运行证明，必须结合真实 import/call、构建和帧渲染。交付项目源码、预览/成片、音频与数据（如适用）、source-log、审查结果、上游 revision、复用/改造/原创清单、未验证事项、第三方素材许可。保留上游 MIT 版权声明；不要把原歌曲、歌词、字体等第三方素材视为自动获得再分发许可。

## Reference routing

- `references/source-map.md`：上游文件与符号路由，查源码优先级。
- `references/engine-contract.md`：真实场景/图层/HDR/时间/采样与新项目适配边界。
- `references/direction.md`：treatment 结构与原创导演规则。
- `references/audio-sync.md`：实际数据契约及原歌耦合。
- `references/visual-techniques.md`：按需查阅的技术/场景入口。
- `references/review.md`：原生工具命令与质量验收。
- `references/camera-techniques.md` / `camera-implementation.md`：镜头意图、24 种运镜及源码路由；只按任务读。
- `references/visual-motifs.md` / `transitions.md`：连续视觉叙事与交接。
- `references/kinetic-typography.md` / `motion-design.md`：文字角色、确定性运动与曝光。
- `references/visual-rhythm.md` / `case-study-pdoom.md`：节奏规划与用户提供官方案例的证据边界。
- `references/source-audit.md`：V1→V2→V3 核对依据、实际验证范围。
- `assets/source-log.template.md`：每次创作的源码追踪与复查记录。

未来升级 Skill：先验证上游新 revision、更新索引与审计，再修改规则。不得把一次性审美偏好或项目特定 workaround 冒充上游要求。
