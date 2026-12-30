# 彩虹护卫队角色原声参考

[模型与台词表](../README.md#彩虹护卫队角色原声参考) · [来源署名](../assets/models/ATTRIBUTION.md#彩虹护卫队角色的原声参考)

寒露、晨曦、白云和危月各附一段供 VA 音色合成使用的参考录音，取自《彩虹护卫队》官方短片、预告和第一集的公开剪辑；配音表演及录音的权利归原权利人，仅供个人非商用参考。彩虹沿用 [Caihong-Reference.wav](../assets/models/universe-guardians/Caihong-Reference.wav) 和 [Caihong.voice.json](../assets/models/universe-guardians/Caihong.voice.json)，这两份来自宇宙护卫队的原声参考。

## 采集与处理

1. 用 Bilibili 公开视频接口下载官方短片、预告或第一集的音轨，再转成 44.1 kHz 立体声 WAV。
2. 用 HDemucs（Demucs 4.1.0 的 `htdemucs`，MPS 推理）做 `--two-stems vocals` 分离，只保留人声轨并去掉伴奏。
3. 用 faster-whisper（`base`）转写分离后的台词，并对照视频里的中文字幕确认台词和说话角色。
4. 按起止点裁剪，加 12 ms 淡入淡出并去掉直流分量；以 RMS −18 dBFS 为目标做增益归一化（峰值上限 0.92），导出 24 kHz、单声道、16-bit PCM WAV。
5. 把录音和台词写进各模型的 `.voice.json`，`provider` 为 `zipvoice`，同时填好 `cosyvoice2` 项。

## 质检

- 四段 WAV 均为 24 kHz / 单声道 / 16-bit PCM：寒露 2.71 秒、晨曦 5.03 秒、白云 4.60 秒、危月 3.60 秒。
- 用 faster-whisper 再次转写最终 WAV，确认只包含表中的台词。
- 对最终 WAV 再做一次 HDemucs 两轨分离作残留检查：被分出的伴奏轨电平比人声低 31–47 dB。
- 用 VA 自己的 `readModelVoiceProfile()` 读取四个 VRM，确认 `.voice.json` 通过校验、相对路径存在且参考文本可读。

| 角色 | 时长 | 台词 | 残留伴奏相对人声 |
| --- | ---: | --- | ---: |
| 寒露 | 2.71 s | 哇，好先进的设备！ | −46.7 dB |
| 晨曦 | 5.03 s | 欢迎光临，晨曦为您服务。要不要试试这件衣服？ | −44.9 dB |
| 白云 | 4.60 s | 爸爸，不要这么说。在我心里，你是天底下最好的爸爸。 | −31.0 dB |
| 危月 | 3.60 s | 恭喜你，获得了控制黑暗能量的能力。 | −40.0 dB |

原视频 BV 号、链接与大致时间点见 [来源署名](../assets/models/ATTRIBUTION.md#彩虹护卫队角色的原声参考)。
