# Audio sync — 真实 AudioData 契约与新作品适配

首先查看本地 `app/src/engine/audio.ts`、`lyrics.ts`、`engine.ts`、`timeline.ts`、`main.ts`、`app/scripts/render.ts`、`app/vite.config.ts`。若使用外部音乐，按需查看 `analysis/analyze.py`、`analysis/align.py` 和数据样本。不要默认运行原作的针对特定歌曲的分析脚本。

## 已核实的上游数据接口

当前 `AudioJSON` 字段为 `duration`, `bpm`, `fps`（特征采样率，非视频 fps）, `beats`, `downbeats`, `sections`（name/start/end）, `features`（名称到数值数组）, `onsets`（名称到 `[time,strength]` 列表）。`AudioData` 能按时间插值 envelope、查询事件、beat/bar、生成衰减 hit。当前 `AudioSample` 中有 rms/low/mid/high/vocal/drums/bass/other 和 kick/snare/hat/vonset；`env` 的内置 feature 名称有限。项目私有的 `kickEnv`、`snareEnv`、`scanBeep`、`stampHit` 不是原生字段名，不要直接赋给 `f.a` 后声称它们可用。

## 新任务适配（Skill 策略）

- 自制音乐：以同一确定性事件表驱动音轨合成和 JSON，时刻用整数采样点或明确的有理数节拍换算。输出用户要求的毫秒/包络文件，同时生成符合原生 AudioJSON 的数据。需要自定义事件时优先核对 `onsets` + `hit(kind,t,halfLife)` / `events` 是否足够；新包络若需接入 `env`，明确 adapter 或最小扩展以及测试，不能让渲染端另算一套不一致时钟。导出音轨、段落、最终静音均实测。不要谎称程序化音效为实录。
- 外部音轨：确认使用许可，检测真实 BPM、onsets/频段等，歌词必要时用分离/对齐流程。原分析脚本包含原歌相关参数与可能的锚点，先阅读再复用。歌词锚定的 beat snap 是原作编辑策略；用户硬性时间优先，明确 cut 与拍点的关系，不自动移动 8/18/28/31 秒等固定点。
- 无歌词：当前 `Engine.init()` 会调用 `Lyrics.load()`；当前 `Lyrics` 可接收 `{"lines":[]}` 这种空数据，需在新工作区实测。用不依赖 `ly.get()` 的新 `makeTimeline`，避免原作 `PDoom` / lyrics/HUD/场景查询影响新片。查构造器、HUD、timeline 及 `duration` 的来源，真实运行确认空数据可用；版本变化时以实际实现为准。
- 音源：当前 preview `main.ts` 直接读取 `audio/pdoom.mp3`，`render.ts` FFmpeg 输入也绑定它。不能仅替换 `data/audio.json`。在创作项目统一配置或同步修改两处路径（核对 `vite.config.ts` 如何服务/打包 `audio` 和 `data`），确认播放器、正式输出及实际时长一致。不要把新 WAV 改个扩展名假装成 MP3；可更新引用或真正编码。纯无声作品适配 preview clock 和 `--noaudio`，不得默认使用原歌。
- `fps`（音频数据采样率）、视频 fps、音频采样率三者不同。必须验证 JSON 的时基、事件顺序、音频帧数和成片区间；区间导出音轨与全局时间匹配。
- 检查视觉 beatPhase/hit 的延迟：渲染触发点前后帧、短片/波形，确认实际音频峰值和画面变化。无法听音频或没有 GPU 时分别标记未验证。
