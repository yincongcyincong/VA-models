# 超级飞侠角色原声参考

[模型与台词表](../README.md#超级飞侠角色原声参考) · [来源署名](../assets/models/ATTRIBUTION.md#超级飞侠角色的原声参考)

乐迪、小爱、多多、小青和金小子各附一段角色原声参考；包警长沿用原有的 [Paul-Reference.wav](../assets/models/paul/Paul-Reference.wav) 和 [Paul.voice.json](../assets/models/paul/Paul.voice.json)。所有录音均为《超级飞侠》动画或官方声优短片的公开剪辑，配音表演及录音的权利归原权利人，仅供个人非商用参考。

## 采集与处理

1. 用 Bilibili 公开视频接口下载音轨，再转成 44.1 kHz 立体声 WAV。
2. 用 HDemucs（Demucs 4.1.0 的 `htdemucs`，MPS 推理）做 `--two-stems vocals` 分离，只保留人声轨并去掉伴奏。
3. 用 faster-whisper（`base`）转写分离后的台词核对内容，再按起止点裁剪。裁剪时保留约 0.1–0.2 秒头尾余量，加 12 ms 淡入淡出并去掉直流分量。
4. 以 RMS −18 dBFS 为目标做增益归一化（峰值上限 0.92），导出 24 kHz、单声道、16-bit PCM WAV。
5. 把录音和台词写进各模型的 `.voice.json`，`provider` 为 `zipvoice`，同时填好 `cosyvoice2` 项。

## 质检

- 五段 WAV 均为 24 kHz / 单声道 / 16-bit PCM；乐迪 3.00 秒、小爱 3.05 秒、多多 3.05 秒、小青 2.15 秒、金小子 5.15 秒。小青一段偏短，若合成不稳定可改用更长的原视频片段。
- 用 faster-whisper 再次转写最终 WAV，确认只包含表中的一句台词；"乐迪"、"小爱"、"小青"等专有名词按动画官方写法校正。
- 对最终 WAV 再做一次 HDemucs 两轨分离作残留检查：被分出的伴奏轨电平比人声低 44–47 dB。
- 用 VA 自己的 `readModelVoiceProfile()` 读取 `Jett.vrm`、`Dizzy.vrm`、`Donnie.vrm`、`Mira.vrm`、`Golden-Boy.vrm`，确认 `.voice.json` 通过校验、相对路径存在且参考文本可读。

| 角色 | 时长 | 台词 | 残留伴奏相对人声 |
| --- | ---: | --- | ---: |
| 乐迪 | 3.00 s | 我是乐迪，每时每刻，准时送达！ | −44.5 dB |
| 小爱 | 3.05 s | 我是小爱，我就是救援飞侠！ | −44.9 dB |
| 多多 | 3.05 s | 以最好准备，迎接无限可能！ | −44.3 dB |
| 小青 | 2.15 s | 你们呼叫的潜水天才来了！ | −44.5 dB |
| 金小子 | 5.15 s | 我叫金小子，我要把你们超级飞侠都比下去！ | −47.2 dB |

原视频 BV 号、链接与大致时间点见 [来源署名](../assets/models/ATTRIBUTION.md#超级飞侠角色的原声参考)。
