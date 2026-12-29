# Coglogue · 剖面志｜系列标准

**中文**：Coglogue · 剖面志，口号「剖开日常，看懂万物。」

**英文**：Coglogue，口号「Look inside. See how it works.」

以 EP.09 `freehub` 和 EP.08 `focus` 为示例，不要重做它们或照搬题材。老英文名不再用作品牌，英文普通名词 cutaway 仍指剖面。保留已有收藏、画幅偏好键和单集 URL。

## 1. 找到原片库

- 片库及其制作脚本不随技能分发。以用户指定的工作区为准，确认存在 `src/lib/catalog.ts`、`src/lib/engine.ts`、`scripts/narrate.mjs` 后再按下面的项目命令操作。找不到工程时询问位置，不另起同名站。先看 `AGENTS.md`、README 和相邻样片，新版 Next.js 按本地文档开发。
- 只处理指定集。新集先查 `episodes`，使用未占用期号和稳定 slug，保留历史空号；旧集复用原编号和 slug。新集在资源齐备后按最新优先登记，升级旧集不随意改排序。默认不部署、不注册域名或账号、不发布、不提交 Git。

## 2. 双语脚本与声音

- `episodes/<slug>/story.md` 写旁白、五段分镜、依据及简化；`src/lib/<slug>-episode.ts` 提供中英文问题、解答、五章文案、参考链接和共享 `events`。每句对应一条字幕，不把分镜提示念出来。共享动作时间允许两种语言有不同的分句起止。
- 沿用本地 YoVoice，通过 `YOVOICE_BIN`、`YOVOICE_DIR` 指定可执行文件和模型目录。配音 `qwen3-tts-customvoice-q8`：中文 Serena、英文 Vivian，像在和朋友分享发现，轻快松弛、不喊、不刻意压嗓。保留原速，超时优先精简、重录。已有配乐默认复用；新作按项目的本地 ACE-Step 原创工作流。未经同意不下载模型、切换服务或上传素材。
- 新集要在 `scripts/narrate.mjs` 接上文案模块、女声条件、独立配乐文件及提示；在 `scripts/mix-episode.py` 接上配乐、按动作设置的原速入点、拟音、SRT、实际结束时间。**不要只登记 slug**，否则可能落回旧音色或自动拉伸。改稿或换声前把相应旧 WAV、旧清单和混音备份到 `.render/<slug>/` 下的独立目录；脚本会复用同名 WAV。不要删除原始素材或重算无关语言。
- 五层声音：旁白、配乐、关键机构拟音、场景环境音、运镜转场。依据事件生成拟音，不靠均匀节拍猜时间。目标约 −16 LUFS，留峰值余量；检查双语实测时长和尾句，音量读数不代表听感。`public/media/<slug>/{zh,en}.mp3`、同名 `.srt` 和 `src/lib/<slug>-{cues,ends}.json` 来自同一次混音。模型和中间文件不进发布目录。

## 3. 双画幅动画和网站

- `src/lib/<slug>.ts` 用 Three.js 建模并按绝对时间求姿态，`engine.ts` 注册场景、部件、机位、投影锚点、封面。`portrait-camera.ts` 注册独立竖版轨迹；`frame.ts`、`portrait-frame.ts` 或单集绘制模块负责合成。`series-frame.ts` 复用 `seriesLabel`、`seriesCaption`、`seriesOutro`，补对应期的关键词和分句结束时间类型；字幕开关和读屏文案共用 `timedLine`。角标短小，直接用真实情景开场，片尾标识配最后一次机构声，不压住结论。
- 60 秒、60 fps；中文横屏、中文竖屏、英文横屏、英文竖屏。以 `film-format.ts` 为准，竖版字幕及关键信息参考 x=88–888、y=168–1500 的编辑安全区，不宣称为平台固定边界。播放和编码共用渲染，不把网页 UI 烧入视频。
- `viewer.tsx` 增加与原理有关的 3D 探索（如踩踏/滑行、手动合焦），含剖开、复位和中英提示。沿用 `FormatSwitch`、`useFilmFormat` 和 `FeedGuide`，手机默认竖版、桌面默认横版，记住手动选择；异步交互复用公共节流/防抖。
- 在 `catalog.ts` 同步中英文、章节、期号、音轨时间、热点和封面。保留 Next.js 静态页面、搜索和引用，不把预览当公开成片。检查 `/episodes/<slug>`、`/en/episodes/<slug>`、各自的 `/notes.md` 以及首页入口；新集确认 sitemap、`llms.txt` 与结构化数据仍从片库生成。

## 4. 素材与验证

在工程根目录执行需要的步骤。下例的 `focus` 只是示范，替换为当前目标，不要对旧集整批运行。

```sh
SKILL_DIR="${SKILL_DIR:-$HOME/.agents/skills/coglogue-3d}"
slug=focus
node --experimental-strip-types scripts/narrate.mjs "$slug"
uv run --python 3.12 scripts/mix-episode.py "$slug"
python3 "$SKILL_DIR/scripts/check_series.py" "$slug"
node scripts/watch-art.mjs "$slug"
```

- `SKILL_DIR` 指向当前技能目录，默认 `$HOME/.agents/skills/coglogue-3d`。`check_series.py` 核对已采用新版流程的双语分句、章节和 SRT，不会生成素材。仅有独立时间轴 JSON 时改用 `check_timeline.py`。
- 在 `scripts/watch-art.mjs` 加入章节帧、封面时刻、浏览器模块映射和 `scripts/<slug>-cover.mjs` 的 `poster`。用现有 Chrome 打开脚本打印的一次性本地 URL，等 `Complete`；只改发行封面时加 `--posters-only`。用本期真实 WebGL 画面制作网站透明封面、章节图、分享图和 `cover-{zh,en}-{16x9,9x16}.jpg` 四张发行封面，检查标题、主体和手机遮挡。更新 `episodes/<slug>/publish.md`，面向抖音、快手、视频号、小红书、B 站、YouTube、Shorts、TikTok、Reels 写适合的标题、简介、章节或标签；不代投稿。
- 复用本地开发服务，必要时 `npm run dev`，以实际地址为准。新集或整集升级核对四版预览、声画关键点、交互和静态构建。可用播放器的「试导前 5 秒」验证 H.264/AAC。小改动只验相关环节。用户确认本版后，按选定语言和比例分别用 `export-film.ts` 的 Mediabunny / WebCodecs 导出并保存，逐份核验；不能把 Blob、预览或试导称为已保存的全片。
