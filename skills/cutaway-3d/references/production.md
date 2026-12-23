# 工程约定

在项目根目录检查 Node/npm、FFmpeg/ffprobe、Python、Playwright Chromium 与 WebGL 可用性。按需使用项目本地依赖 vite、three、playwright 和独立 Python 虚拟环境。保留锁文件，把实际可运行的命令写入 README。以下是需创建的工程约定，不是假设已有模板。

## 音频与时间轴

- 素材放 `assets/`，保留原始文件。`ffprobe -v error -show_streams -show_format -of json "音频路径"` 检查格式、采样率、声道和时长。
- 优先用已有可靠对齐结果，否则编写项目内 `scripts/extract_timestamps.py`，用 faster-whisper（CPU 可设 `compute_type="int8"`，转写设 `word_timestamps=True`）获取逐词时间，与原稿校对，尤其留意中文断词、数字、部件名。不要捏造精确时间戳。
- 写 `src/timeline.json`：`duration` 为音频秒数，`words` 为按时间排列的 `{word,start,end}` 数组，`scenes` 为连续覆盖全片的五个 `{id,start,end}`，id 顺序为 hook、reveal、mechanism、detail、system。按触发短语确定边界；允许语音停顿。执行 `python3 "$HOME/.agents/skills/cutaway-3d/scripts/check_timeline.py" src/timeline.json`。脚本只检查结构与范围，不能代替听审。

## 浏览器场景

- `index.html` + Vite；`src/` 下分离模型、灯光、镜头、动画、字幕和预览控件。复杂部件用合适的几何、曲线管道、实例或有许可的模型。剖面用分层、透明或裁切，检查切面封口和透明排序。金属可用 MeshPhysicalMaterial、RoomEnvironment，局部辉光适量。
- `window.seekTo(seconds)` 按绝对时间重算所有对象、剖面、粒子、镜头、标注和字幕并完成绘制。固定随机种子，不依赖帧累积或系统时间。等资源、字体和首帧就绪后设置 `window.renderReady=true`。同一时刻正播、回拖和离线渲染应一致。
- 预览以 audio.currentTime 为主时钟，支持播放、暂停、拖动、H 隐藏控件。字幕用短语，突出当前词，距底部约 22%，不挡主体。引导线锚到实际零件投影。抽查手机尺寸可读性。

## 导出（预览确认后）

编写 `render.js`。Playwright 打开 Chromium，viewport 设为输出像素尺寸、deviceScaleFactor=1，禁用实时播放和 HUD，等 renderReady。共 `ceil(duration * fps)` 帧，从 0 开始逐帧 await `window.seekTo(i / fps)`，截取包含字幕的完整画面。PNG 按序写入 FFmpeg stdin，处理管道背压和失败退出。默认参数：

```sh
ffmpeg -f image2pipe -framerate 60 -vcodec png -i pipe:0 -i "$VOICE" -map 0:v:0 -map 1:a:0 -c:v libx264 -crf 16 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart final_3d_explainer.mp4
```

帧率变更时同步修改采样与编码。不要截短旁白。用 ffprobe 查分辨率、实际帧率、帧数、音视频轨及时长；对照源音频检查末句完整，抽查导出画面，无 HUD 或黑帧后再交付。
