# 原速短段、读音和补录

用于新片或已获准修改的配音。原片、已锁定的干声和原始 take 分开放；不要批量替换。操作前按 `ming.md` 离线预检。一种画幅一份 `takes.json`，每种语言五章，每章多个完整意思。每个元素既是一次独立录音，也是默认字幕单元；不是机械地逐词合成。短句可合并到一个呼吸内。中文通常 14–28 字、英文 9–18 词，超出 34 / 21 先改写。避免在「因为」「另一头」「它却」后截断。

```json
{"zh":[[{"text":"你看，这个齿轮转了几圈？","spoken":"你看，这个齿轮赚了几圈？"}],["先看外面。"],["跟着标记。"],["放慢一点。"],["回到全景。"]],"en":[["Follow the marked tooth."],["Look outside."],["Track the mark."],["Watch closely."],["Back to the wide view."]]}
```

`text` 是干净字幕；`spoken` 只在本地输入端试同音提示。轴绕中心自转用 zhuàn，转向/转折按语义判断；别全局替换，更不能把「赚」写进字幕。优先自然语境，假借字只用于难读的音。普通转写认出的字不能证明声调；截出前后完整意思，用该字声母后的有声部分核查音高走向并试听。英文也要注意 wind、lead 这类多读词。保留选中音色，不靠变调补救。

```sh
# $W 是当版的全新暂存目录，$SKILL_DIR 指向本技能。
python3 -B "$SKILL_DIR/scripts/takes.py" plan "$W/takes.json" --cache "$W/raw"
python3 -B "$SKILL_DIR/scripts/takes.py" record "$W/takes.json" --cache "$W/raw"
# 使用本机已有 numpy、soundfile 的 Python；不自动安装。
"${MING_TTS_HOME:-$HOME/Ming-3.0-tts}/.venv/bin/python" -B "$SKILL_DIR/scripts/takes.py" assemble "$W/takes.json" --cache "$W/raw" --out "$W/edit-1"
```

`plan` 不生成；`record` 用语种、实际输入、音色、模型快照与 seed 缓存，只生成变化的语段。补录可单独改一个元素的 `spoken` 或 `seed`，其余保持原样。缓存残缺或哈希不符时拒绝复用。`assemble` 只写全新目录，核对元数据、边缘、峰值、停顿和静音剪口。REVIEW 是复核提示，不是破音判决：无数字削波也可能发生破音、吞字或错误重音。用本机已有转写交叉检查，尤其检查中段长句和句尾。字幕错、语音对时只改 text；语音不清则换整句。不得用强压限或增益掩盖坏音。

- `*-dry.wav`、`*-ends.wav` 分别为无音乐的全段和首尾；另按意见截取问题段上下文。检查首中尾、确认后保留选中音频。完整 waveform 与原文、发音提示、逐段 seed、源哈希和取样范围都能通过 `script.json` 和缓存复核。
- `offsets.json` 是实测的相邻语段静音中心，单位秒。按每章两语原长排起点，保留动作空隙。补 `at` 后即为支持 `continuous` 的工程剪口，剪口不改变波形。将 `script.json` 的 scripts 合入画幅计划，保持组装清单、原始录音与镜头计划的对应关系。不要在尚未支持 continuous 的混音器直接套用。
- 复查最终旁白分轨：逐章按实际入点取样，合并后与原速干声核对长度和归一化波形；允许整体增益和正常重采样，不允许断词、插入音效、变速。字幕按呼吸换行，不是逐词识别。自审和用户确认是两件事。
