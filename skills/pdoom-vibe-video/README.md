# Vibe Video Skill V3.0.1 · Cinematic Vibe Video

**源码伴随型 Skill**：每次使用先检查本地 pdoom-video，缺失则克隆官方项目；实际开发默认复用原引擎，遇到不明确的地方按索引读源码并重新渲染。Skill 不含 pdoom 原始引擎，不再鼓励独立重写。V3 在此基础上加入导演知识、24 种运镜、跨幕视觉叙事与实际运动验收。

## V3.0.1 创意规则

参考图默认仅供信息提取，不是布局、构图或场景构造模板。基于内容独立发散创意与视觉语言，借助 pdoom 原生管线实现，不把图片做成会动的 PPT 或默认 Three.js 演示。用户明确指定需要沿用的视觉属性除外。此规则已写入 SKILL.md、导演参考和渲染验收，不改变 V3 的源码前置门禁。

## 安装

可使用 Skills CLI 安装：

```sh
npx skills add jerrywu001/agent-skills --skill pdoom-vibe-video
```

手动解压时保留完整 `pdoom-vibe-video/` 文件夹。Codex 可放到 `~/.agents/skills/pdoom-vibe-video/`，Claude Code 可放到 `~/.claude/skills/pdoom-vibe-video/`，或当前项目/Agent 实际支持的 Skill 目录；替换旧版前建议保留备份。其他支持 SKILL.md 的 Agent 按其加载规则安装。

调用 `$pdoom-vibe-video`（Codex）或 `/pdoom-vibe-video`（Claude Code）；然后描述主题、风格、时间轴和输出要求，例如：

> 使用 pdoom-video 的真实引擎制作 OVERCLOCK 35 秒预览。先定位或下载参考仓库，独立创作目录中复用 Engine / Scene / FSPass / Layer2D / LineBatch，遇到不确定的接口和视觉问题查实际源码，使用原生 stills / sheet 验收，交付 source-log 和可预览项目。不要重新实现独立渲染器。

可手动检查源码：

```sh
python3 /path/to/pdoom-vibe-video/scripts/ensure_pdoom.py --workspace .
# 已下载到其他位置：--repo /path/to/pdoom-video
# 建新项目（必须不存在，且不在参考仓库内）：
python3 /path/to/pdoom-vibe-video/scripts/ensure_pdoom.py --workspace . --project ./my-video --report ./my-video/pdoom-source.json
```

默认克隆到 `~/pdoom-video`。已有有效 checkout 会复用、不自动更新；源码不可用时明确阻断源码模式。脚本不自动运行仓库代码或安装依赖。Git worktree 保留已记录的 commit，制作视频时 Agent 负责完成新作品接入、依赖安装及验证；最终 ZIP 可不带 .git。若使用 ZIP 解压版会记录快照哈希和未验证的来源。

## V3 新增导演管线

`brief/treatment → motif_plan → energy_curve → Scene/Shot/Event → camera/typography → handoff → 源码查询与实现 → 原生关键帧+连续片段 → 原生导出`。

- 按任务查 24 种运镜与 pdoom 场景的真实相机实现，不加载所有参考，不强制使用复杂镜头。
- 参考官方片段中图表到峡谷、共享母题、字形进空间与节奏反差；不把其风格强加给其他题材。
- `assets/storyboard.template.json` 升级为 schema_version 3；包含三个 scene、四个 shot 的原创示例。运行 `python3 scripts/check_storyboard.py assets/storyboard.template.json`。旧分镜可用 `--allow-v2` 单独检查旧时间结构，继续生产前补齐 V3 字段。
- `source-log.md` 记录实际源码和运动证据，连续视频片段、相机轨迹、构图交接、文字动态边界作为验收。结构校验不等于实际渲染成功。

## 文件

- `SKILL.md`：强制源码前置门禁、执行/复用规则、查询反馈闭环。
- `references/source-map.md`：具体问题 → 上游文件/符号。
- `references/engine-contract.md`、`audio-sync.md`、`direction.md`、`visual-techniques.md`、`review.md`：围绕实际引擎的工作约定。
- `references/source-audit.md`：V1→V2→V3 差异、校对来源、范围限制。
- `references/camera-techniques.md`, `camera-implementation.md`：24 镜头导演词典、原生源码路由与特殊镜头扩展边界。
- `references/visual-motifs.md`, `transitions.md`, `kinetic-typography.md`, `motion-design.md`, `visual-rhythm.md`, `case-study-pdoom.md`：连续叙事、运动与案例知识。
- `scripts/ensure_pdoom.py`、`compare_engine.py`：源码定位/下载/隔离、引擎文件差异检查。
- `assets/`、其他 `scripts/`：分镜、source-log、辅助校验。
- `tests/`：本地测试；不等于真实上游 GPU 集成测试。

历史验证范围见 `TEST-RESULTS.md`，不代表当前用户环境已通过 GPU 集成。外部源码首次下载需联网；新视频制作还需按实际仓库配置 Bun、Chrome、FFmpeg 等环境。用户的单文件 HTML 要求可能需要实际打包适配，不能静默切换为另一个独立引擎。

## 依赖、私有文件与许可

本包 Python 工具建议使用 Python 3.9+；核心定位/校验脚本仅用标准库，抽帧拼图辅助脚本还需 Pillow，见 `requirements.txt`。安装 Skill 不会自动安装上游引擎或媒体工具；只有执行源码检查流程时，脚本才会在缺失源码的情况下尝试克隆官方仓库，不会自动安装其依赖。

作品、媒体、原始参考图、工作区源码快照与 `source-log.md` 等运行记录请放在独立项目、仓库外或被忽略的工作目录，不随 Skill 发布。

本包原创说明与辅助脚本采用 [MIT](LICENSE)。不包含 pdoom-video 引擎本体；运行时取得的上游源码必须保留其自身 MIT 版权声明。原歌曲、歌词、字体、第三方图像和用户素材不因本包许可而获得再分发权。
