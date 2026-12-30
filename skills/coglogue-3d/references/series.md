# Coglogue · 剖面志｜系列标准

**中文**：Coglogue · 剖面志，口号「剖开日常，看懂万物。」

**英文**：Coglogue，口号「Look inside. See how it works.」

以 EP.09 `freehub` 和 EP.08 `focus` 为示例，不要重做它们或照搬题材。老英文名不再用作品牌，英文普通名词 cutaway 仍指剖面。保留已有收藏、画幅偏好键和单集 URL。

## 1. 找到原片库

- 以用户指定的工作区为准，确认存在 `src/lib/catalog.ts`、`src/lib/engine.ts`、`scripts/narrate.mjs` 后再按下面的项目命令操作。找不到工程时询问位置，不另起同名站。先看 `AGENTS.md`、README 和相邻样片，新版 Next.js 按本地文档开发。
- 只处理指定集。新集先查 `episodes`，使用未占用期号和稳定 slug，保留历史空号；旧集复用原编号和 slug。新集在资源齐备后按最新优先登记，升级旧集不随意改排序。默认不部署、不注册域名或账号、不发布、不提交 Git。

## 2. 双语脚本与声音

- `episodes/<slug>/story.md` 写旁白、五段分镜、依据及简化；`src/lib/<slug>-episode.ts` 提供中英文问题、解答、五章文案、参考链接和共享 `events`。每句对应一条字幕，不把分镜提示念出来。共享动作时间允许两种语言有不同的分句起止。
- 新录中英统一 Ming-3.0-tts-0.5b 内置灵光，见 `ming.md`。像和朋友聊天，发声有支撑、平稳连贯，不刻意温柔、不越说越虚。先给独立干声和首尾对比，确认后合入。EP.07 灵光试映与主站原版的时间轴和开场顺序不同，先核实版本。已有混音不动。历史 Qwen 仅按原清单续录，绝不作为缺模型时的自动回退。已有配乐默认复用；新作采用项目授权的原创音乐工作流，和 TTS 分开。
- 先备份 WAV、脚本清单、混音、字幕和镜头。新工程先确认 `scripts/narrate.mjs` 已接入 `ming.py`，旧版只支持 Qwen 时不要直接运行。可用 `ming.py record lines.json --out <独立目录>` 先出两种语言各五段 `zh-part-01.wav`、`en-part-01.wav` 等。项目接入时保留 `script.json` 的 `lengthSeconds/scenes/events/scripts`，设 `tts: "ming"`、`paragraphs: true`，`voices.zh` 和 `voices.en` 的首项均为 `Lingguang`。保留每段 `.ming.json`。恢复旧集用原清单，新试音用新目录，绝不将两套稿件或剪口混用。
- 用原始 WAV 的静音与本地转写/听审交叉核对断句，再设置 `episodes/<slug>/<format>-speech.json`（旧单时间轴 Ming 用 `scripts/<slug>-ming-speech.json`，Qwen 用 `scripts/<slug>-speech.json`）：按语言和章记录 `at`（片中入点）、`duration`（原长）、`cues`（分句）与 `breaths`（可选句内剪口）。每个三元组都是以原始 WAV 为基准的静音起止和保留秒数；重录后重新定位，不能沿用别集数字。`scripts/mix-episode.py` 的 `paragraph` 只剪停顿、不拉伸人声；接好拟音、SRT 和结束时间输出。调整 `events` 后刷新清单再混音，成片 URL 对应本次混音版本，避免缓存旧音轨。
- 五层声音：旁白、配乐、关键机构拟音、场景环境音、运镜转场。依据事件生成拟音，不靠均匀节拍猜时间。目标约 −16 LUFS，留峰值余量；检查双语实测时长和尾句，音量读数不代表听感。双剪版 `public/media/<slug>/<format>/{zh,en}.mp3`、同名 `.srt` 和 `src/lib/editions/<slug>-<format>.json` 来自同一次混音。旧片保留原路径和时长。模型和中间文件不进发布目录。

