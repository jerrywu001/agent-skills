# 换机与新录：Ming-3.0-tts-0.5b · 灵光

**技能、影片工程和语音模型是三份东西。** Skill 附带安装器、检查器和渲染模板，不附带模型、虚拟环境或任何一期录音。已经有混音的影片，直接播放、改画面或导出都不用装 Ming。用户说“在新电脑上用灵光配音”时按下列顺序做；不能因为找不到模型就换声或联网代录。

## 1. 新电脑先检查，零下载

把完整 `coglogue-3d/` 放进工具支持的技能目录，目录中应直接有 `SKILL.md`、`scripts/ming.py`、`references/` 和 `assets/three/`。重新加载技能。**若只有旧版 SKILL.md 或缺 `ming.py`，应先迁移新版技能，不是模型坏了。** 影片工程单独迁移；已有工程不要初始化新站。

以下命令在 macOS 的终端或 Linux shell 中执行。将 `SKILL_DIR` 设成本次加载的真实目录，不要抄旧电脑用户名。命令行入口需要 Python ≥3.9；安装还需要 Git 和近期的 [uv](https://docs.astral.sh/uv/getting-started/installation/)。先查 `python3 --version`、`git --version`、`uv --version`。没有系统 Python 但有 uv，可在用户同意下载 Python 后用 `uv run --no-project --python 3.12` 替代 `python3`。macOS 缺工具时由用户选择安装方式，例如装好 Homebrew 后 `brew install uv`；Git 可用系统开发者工具。未经同意不装依赖、不执行远程脚本。

```sh
export SKILL_DIR="$HOME/.agents/skills/coglogue-3d"
# 可选：改路径后，后续调用同样要设置此变量（可将 export 放进自己的 shell 配置）。
# export MING_TTS_HOME="$HOME/Models/Ming-3.0-tts"
python3 "$SKILL_DIR/scripts/ming.py" check
```

检查只读、离线：验证解释器、库版本与导入、CPU 补丁、内置参考音、分词文件及权重大小；`check --verify` 另读完整权重核对 SHA-256。返回码非零时先看缺项。缺模型时可直接问：“需要下载约 3 GB 的灵光语音模型，另有 Python 与依赖。默认放到 `~/Ming-3.0-tts`，只在本机使用。现在安装吗？” 确认前继续不依赖配音的工作。

## 2. 确认后安装到当前用户目录

```sh
python3 "$SKILL_DIR/scripts/ming.py" install --yes
```

使用实际运行过的 0.5B 版本，不用 Tiny、Docker、CUDA、MPS 或全局 pip。建议预留 8 GB 以上空间给源码、权重、依赖和缓存。`install --yes` 会在目标目录获取官方代码，用 uv 建立独立 Python 3.12 环境、安装依赖、打 CPU 兼容补丁、下载模型并做完整校验。已完整时只复查，不重装。联网仅限安装步骤；不要给不明版本的源码打补丁或删除用户目录。

```text
~/Ming-3.0-tts/                       默认 $MING_TTS_HOME
  infer.py、ming_tts.py               官方推理代码
  modeling_bailingmm.py[.orig]         兼容补丁与原文件
  .venv/bin/python                    Windows 为 .venv/Scripts/python.exe
  data/voice_presets/voice_audio/lingguang.wav   内置灵光参考音
  models/Ming-3.0-tts-0.5b/
    model.safetensors、campplus.onnx、config.json、分词文件等
```

- [官方代码](https://github.com/inclusionAI/Ming-3.0-tts/tree/c88c023ea6ccc08fd1e7a1d289cb6246c21deff1)：固定 `c88c023ea6ccc08fd1e7a1d289cb6246c21deff1`；依赖来自其 `requirements.txt`，torch/torchaudio 2.6.0、transformers 4.46.3、huggingface-hub 0.36.2。不要求安装可选的 pynini、flash-attn。脚本只给已知原文件打补丁：`spk_head` 输入对齐权重 dtype，三处 autocast 用实际模型设备；先备份，已打补丁不重复改。
- [官方 Hugging Face 权重](https://huggingface.co/inclusionAI/Ming-3.0-tts-0.5b/tree/ffd36ab5764c39c7e5565dfed66a3aeeced58ab9)：固定 `ffd36ab5764c39c7e5565dfed66a3aeeced58ab9`。下载整个运行所需文件组，不能只下 `model.safetensors`。按上游许可和音色使用条款使用。
- **旧机已有模型 / 网络受限**：改用 `python3 "$SKILL_DIR/scripts/ming.py" install --yes --skip-weights`，这一步仍需获取源码和依赖。再把旧机 `models/Ming-3.0-tts-0.5b/` 下的模型文件拷到新机同名目录，或从[官方 ModelScope](https://modelscope.cn/models/inclusionAI/Ming-3.0-tts-0.5b)获取同一版完整权重。不要再嵌套一层同名目录，不要复制旧 `.venv`。有 ModelScope CLI 时也可按官方方式下载：

```sh
ROOT="${MING_TTS_HOME:-$HOME/Ming-3.0-tts}"
modelscope download --model inclusionAI/Ming-3.0-tts-0.5b --local_dir "$ROOT/models/Ming-3.0-tts-0.5b"
python3 "$SKILL_DIR/scripts/ming.py" check --verify
```

若备选源的文件和锁定版不符，停止，换回锁定权重。已有其他版本或残缺环境时，先备份，改 `MING_TTS_HOME` 到新目录；不要强制覆盖或降级。macOS Apple Silicon 已验证 CPU 路线；MPS 混合精度曾崩溃。其他系统需实测依赖和短句，不承诺跨硬件波形完全相同。Windows 优先使用 WSL 的 Linux 用户目录和相同命令；不用 Windows 与 WSL 共用虚拟环境。

## 3. 首次安装实测中英文，不改已有影片

在工作区运行，输出仅为独立干声；试听前检查两个文件都能解码、时长正常、无静音或明显底噪。不要把只通过文件检查说成“已听审”。

```sh
python3 "$SKILL_DIR/scripts/ming.py" sample --out .render/ming-check
# 得到 zh-part-01.wav、en-part-01.wav 与各自 .ming.json；想重新实测应换新目录。
```

## 4. 正式分段录制

竖版与横版各自录制，不要共用同名输出目录。短版讲主因果，长版增加解释，不通过变速凑时长。`record` 接受 `lines.json`，或带 `scripts` 的片库清单。每种语言外层为段落，每段是若干条字幕，录音时按整段合并。例：

```json
{"zh":[["你看这两根铜管。","管子里流的是冷媒。"]],"en":[["See those two copper pipes?","They carry refrigerant."]]}
```

```sh
python3 "$SKILL_DIR/scripts/ming.py" record lines.json --out .render/take-01
# 如只录英文：同一命令加 --lang en。另一次试录可用 --seed 1896 和新输出目录。
```

`record` 使用 `.venv` 在本机离线运行，一次加载模型，两种语言共用内置 `lingguang.wav` 与其原文“诶，你今天有空吗？我们能不能聊聊这件事啊？”。`task=TTS`、`use_spk_emb=True`、默认 seed 1895、`language_id=Chinese/English`、`max_length=34/21`，`text_normalization=False`（CLI 的 `--no_text_normalization`）。数字、日期和单位在稿内先写成自然读法。不使用 `--raw_text` 硬拼长稿，不做变速或升调。用绝对输出路径，WAV 和同名 `.ming.json` 一起保留，稿件、参数或音频不匹配时拒绝覆盖。只重录一个意思时用新目录和单段输入，再核对与原段的接缝。

原速试听通过后再做剪口和分句对齐。新集用 `series.md` 的接入方式；历史混音、已确认声音和对应字幕始终优先保留，不会因为换了电脑就要求重录。
