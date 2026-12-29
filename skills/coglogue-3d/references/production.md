# 三维制作与交付

## 工程选择

已有工程按项目说明复用，Coglogue 片库的实际入口见 `series.md`。独立新项目可用 Vite + Three.js，`index.html` 和 `src/` 分离模型、灯光、镜头、动画、字幕、预览控件，素材放 `assets/`。检查所选路线实际需要的 Node、Python、WebGL、编解码工具，保留锁文件，把可执行命令写入项目 README。使用本人现有 Chrome 和已获授权的连接；不启动无头或独立浏览器。无法连接先请用户协助。

## 声音和时间轴

- 原音不覆盖。能用 ffprobe 时执行 `ffprobe -v error -show_streams -show_format -of json "音频路径"`；也可实际解码检查时长、采样率、声道。配音、原创配乐或授权素材、机械声、环境声、转场声分轨。旁白清晰优先，讲话时压低音乐，关键动作预留听觉空间，避免音效持续铺满。
- 逐句生成时记录混音后的实际起止秒数，按语言输出 SRT；只做分句就不宣称逐词。长录音优先使用已有可靠对齐；需要逐词且获准时，用本地 faster-whisper 的 `word_timestamps=True` 转写，对照原稿检查中文断词、数字和部件名。无可靠时间戳时不要编造。
- 每个语言独立校验。时间轴 JSON 中 `duration` 是音频秒数，`words` 为按时间排列的 `{word,start,end}` 数组，`scenes` 为连续覆盖全片的五个 `{id,start,end}`，顺序 `hook/reveal/mechanism/detail/system`。允许口播停顿。兼容原校验器时 `word` 可放完整分句，标明是分句范围。运行 `python3 "$SKILL_DIR/scripts/check_timeline.py" <timeline.json>`，`SKILL_DIR` 为本次实际读取的技能目录。只查结构与范围，不代表已经听审。

## 画面、交互和检查

- 真实几何、曲线管道、实例化或授权模型。检查剖切面封口、透明排序、运动方向、接触关系和遮挡。金属、玻璃、橡胶靠粗糙度、环境反射和布光区分，避免辉光盖住结构。以主镜头移动穿起五段，不用五张平面图拼接。
- 画幅共享机制，不共享裁切。横版 1920×1080，竖版 1080×1920，默认 60 fps。竖版独立设机位、距离、滚转和信息层；标题、字幕、引线和图例避开平台遮挡。中英分别断行，不用压扁文字解决溢出。引线锚在运动零件的三维投影上。
- `audio.currentTime` 为播放主时钟。`window.seekTo(seconds)` 按绝对时间重算姿态、剖面、粒子、镜头、字幕和标注；固定随机种子，避免依赖上一帧或系统时间。资源和首帧就绪后设置 `window.renderReady=true`。支持暂停、拖动、H 隐藏控件。另设可操控的关键变量，重置应恢复初始状态。
- 按变更范围抽查各版五段、转场前后和末帧，核对口播、动作与拟音落点、字幕安全区、穿模、闪烁、黑帧。比较同一时刻回拖前后的画面。预览中画幅切换保留时间；导出不包含控件、互动滑杆或平台安全区辅助线。

## 导出

仅在用户明确确认当前预览后渲染完整文件。优先项目现有逐帧编码器。独立工程可用 `render.js` 对已经授权的可见页面按输出尺寸、像素比 1 逐帧取合成画布，等待 `renderReady`，逐帧 `await window.seekTo(i/fps)`。不要录屏。帧数 `ceil(duration*fps)`，从第 0 帧开始；把 PNG 顺序写入 FFmpeg stdin，处理背压和异常退出。例如：

```sh
ffmpeg -f image2pipe -framerate 60 -vcodec png -i pipe:0 -i "$MIX" -map 0:v:0 -map 1:a:0 -c:v libx264 -crf 16 -pix_fmt yuv420p -c:a aac -ar 48000 -b:a 192k -movflags +faststart "$OUTPUT"
```

每种组合使用独立文件名，输入为对应语言的完整混音，默认烧录同步字幕，不能截掉末句。用 ffprobe 或容器解析加实际解码确认尺寸、帧率、帧数、时长、音视频轨和末句；不要把 5 秒试导当成整片已交付。