### 公共片尾

- 适用于带 `episodes/brand/outro.json` 和 `scripts/brand_outro.py` 的剖面志工程。使用私有工程中已确认的四份片尾混音，不从头生成；换机缺资源时先恢复同版本的工程文件，不新录替代，不把音频拷进公开 Skill。纯播放和导出使用已合成的分画幅 MP3、字幕和剪辑 JSON。
- 正文计划的 `events.outro` 是切入点，保留原五章和短标志收尾。`mix-episode.py --format` 在暂存区调用 `finish`，自动合入原速口播、同步 SRT、延展机位和机构时钟，按两语较长者向上取整。已有未加口播的双剪版先备份，获准后才用 `python scripts/brand_outro.py <slug>`（使用混音环境）；已有 `closing` 禁止二次叠加。需要保留原样的剪辑显式设置 `brandOutro: false`。没有该工作流的工程不要直接套脚本。
- 片尾四种版本按画幅和语言复用，正文、滴答等本集音效留在本集。横版左侧、竖版上方预留签名位置，运动主体不要被遮住，字幕独立开关。检查正文末句、标志三拍、品牌名发音、关注或订阅句和末帧；切画幅时分别映射正文和片尾。交付秒数读生成的 `src/lib/editions/`，不是正文计划。`closing.zh/en` 是独立的绝对秒字幕，不要塞进原录音或改动其收据。

## 3. 双画幅动画和网站

- 先读 `render-kit.md`，从工程或 Skill 的 `assets/three/` 复用 `film-craft`、`film-motion`、`film-studio` 和 `film-lens`。所有新增浏览器模块须同步到封面脚本映射。
- `src/lib/<slug>.ts` 用 Three.js 建模并按绝对时间求姿态，`engine.ts` 注册场景、部件、机位、投影锚点、封面。双剪版在每个画幅的 `shots` 中单独排机位，旧片 `portrait-camera.ts` 保留；`frame.ts`、`portrait-frame.ts` 或单集绘制模块负责合成。`series-frame.ts` 复用 `seriesLabel`、`seriesCaption`、`seriesOutro`，补对应期的关键词和分句结束时间类型；字幕和读屏文案共用 `cutLine`（旧版 `timedLine`）。角标短小，直接用真实情景开场，片尾标识配最后一次机构声，不压住结论。
- 竖版约 75 秒、横版约 150 秒，均为 60 fps。时间按语义停顿微调，现有 60 秒旧集不自动重做。中文横屏、中文竖屏、英文横屏、英文竖屏分别核对。以 `film-format.ts` 为准，竖版字幕及关键信息参考 x=88–888、y=168–1500 的编辑安全区，不宣称为平台固定边界。播放和编码共用渲染，不把网页 UI 烧入视频。
- `viewer.tsx` 增加与原理有关的 3D 探索（如踩踏/滑行、手动合焦），含剖开、复位和中英提示。沿用 `FormatSwitch`、`useFilmFormat` 和 `FeedGuide`，手机默认竖版、桌面默认横版，记住手动选择；异步交互复用公共节流/防抖。
- 在 `catalog.ts` 同步中英文、章节、期号、音轨时间、热点和封面。保留 Next.js 静态页面、搜索和引用，不把预览当公开成片。检查 `/episodes/<slug>`、`/en/episodes/<slug>`、各自的 `/notes.md` 以及首页入口；新集确认 sitemap、`llms.txt` 与结构化数据仍从片库生成。

## 4. 素材与验证

在工程根目录只做需要的步骤。`slug` 必须显式设为用户选中的目标，不要整批运行。只改画面时跳过录音和混音。

