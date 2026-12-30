# Coglogue-3d

原 `cutaway-3d` 已合并为 `coglogue-3d`，独立短片和「剖面志」系列共用一个入口。升级时使用新名称，避免同时启用新旧两份。

制作3D剖面科普短片的工作流：研究机制、五段分镜、旁白时间轴、Three.js连续空间动画、交互预览，再在用户确认后导出MP4。不是播放五张参考图的幻灯片，附可复用的 Three.js 材质、灯光、镜头、标注和剪辑时钟模块，不附现成模型、配音、网站或成片。

## 安装与使用

```bash
npx skills add jerrywu001/agent-skills --skill coglogue-3d
```

或把完整目录放进客户端支持的Skill目录，再按客户端规则加载。提示词例如：

```text
使用 coglogue-3d，做一期“空调把热搬到哪里”的剖面科普预览。
先核对科学结构和素材，沿用我提供的旁白；等我确认当前预览后再渲染成片。
```

新作默认竖版 1080×1920 约 75 秒，横版 1920×1080 约 150 秒，均为 60 fps。共用三维模型和机构，独立编排两套镜头、中英文解说和四条混音。时长不硬卡，旧版 60 秒影片不自动改动。已有音频时长和明确要求优先，也可以只做一种语言或画幅。

## 新电脑配音

安装完整技能后，可直接说：“用 coglogue-3d 检查本机 Ming 灵光配音环境，缺什么先告诉我。” 默认安装在 `~/Ming-3.0-tts`，可通过 `MING_TTS_HOME` 修改。播放、改画面和导出已有混音的作品不需要下载模型。

```sh
# 在本技能目录执行，或替换成脚本的完整路径
python3 scripts/ming.py check
# 仅在同意下载约 3 GB 权重和独立 Python 依赖后执行
python3 scripts/ming.py install --yes
python3 scripts/ming.py sample --out "$HOME/Ming-audition"
```

详见[安装、国内备选下载及迁移](references/ming.md)。检查与发声在本机离线执行。安装器使用 Git 和 uv，获取指定版本的官方源码与模型，处理 CPU 兼容性，校验权重。中英文均使用内置 `lingguang`。

独立制作不依赖 Coglogue 站点，也不会默认加入系列品牌。系列模式在用户已有的片库中工作，补齐双语原速配音、SRT、四款封面、发布文案和站点入口。片库源码、语音模型及媒体不随本包分发。

## 工作方式与前提

- 先读`references/story.md`核对因果关系，再读`references/production.md`建立可编辑工程。
- 原始素材保留，复用现有项目；独立新项目写入用户工作区的 `Explanation video/<topic>/`，不写进 Skill 包。
- 付费生图/配音、上传素材和安装系统依赖需另获授权；缺能力就说明，不能捏造图片、音频、时间戳或完成状态。
- 实际工程按需需要Node/npm、Three.js、Vite、浏览器/WebGL、FFmpeg/ffprobe；音频对齐可选faster-whisper。Skill不会自动安装这些依赖。
- 浏览器预览和自动化遵守当前宿主与用户约束，不擅自抢前台、换登录会话或启动不被允许的渲染环境。
- 五段代表帧、转场和末帧检查不能代替连续播放；预览确认只针对当前版本，修改后重新确认，再导出并用 ffprobe 或容器解析和解码检查。

## 时间轴校验

```bash
python3 scripts/check_timeline.py /absolute/path/to/src/timeline.json
```

只用Python标准库，检查正时长、五段镜头顺序与连续覆盖、逐词时间的非空/有序/范围；不执行浏览器、不访问网络或渲染。它不能证明科学结构正确、配音对齐、字幕可读或画面没有穿模。

使用分句时间时明确标注粒度，不能冒充逐词对齐。无声预览不伪造时间戳。

已有系列工程可从**片库项目根目录**运行以下命令（`SKILL_DIR` 指向安装目录，`focus` 替换为目标集）：

```bash
python3 "$SKILL_DIR/scripts/check_series.py" "$slug" --format both  # 双剪版
python3 "$SKILL_DIR/scripts/check_series.py" focus  # 原单时间轴示例
```

双剪版核对两个画幅的稿件、五章、镜头和动作轨、分句、SRT 以及混音文件版本；单画幅可传 `--format portrait` 或 `--format landscape`。不带参数则读取旧制作清单和字幕。不会修改文件或代替听审。详见[系列流程](references/series.md)和[渲染模块](references/render-kit.md)。

离线回归：

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

## 文件与许可

- `SKILL.md`：研究、制作、预览确认和交付流程。
- `references/story.md`：五段镜头和参考图约束。
- `references/production.md`：场景、音频、绝对时间采样和导出约定。
- `references/series.md`：系列品牌、双语音轨、横竖版、封面和片库接入。
- `scripts/check_timeline.py`、`scripts/check_series.py`：只读时间轴、已组装干声和双语分句检查。
- [`references/pickups.md`](references/pickups.md)、`scripts/takes.py`：中文多音字、短意群缓存、坏音提示和局部补录，干声无变速；组装使用本地 Ming 环境的 NumPy、SoundFile。
- `scripts/check_masters.py`：按双剪计划核对四份落盘 MP4 的编码、时长、帧数和音轨结构，仍需实际解码与审片。
- `scripts/check_release.py`：检查生产构建是否误含本地审片台。
- `scripts/ming.py`、`references/ming.md`：换机预检、安装与分段干声。
- `assets/three/`：可选 TypeScript 模块；使用时保持工程自身渲染和封装流程。`film-cut.ts` 支持独立片尾字幕与画幅切换。系列公共片尾的接入和防重复校验见 `references/series.md`，独立作品不自动添加品牌。

本包不含个人账号设置、真实录音、参考图片或生产输出。流程参考来源见主文，未打包所引文章/视频全文。原创文档和脚本采用[MIT](LICENSE)；Three.js、媒体、字体、模型与用户素材仍遵循各自许可，不因本包许可获得再分发权。