```sh
export SKILL_DIR="${SKILL_DIR:-$HOME/.agents/skills/coglogue-3d}"
: "${slug:?先设置实际目标 slug}"
# 仅在工程已经支持 --format 时使用。先操作一个画幅，再换另一个。
f=portrait  # 另一个为 landscape
node --experimental-strip-types scripts/narrate.mjs "$slug" --format "$f" --init
# 填写 episodes/<slug>/<format>.json；只有首次创建才用 --init。
python3 "$SKILL_DIR/scripts/ming.py" check  # 缺模型按 ming.md 处理，不自动安装
node --experimental-strip-types scripts/narrate.mjs "$slug" --format "$f"
# 暂停：干声确认后，填本版剪口、镜头和事件，准备对应音轨。
node --experimental-strip-types scripts/narrate.mjs "$slug" --format "$f" --check
uv run --python 3.12 scripts/mix-episode.py "$slug" --format "$f"
python3 "$SKILL_DIR/scripts/check_series.py" "$slug" --format "$f"
# 两版均已完成：
python3 "$SKILL_DIR/scripts/check_series.py" "$slug" --format both
```

- `--init` 只输出草稿。每版按 `story.md` 独立填 `lengthSeconds`（实际整数秒）、`scenes`（同五个 id，同序，入点不同）、`scripts.zh/en`（每章为句子数组）、`events.outro`（片尾起点）。`motion` 每行 `[影片秒, 模型秒]` 可安排局部停留与回看；`shots` 每行 `[影片秒,目标x,y,z,距离,方位弧度,俯仰弧度,可选滚转]`。两条轨都从 0 到本版末秒。`labels` 可用 `{start,end,text:{zh,en},anchor:[x,y,z]}`，无 anchor 则跟随部件。数据约定见 `assets/three/film-cut.ts`。
- 各版 `.render/<slug>/<format>/` 内放本次五段干声和清单，及足时立体声 `score.wav`、`mechanism.wav`、`ambient.wav`、`transitions.wav`。不同画幅的文稿、音乐剪辑、拟音和 SRT 不得串用。确认两套输出后，项目 `src/lib/editions.ts` 静态导入两份 JSON，以实际 slug 注册 `{landscape,portrait} as Editions`。核对站点中英文文稿、音轨和时长。未登记时继续走旧片；无 `--format` 的命令仅用于旧单时间轴。
- `SKILL_DIR` 指向当前技能目录，默认 `$HOME/.agents/skills/coglogue-3d`。`check_series.py` 核对已采用新版流程的双语分句、章节和 SRT，不会生成素材。仅有独立时间轴 JSON 时改用 `check_timeline.py`。
- 在 `scripts/watch-art.mjs` 加入章节帧、封面时刻、浏览器模块映射和 `scripts/<slug>-cover.mjs` 的 `poster`。用现有 Chrome 打开脚本打印的一次性本地 URL，等 `Complete`；只改发行封面时加 `--posters-only`。用本期真实 WebGL 画面制作网站透明封面、章节图、分享图和 `cover-{zh,en}-{16x9,9x16}.jpg` 四张发行封面，检查标题、主体和手机遮挡。更新 `episodes/<slug>/publish.md`，面向抖音、快手、视频号、小红书、B 站、YouTube、Shorts、TikTok、Reels 写适合的标题、简介、章节或标签；不代投稿。
- 审片只在 `next dev` 本机回环地址启用。助手主动在播放器检查，已有清单按集数、语言和画幅读取；操作方法见 `production.md`。上线或改审片功能时，`npm run build` 后在工程根目录运行 `python3 "$SKILL_DIR/scripts/check_release.py"`。只查正式构建，不对 `.next/dev` 误报。不公开本地意见、源 WAV 或审片服务。
- 复用本地开发服务，必要时 `npm run dev`，以实际地址为准。新集或整集升级核对四版预览、声画关键点、交互和静态构建。可用播放器的「试导前 5 秒」验证 H.264/AAC。小改动只验相关环节。用户确认本版后，按选定语言和比例分别用 `export-film.ts` 的 Mediabunny / WebCodecs 导出并保存，逐份核验；不能把 Blob、预览或试导称为已保存的全片。
